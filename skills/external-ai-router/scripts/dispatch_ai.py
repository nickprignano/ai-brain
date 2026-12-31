"""Unified non-PAYG multi-backend AI dispatcher with automatic failover."""

from __future__ import annotations

import argparse
import concurrent.futures
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

DEFAULT_BLOCKED_PATH_PARTS = {"personal", "private", "secrets"}
BLOCKED_PATH_PARTS_ENV = "EXTERNAL_AI_ROUTER_BLOCKED_PARTS"
CONFIG_ENV = "EXTERNAL_AI_ROUTER_CONFIG"
GEMINI_HOME_ENV = "GEMINI_HOME"
VALID_BACKENDS = {"copilot", "opencode", "claude", "grok"}
OPENCODE_ALLOWED_PROVIDERS = {"github-copilot", "opencode-go", "opencode", "ollama"}
OPENCODE_PAYG_PROVIDERS = {"google", "openrouter", "amazon-bedrock"}
GOOGLE_ENV_VARS = ("GEMINI_API_KEY", "GOOGLE_GENERATIVE_AI_API_KEY")
OPENROUTER_ENV_VAR = "OPENROUTER_API_KEY"
STRIPPED_API_KEY_VARS = ("ANTHROPIC_API_KEY", "XAI_API_KEY", "OPENAI_API_KEY")
AWS_AUTH_VARS = (
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY",
    "AWS_SESSION_TOKEN",
    "AWS_BEARER_TOKEN_BEDROCK",
    "AWS_PROFILE",
    "AWS_DEFAULT_PROFILE",
    "AWS_REGION",
    "AWS_DEFAULT_REGION",
)
MSLEARN_URL = "https://learn.microsoft.com/api/mcp"
GROK_DISABLE_COMPAT_ENV_VARS = (
    "GROK_CLAUDE_MCPS_ENABLED",
    "GROK_CLAUDE_HOOKS_ENABLED",
    "GROK_CLAUDE_RULES_ENABLED",
    "GROK_CLAUDE_SKILLS_ENABLED",
    "GROK_CLAUDE_AGENTS_ENABLED",
    "GROK_CURSOR_MCPS_ENABLED",
    "GROK_CURSOR_HOOKS_ENABLED",
    "GROK_CURSOR_RULES_ENABLED",
    "GROK_CURSOR_SKILLS_ENABLED",
    "GROK_CURSOR_AGENTS_ENABLED",
)

LANE_CHAINS: dict[str, list[tuple[str, str]]] = {
    "red-team": [
        ("copilot", "gpt-6.3-astra"),
        ("claude", "sonnet"),
        ("opencode", "github-copilot/gpt-6.3-astra"),
        ("opencode", "opencode-go/gpt-6-luna"),
    ],
    "ms-docs": [
        ("claude", "sonnet"),
        ("opencode", "opencode-go/gpt-6-luna"),
        ("copilot", "gpt-6.3-astra"),
        ("grok", "grok-4.7"),
    ],
    "web-research": [
        ("opencode", "opencode-go/gpt-6-luna"),
        ("copilot", "gpt-6.3-astra"),
        ("grok", "grok-4.7"),
    ],
    "repo-audit": [
        ("opencode", "opencode-go/claude-haiku-5-5"),
        ("opencode", "opencode-go/gpt-6-luna"),
        ("copilot", "claude-sonnet-5.5"),
        ("claude", "sonnet"),
        ("grok", "grok-4.7"),
    ],
    "external-review": [
        ("grok", "grok-4.7"),
    ],
}

DEFAULT_MODELS: dict[str, dict[str, str]] = {
    lane: {backend: model for backend, model in chain}
    for lane, chain in LANE_CHAINS.items()
}

PAYG_OVERFLOW_CHAINS: dict[str, list[tuple[str, str]]] = {
    "red-team": [
        ("opencode", "openrouter/openai/gpt-6.3-astra"),
        ("opencode", "openrouter/anthropic/claude-opus-5.5"),
        ("opencode", "amazon-bedrock/us.openai.gpt-6.3-astra"),
        ("opencode", "amazon-bedrock/us.anthropic.claude-opus-5-5"),
    ],
    "ms-docs": [
        ("opencode", "google/gemini-4-carbon"),
        ("opencode", "openrouter/anthropic/claude-sonnet-5.5"),
        ("opencode", "amazon-bedrock/us.anthropic.claude-sonnet-5-5"),
    ],
    "web-research": [
        ("opencode", "google/gemini-4-carbon"),
        ("opencode", "openrouter/openai/gpt-6-luna"),
        ("opencode", "amazon-bedrock/us.openai.gpt-6-luna"),
    ],
    "repo-audit": [
        ("opencode", "google/gemini-4-carbon"),
        ("opencode", "google/gemini-4-neon"),
        ("opencode", "openrouter/anthropic/claude-sonnet-5.5"),
        ("opencode", "amazon-bedrock/us.anthropic.claude-sonnet-5-5"),
    ],
    "external-review": [
        ("opencode", "openrouter/x-ai/grok-4.7"),
    ],
}

PANEL_PAYG_OVERFLOW: dict[str, list[tuple[str, str]]] = {
    "Panelist A": [
        ("opencode", "openrouter/openai/gpt-6.3-astra"),
        ("opencode", "amazon-bedrock/us.openai.gpt-6.3-astra"),
    ],
    "Panelist B": [
        ("opencode", "openrouter/anthropic/claude-opus-5.5"),
        ("opencode", "amazon-bedrock/us.anthropic.claude-opus-5-5"),
    ],
}

PLAYBOOKS: dict[str, str] = {
    "contested-decision": (
        "We are making a contested architecture or product decision. State your clearest "
        "recommendation, the strongest counter-argument against it, and the concrete "
        "evidence or reversal condition that would change your mind."
    ),
    "design-review": (
        "We are reviewing a design or plan before building it. Identify the highest-impact "
        "structural flaws, hidden assumptions, missing failure modes, and what we should "
        "simplify or cut."
    ),
    "uncertainty-expansion": (
        "We want to surface blind spots and unknowns before committing. List what we are "
        "missing, unstated dependencies, edge cases, and the highest-leverage questions to "
        "answer first."
    ),
    "red-team": (
        "We are running a defensive pre-ship defect review of this spec or artifact. "
        "Audit it rigorously for correctness bugs, security-control and privacy gaps, "
        "quota/cost traps, and contract mismatches. Cite specific evidence, rank findings "
        "by severity, and list what is acceptable as is."
    ),
    "comprehension-paraphrase": (
        "We want a naive-reader comprehension check before fixing details. Based solely on "
        "the attached document, first paraphrase (1) what this proposes and (2) how the "
        "existing system works today. Then list missing context, undefined terms, and "
        "implicit assumptions that could mislead a reader or implementer."
    ),
    "triz-contradiction": (
        "We want to eliminate false either/or trade-offs rather than settling for a weak "
        "compromise. Identify the core engineering contradiction (improving A degrades B), "
        "test it against separation and elimination patterns (Segmentation, Extraction, "
        "Preliminary Action, Beforehand Cushioning, Inversion, Dynamics, Blessing in Disguise, "
        "Intermediary, Self-Service, Cheap Dispensables), and propose concrete options with "
        "the Ideal Final Result (IFR) and explicit Secondary Operational Trade-offs. If no "
        "real false compromise exists, state 'No false compromise detected' and stop."
    ),
    "readiness-check": (
        "We are checking implementation readiness before coding. Apply the Zero-Decision "
        "Rule: flag every unspecified design choice, missing file/scope boundary, or "
        "unverified acceptance check left to the implementer. Also tag unverified or "
        "overstated claims with DROP, CALIBRATE, RELOCATE, or KEEP, and list what is "
        "ready as is."
    ),
}

PANEL_SLOTS: list[tuple[str, list[tuple[str, str]]]] = [
    (
        "Panelist A",
        [
            ("copilot", "gpt-6.3-astra"),
            ("opencode", "github-copilot/gpt-6.3-astra"),
            ("opencode", "opencode-go/gpt-6-luna"),
        ],
    ),
    (
        "Panelist B",
        [
            ("claude", "sonnet"),
            ("opencode", "github-copilot/claude-opus-5.5"),
            ("copilot", "claude-sonnet-5.5"),
            ("opencode", "opencode-go/claude-haiku-5-5"),
        ],
    ),
]

REACTION_TAGS = ("CHALLENGE", "EXPLORE", "CORE", "SHIFT", "KEEP", "PREMISE")
REACTION_TAG_RE = re.compile(
    r"^\s*(?:[-*]\s*)?(?:\*\*)?\[?(CHALLENGE|EXPLORE|CORE|SHIFT|KEEP|PREMISE)\]?(?:\*\*)?\s*[:\-—]?\s*(.+)$",
    re.IGNORECASE,
)


def clean_env(
    allow_payg: bool = False,
    aws_region: str | None = None,
    aws_profile: str | None = None,
) -> dict[str, str]:
    """Copy environment with PAYG API key variables stripped; isolate OpenRouter/AWS unless opted in."""
    env = os.environ.copy()
    for var in STRIPPED_API_KEY_VARS:
        env.pop(var, None)
    if not allow_payg:
        for var in GOOGLE_ENV_VARS:
            env.pop(var, None)
        env.pop(OPENROUTER_ENV_VAR, None)
        for var in AWS_AUTH_VARS:
            env.pop(var, None)
        env["AWS_EC2_METADATA_DISABLED"] = "true"
    else:
        if aws_region:
            env["AWS_REGION"] = aws_region
        if aws_profile:
            env["AWS_PROFILE"] = aws_profile
    return env


def filter_payg_chain(chain: list[tuple[str, str]], payg_provider: str) -> list[tuple[str, str]]:
    if payg_provider == "google":
        return [(b, m) for b, m in chain if m.startswith("google/")]
    if payg_provider == "openrouter":
        return [(b, m) for b, m in chain if m.startswith("openrouter/")]
    if payg_provider == "bedrock":
        return [(b, m) for b, m in chain if m.startswith("amazon-bedrock/")]
    return list(chain)


def assert_not_in_git_repo(path: Path) -> None:
    """Refuse isolated temp workdirs that sit inside a git repository."""
    resolved = path.resolve()
    for candidate in (resolved, *resolved.parents):
        if (candidate / ".git").exists():
            raise ValueError(
                f"Refusing isolated temp workdir inside git repository ({candidate}): {resolved}"
            )


def resolve_config_path(config_path: Path | None = None) -> Path:
    """Resolve optional local override config path via explicit arg, env vars, or ~/.gemini default."""
    if config_path is not None:
        return Path(config_path).expanduser()
    env_cfg = os.environ.get(CONFIG_ENV, "").strip()
    if env_cfg:
        return Path(env_cfg).expanduser()
    gemini_home = os.environ.get(GEMINI_HOME_ENV, "").strip()
    if gemini_home:
        return Path(gemini_home).expanduser() / "config" / "external-ai-router.json"
    return Path.home() / ".gemini" / "config" / "external-ai-router.json"


def _validate_override_chain(raw_chain: object, label: str) -> list[tuple[str, str]]:
    if not isinstance(raw_chain, list) or not raw_chain:
        raise ValueError(f"Router override '{label}' must be a non-empty list of [backend, model] pairs.")
    chain: list[tuple[str, str]] = []
    for idx, entry in enumerate(raw_chain):
        if not isinstance(entry, (list, tuple)) or len(entry) != 2:
            raise ValueError(
                f"Router override '{label}[{idx}]' must be a 2-element [backend, model] pair."
            )
        backend, model = entry
        if not isinstance(backend, str) or backend not in VALID_BACKENDS:
            raise ValueError(
                f"Router override '{label}[{idx}]' has unknown backend {backend!r}."
            )
        if not isinstance(model, str) or not model.strip():
            raise ValueError(
                f"Router override '{label}[{idx}]' must have a non-empty model string."
            )
        cleaned_model = model.strip()
        if backend == "opencode":
            validate_opencode_model(cleaned_model, allow_payg=False)
        chain.append((backend, cleaned_model))
    return chain


def load_router_overrides(config_path: Path | None = None) -> dict[str, object]:
    """Load optional local lane/panel/blocked-part overrides without mutating module globals."""
    lane_chains: dict[str, list[tuple[str, str]]] = {
        lane: list(chain) for lane, chain in LANE_CHAINS.items()
    }
    panel_map: dict[str, list[tuple[str, str]]] = {
        slot: list(chain) for slot, chain in PANEL_SLOTS
    }
    blocked_parts: list[str] = []

    resolved = resolve_config_path(config_path)
    if not resolved.exists():
        return {
            "lane_chains": lane_chains,
            "panel_slots": [(slot, panel_map[slot]) for slot, _ in PANEL_SLOTS],
            "blocked_path_parts": blocked_parts,
        }
    if not resolved.is_file():
        raise ValueError(f"Router override config is not a regular file: {resolved}")

    try:
        raw_text = resolved.read_text(encoding="utf-8")
        data = json.loads(raw_text)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Failed to parse router override config {resolved}: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError(f"Router override config {resolved} must contain a JSON object.")  # noqa: TRY004

    allowed_top_keys = {"lane_chains", "panel_slots", "blocked_path_parts"}
    unknown_top = sorted(set(data.keys()) - allowed_top_keys)
    if unknown_top:
        raise ValueError(f"Unknown key(s) in router override config {resolved}: {unknown_top}")

    if "lane_chains" in data:
        raw_lanes = data["lane_chains"]
        if not isinstance(raw_lanes, dict):
            raise ValueError("Router override 'lane_chains' must be a JSON object.")
        unknown_lanes = sorted(set(raw_lanes.keys()) - set(LANE_CHAINS.keys()))
        if unknown_lanes:
            raise ValueError(f"Unknown lane(s) in router override 'lane_chains': {unknown_lanes}")
        for lane, raw_chain in raw_lanes.items():
            parsed_chain = _validate_override_chain(raw_chain, f"lane_chains.{lane}")
            if lane == "external-review" and any(b != "grok" for b, _ in parsed_chain):
                raise ValueError(
                    "Router override 'lane_chains.external-review' only allows backend 'grok' "
                    "(strict third-lab isolation)."
                )
            lane_chains[lane] = parsed_chain

    if "panel_slots" in data:
        raw_slots = data["panel_slots"]
        if not isinstance(raw_slots, dict):
            raise ValueError("Router override 'panel_slots' must be a JSON object.")
        allowed_slots = {slot for slot, _ in PANEL_SLOTS}
        unknown_slots = sorted(set(raw_slots.keys()) - allowed_slots)
        if unknown_slots:
            raise ValueError(f"Unknown slot(s) in router override 'panel_slots': {unknown_slots}")
        for slot, raw_chain in raw_slots.items():
            panel_map[slot] = _validate_override_chain(raw_chain, f"panel_slots.{slot}")

    if "blocked_path_parts" in data:
        raw_blocked = data["blocked_path_parts"]
        if not isinstance(raw_blocked, list):
            raise ValueError("Router override 'blocked_path_parts' must be a list of strings.")
        for idx, item in enumerate(raw_blocked):
            if not isinstance(item, str) or not item.strip():
                raise ValueError(
                    f"Router override 'blocked_path_parts[{idx}]' must be a non-empty string."
                )
            blocked_parts.append(item.strip().lower())

    return {
        "lane_chains": lane_chains,
        "panel_slots": [(slot, panel_map[slot]) for slot, _ in PANEL_SLOTS],
        "blocked_path_parts": blocked_parts,
    }


def get_blocked_path_parts(
    config_path: Path | None = None,
    overrides: dict[str, object] | None = None,
) -> set[str]:
    """Return blocked directory name segments (case-insensitive), extended via env var and config."""
    extra = os.environ.get(BLOCKED_PATH_PARTS_ENV, "")
    parts = set(DEFAULT_BLOCKED_PATH_PARTS)
    for item in extra.split(","):
        cleaned = item.strip().lower()
        if cleaned:
            parts.add(cleaned)
    cfg = overrides if overrides is not None else load_router_overrides(config_path)
    raw_cfg_parts = cfg.get("blocked_path_parts", [])
    if isinstance(raw_cfg_parts, list):
        for item in raw_cfg_parts:
            cleaned = str(item).strip().lower()
            if cleaned:
                parts.add(cleaned)
    return parts


def validate_repo_dir(
    raw_path: str,
    config_path: Path | None = None,
    overrides: dict[str, object] | None = None,
) -> Path:
    """Refuse non-existent, home, or private-vault directories."""
    repo_dir = Path(raw_path).expanduser().resolve()
    if not repo_dir.exists() or not repo_dir.is_dir():
        raise ValueError(f"--repo-dir does not exist or is not a directory: {repo_dir}")
    if repo_dir == Path.home().resolve():
        raise ValueError(f"Refusing to scan user home directory: {repo_dir}")
    blocked_parts = get_blocked_path_parts(config_path=config_path, overrides=overrides)
    blocked = sorted({part.lower() for part in repo_dir.parts} & blocked_parts)
    if blocked:
        raise ValueError(
            f"Refusing --repo-dir containing private-vault segment(s) {blocked}: {repo_dir}"
        )
    if (repo_dir / "leak_words.txt").exists():
        raise ValueError(
            f"Refusing --repo-dir containing leak_words.txt (private vault marker): {repo_dir}"
        )
    return repo_dir


def resolve_copilot_cmd() -> list[str] | None:
    if os.name == "nt":
        for name in ("copilot.exe", "copilot"):
            found = shutil.which(name)
            if found:
                return [found]
        npx = shutil.which("npx.cmd") or shutil.which("npx")
        if npx:
            return [npx, "--yes", "@github/copilot"]
        return None
    found = shutil.which("copilot")
    if found:
        return [found]
    npx = shutil.which("npx")
    return [npx, "--yes", "@github/copilot"] if npx else None


def resolve_opencode_cmd() -> list[str] | None:
    if os.name == "nt":
        exe = shutil.which("opencode.exe")
        if exe:
            return [exe]
        appdata = os.environ.get("APPDATA")
        if appdata:
            candidate = (
                Path(appdata)
                / "npm"
                / "node_modules"
                / "@opencode"
                / "cli"
                / "bin"
                / "opencode.exe"
            )
            if candidate.is_file():
                return [str(candidate)]
        found = shutil.which("opencode.cmd") or shutil.which("opencode")
        return [found] if found else None
    found = shutil.which("opencode")
    return [found] if found else None


def resolve_claude_cmd() -> list[str] | None:
    for name in ("claude.exe", "claude") if os.name == "nt" else ("claude",):
        found = shutil.which(name)
        if found:
            return [found]
    if os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA")
        if local_app:
            pattern = str(
                Path(local_app)
                / "Microsoft"
                / "WinGet"
                / "Packages"
                / "Anthropic.ClaudeCode_*"
                / "claude.exe"
            )
            matches = sorted(glob.glob(pattern))
            if matches:
                return [matches[-1]]
    return None


def resolve_grok_cmd() -> list[str] | None:
    for name in ("grok.exe", "grok") if os.name == "nt" else ("grok",):
        found = shutil.which(name)
        if found:
            return [found]
    candidate = Path.home() / ".grok" / "bin" / ("grok.exe" if os.name == "nt" else "grok")
    if candidate.is_file():
        return [str(candidate)]
    return None


def validate_opencode_model(model: str, allow_payg: bool = False) -> None:
    provider, _, model_name = model.partition("/")
    allowed_set = OPENCODE_ALLOWED_PROVIDERS | (OPENCODE_PAYG_PROVIDERS if allow_payg else set())
    if not model_name or provider not in allowed_set:
        allowed = ", ".join(sorted(allowed_set))
        if not allow_payg:
            payg_list = ", ".join(sorted(OPENCODE_PAYG_PROVIDERS))
            raise ValueError(
                f"Refusing OpenCode model '{model}': provider '{provider}' is not in "
                f"allowed non-PAYG providers ({allowed}). Pass --allow-payg for approved "
                f"PAYG providers ({payg_list})."
            )
        raise ValueError(
            f"Refusing OpenCode model '{model}': provider '{provider}' is not in "
            f"allowed providers ({allowed})."
        )


def combine_prompt_with_files(prompt_text: str, attached_files: list[Path]) -> str:
    if not attached_files:
        return prompt_text
    blocks = [prompt_text.rstrip()]
    for path in attached_files:
        content = path.read_text(encoding="utf-8", errors="replace")
        blocks.append(f"\n\n--- Attached File: {path.name} ---\n{content}")
    return "".join(blocks)


def parse_opencode_jsonl(stdout: str) -> tuple[str, int, float, str]:
    texts: list[str] = []
    tool_calls = 0
    cost_usd = 0.0
    error_msg = ""
    for line in stdout.splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            ev = json.loads(s)
        except json.JSONDecodeError:
            continue
        if not isinstance(ev, dict):
            continue
        ev_type = ev.get("type")
        part = ev.get("part") if isinstance(ev.get("part"), dict) else {}
        if ev_type == "text" and isinstance(part.get("text"), str):
            texts.append(part["text"])
        elif ev_type == "tool_use":
            tool_calls += 1
        elif ev_type == "step_finish" and isinstance(part.get("cost"), (int, float)):
            cost_usd += float(part["cost"])
        elif ev_type == "error":
            err = ev.get("error")
            if isinstance(err, dict) and isinstance(err.get("message"), str):
                error_msg = err["message"]
            elif isinstance(err, str):
                error_msg = err
    return "\n".join(texts).strip(), tool_calls, round(cost_usd, 6), error_msg


def parse_copilot_jsonl(stdout: str) -> tuple[str, int]:
    texts: list[str] = []
    tool_calls = 0
    for line in stdout.splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            ev = json.loads(s)
        except json.JSONDecodeError:
            continue
        if not isinstance(ev, dict):
            continue
        ev_type = ev.get("type")
        data = ev.get("data") if isinstance(ev.get("data"), dict) else {}
        if ev_type == "assistant.message" and isinstance(data.get("content"), str):
            texts.append(data["content"])
        elif ev_type == "tool.execution_start":
            tool_calls += 1
    return "\n".join(texts).strip(), tool_calls


def parse_claude_stream_json(stdout: str) -> tuple[str, int, float, str]:
    texts: list[str] = []
    tool_calls = 0
    cost_usd = 0.0
    error_msg = ""
    for line in stdout.splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            ev = json.loads(s)
        except json.JSONDecodeError:
            continue
        if not isinstance(ev, dict):
            continue
        ev_type = ev.get("type")
        if ev_type == "assistant":
            msg = ev.get("message") if isinstance(ev.get("message"), dict) else {}
            content = msg.get("content")
            if isinstance(content, list):
                for block in content:
                    if not isinstance(block, dict):
                        continue
                    if block.get("type") == "text" and isinstance(block.get("text"), str):
                        t = block["text"].strip()
                        if t:
                            texts.append(t)
                    elif block.get("type") == "tool_use":
                        tool_calls += 1
        elif ev_type == "result":
            if isinstance(ev.get("total_cost_usd"), (int, float)):
                cost_usd = float(ev["total_cost_usd"])
            if ev.get("is_error") and isinstance(ev.get("result"), str):
                error_msg = ev["result"]
    return "\n\n".join(texts).strip(), tool_calls, round(cost_usd, 6), error_msg


def run_attempt(
    backend: str,
    model: str,
    lane: str,
    prompt_text: str,
    attached_files: list[Path],
    repo_dir: Path | None,
    timeout: int,
    allow_payg: bool = False,
    aws_region: str = "us-east-1",
    aws_profile: str | None = None,
) -> dict[str, object]:
    env = clean_env(allow_payg=allow_payg, aws_region=aws_region, aws_profile=aws_profile)
    start = time.monotonic()

    def fail(status: str, error: str) -> dict[str, object]:
        return {
            "backend": backend,
            "model": model,
            "status": status,
            "elapsed_s": round(time.monotonic() - start, 2),
            "tool_calls": 0,
            "cost_usd": 0.0,
            "error": error.strip()[:400],
            "text": "",
        }

    with tempfile.TemporaryDirectory(
        prefix=f"ag-router-{backend}-",
        ignore_cleanup_errors=True,
    ) as tmp:
        tmp_path = Path(tmp)
        work_dir = (
            repo_dir
            if (lane in ("repo-audit", "external-review") and repo_dir is not None)
            else (tmp_path / "work")
        )
        if work_dir != repo_dir:
            try:
                assert_not_in_git_repo(work_dir)
            except ValueError as exc:
                return fail("refused", str(exc))
            work_dir.mkdir(parents=True, exist_ok=True)

        if backend == "copilot":
            base_cmd = resolve_copilot_cmd()
            if not base_cmd:
                return fail("unavailable", "copilot / npx executable not found")
            usage_file = tmp_path / "usage.json"
            cmd = base_cmd + [
                "--model",
                model,
                "--disable-builtin-mcps",
                "--no-custom-instructions",
                "--disallow-temp-dir",
                "--no-ask-user",
                "--disable-client-telemetry",
                "--silent",
                "--output-format",
                "json",
                "--usage-output-file",
                str(usage_file),
            ]
            if lane == "red-team":
                cmd += ["--available-tools", "none"]
            elif lane in ("ms-docs", "web-research"):
                mcp_file = tmp_path / "mslearn-mcp.json"
                mcp_file.write_text(
                    json.dumps(
                        {
                            "mcpServers": {
                                "microsoft-learn": {
                                    "type": "http",
                                    "url": MSLEARN_URL,
                                    "tools": ["*"],
                                }
                            }
                        }
                    ),
                    encoding="utf-8",
                )
                cmd += [
                    "--additional-mcp-config",
                    f"@{mcp_file}",
                    "--available-tools",
                    "microsoft-learn",
                    "--allow-tool",
                    "microsoft-learn",
                ]
            elif lane == "repo-audit":
                cmd += [
                    "--available-tools",
                    "view",
                    "glob",
                    "grep",
                    "--allow-tool",
                    "view",
                    "--allow-tool",
                    "glob",
                    "--allow-tool",
                    "grep",
                ]
            stdin_payload = combine_prompt_with_files(prompt_text, attached_files)

        elif backend == "opencode":
            try:
                validate_opencode_model(model, allow_payg=allow_payg)
            except ValueError as exc:
                return fail("refused", str(exc))
            base_cmd = resolve_opencode_cmd()
            if not base_cmd:
                return fail("unavailable", "opencode executable not found")
            xdg_dir = tmp_path / "xdg"
            cfg_dir = xdg_dir / "opencode"
            cfg_dir.mkdir(parents=True, exist_ok=True)
            if lane == "red-team":
                perms = [{"action": "*", "resource": "*", "effect": "deny"}]
                mcps: dict[str, object] = {}
            elif lane in ("ms-docs", "web-research"):
                perms = [
                    {"action": "*", "resource": "*", "effect": "deny"},
                    {"action": "websearch", "resource": "*", "effect": "allow"},
                    {"action": "webfetch", "resource": "*", "effect": "allow"},
                    {"action": "execute", "resource": "*", "effect": "allow"},
                    {"action": "microsoft-learn_*", "resource": "*", "effect": "allow"},
                ]
                mcps = {
                    "microsoft-learn": {
                        "type": "remote",
                        "url": MSLEARN_URL,
                        "oauth": False,
                    }
                }
            elif lane == "external-review":
                perms = [
                    {"action": "*", "resource": "*", "effect": "deny"},
                    {"action": "read", "resource": "*", "effect": "allow"},
                    {"action": "glob", "resource": "*", "effect": "allow"},
                    {"action": "grep", "resource": "*", "effect": "allow"},
                    {"action": "websearch", "resource": "*", "effect": "allow"},
                    {"action": "webfetch", "resource": "*", "effect": "allow"},
                    {"action": "execute", "resource": "*", "effect": "allow"},
                    {"action": "microsoft-learn_*", "resource": "*", "effect": "allow"},
                ]
                mcps = {
                    "microsoft-learn": {
                        "type": "remote",
                        "url": MSLEARN_URL,
                        "oauth": False,
                    }
                }
            else:
                perms = [
                    {"action": "*", "resource": "*", "effect": "deny"},
                    {"action": "read", "resource": "*", "effect": "allow"},
                    {"action": "glob", "resource": "*", "effect": "allow"},
                    {"action": "grep", "resource": "*", "effect": "allow"},
                ]
                mcps = {}
            oc_cfg: dict[str, object] = {
                "$schema": "https://opencode.ai/config.json",
                "mcp": {"servers": mcps},
                "instructions": [],
                "plugins": [],
                "permissions": perms,
            }
            if allow_payg and model.startswith("google/"):
                key_var = next((v for v in GOOGLE_ENV_VARS if env.get(v)), None)
                if not key_var:
                    return fail(
                        "unavailable",
                        "GEMINI_API_KEY (or GOOGLE_GENERATIVE_AI_API_KEY) is not set in environment",
                    )
                oc_cfg["provider"] = {
                    "google": {"options": {"apiKey": f"{{env:{key_var}}}"}},
                }
            elif allow_payg and model.startswith("openrouter/"):
                if not env.get(OPENROUTER_ENV_VAR):
                    return fail("unavailable", f"{OPENROUTER_ENV_VAR} is not set in environment")
                oc_cfg["provider"] = {
                    "openrouter": {"options": {"apiKey": f"{{env:{OPENROUTER_ENV_VAR}}}"}},
                }
            elif allow_payg and model.startswith("amazon-bedrock/"):
                oc_cfg["provider"] = {
                    "amazon-bedrock": {"options": {"region": aws_region}},
                }
            (cfg_dir / "opencode.json").write_text(
                json.dumps(oc_cfg, indent=2),
                encoding="utf-8",
            )
            env["XDG_CONFIG_HOME"] = str(xdg_dir)
            cmd = base_cmd + ["run", "--standalone", "-m", model, "--format", "json"]
            for path in attached_files:
                cmd += ["-f", str(path)]
            stdin_payload = prompt_text

        elif backend == "claude":
            base_cmd = resolve_claude_cmd()
            if not base_cmd:
                return fail("unavailable", "claude executable not found")
            empty_mcp = tmp_path / "empty-mcp.json"
            empty_mcp.write_text(json.dumps({"mcpServers": {}}), encoding="utf-8")
            cmd = base_cmd + [
                "--print",
                "--model",
                model,
                "--strict-mcp-config",
                "--permission-prompts",
                "none",
                "--no-session-persistence",
                "--disable-slash-commands",
                "--no-chrome",
            ]
            if lane == "ms-docs":
                mslearn_mcp = tmp_path / "mslearn-mcp.json"
                mslearn_mcp.write_text(
                    json.dumps(
                        {
                            "mcpServers": {
                                "microsoft-learn": {
                                    "type": "http",
                                    "url": MSLEARN_URL,
                                }
                            }
                        }
                    ),
                    encoding="utf-8",
                )
                cmd += [
                    "--tools",
                    "",
                    "--mcp-config",
                    str(mslearn_mcp),
                    "--allowedTools",
                    "mcp__microsoft-learn__*",
                    "--output-format",
                    "json",
                ]
            elif lane == "repo-audit":
                cmd += [
                    "--tools",
                    "Read,Glob,Grep",
                    "--allowedTools",
                    "Read,Glob,Grep",
                    "--mcp-config",
                    str(empty_mcp),
                    "--output-format",
                    "stream-json",
                    "--verbose",
                ]
            elif lane == "red-team":
                staged_names: list[str] = []
                for idx, path in enumerate(attached_files):
                    candidate = path.name
                    if (work_dir / candidate).exists():
                        candidate = f"{idx + 1:02d}-{path.name}"
                    shutil.copy2(path, work_dir / candidate)
                    staged_names.append(candidate)
                if staged_names:
                    file_list = ", ".join(f"./{name}" for name in staged_names)
                    cmd += [
                        "--effort",
                        "medium",
                        "--tools",
                        "Read",
                        "--allowedTools",
                        "Read",
                        "--mcp-config",
                        str(empty_mcp),
                        "--output-format",
                        "stream-json",
                        "--verbose",
                    ]
                    stdin_payload = (
                        f"Read the staged file(s) in the current directory before answering: "
                        f"{file_list}. Do not modify any files or run any other tools.\n\n"
                        f"{prompt_text}"
                    )
                else:
                    cmd += [
                        "--effort",
                        "medium",
                        "--tools",
                        "",
                        "--mcp-config",
                        str(empty_mcp),
                        "--output-format",
                        "stream-json",
                        "--verbose",
                    ]
                    stdin_payload = prompt_text
            else:
                cmd += [
                    "--tools",
                    "",
                    "--mcp-config",
                    str(empty_mcp),
                    "--output-format",
                    "json",
                ]
                stdin_payload = combine_prompt_with_files(prompt_text, attached_files)
            if lane in ("ms-docs", "repo-audit"):
                stdin_payload = combine_prompt_with_files(prompt_text, attached_files)

        elif backend == "grok":
            # Grok Build CLI (`grok`, rebranded Cursor headless CLI; grok.com Consumer OAuth).
            base_cmd = resolve_grok_cmd()
            if not base_cmd:
                return fail("unavailable", "grok executable not found")
            # Disable inherited Claude/Cursor compat sources (project .grok/config.toml ignores disabled_mcp_servers).
            for var in GROK_DISABLE_COMPAT_ENV_VARS:
                env[var] = "false"
            if lane in ("ms-docs", "web-research"):
                proj_cfg_dir = work_dir / ".grok"
                proj_cfg_dir.mkdir(parents=True, exist_ok=True)
                cfg_lines = [
                    "[mcp_servers.microsoft-learn]",
                    f'url = "{MSLEARN_URL}"',
                    "enabled = true",
                ]
                (proj_cfg_dir / "config.toml").write_text("\n".join(cfg_lines) + "\n", encoding="utf-8")
            prompt_file = tmp_path / "prompt.md"
            if lane == "external-review" and repo_dir is None and attached_files:
                staged_names: list[str] = []
                for idx, path in enumerate(attached_files):
                    candidate = path.name
                    if (work_dir / candidate).exists():
                        candidate = f"{idx + 1:02d}-{path.name}"
                    shutil.copy2(path, work_dir / candidate)
                    staged_names.append(candidate)
                file_list = ", ".join(f"./{name}" for name in staged_names)
                prompt_file.write_text(
                    f"Read the staged file(s) in the current directory before answering: "
                    f"{file_list}. Do not modify any files or run any shell commands.\n\n"
                    f"{prompt_text}",
                    encoding="utf-8",
                )
            else:
                prompt_file.write_text(
                    combine_prompt_with_files(prompt_text, attached_files),
                    encoding="utf-8",
                )
            cmd = base_cmd + [
                "--cwd",
                str(work_dir),
                "--model",
                model,
                "--prompt-file",
                str(prompt_file),
                "--no-memory",
                "--no-subagents",
                "--no-plan",
                "--output-format",
                "json",
            ]
            if lane == "red-team":
                cmd += ["--reasoning-effort", "medium", "--deny", "*", "--disable-web-search"]
            elif lane == "external-review":
                cmd += [
                    "--reasoning-effort",
                    "low",
                    "--max-turns",
                    "8",
                    "--disable-web-search",
                    "--tools",
                    "read_file,grep,list_dir",
                    "--disallowed-tools",
                    "run_terminal_cmd,search_replace,write,web_search,web_fetch,task",
                    "--allow",
                    "Read",
                    "--allow",
                    "Grep",
                    "--allow",
                    "Glob",
                    "--deny",
                    "Bash",
                    "--deny",
                    "Edit",
                    "--deny",
                    "Write",
                    "--deny",
                    "WebFetch",
                    "--deny",
                    "WebSearch",
                    "--deny",
                    "Task",
                    "--deny",
                    "MCPTool(*)",
                ]
            elif lane == "repo-audit":
                cmd += [
                    "--reasoning-effort",
                    "medium",
                    "--disable-web-search",
                    "--tools",
                    "read_file,grep,list_dir",
                    "--disallowed-tools",
                    "run_terminal_cmd,search_replace,write,web_search,web_fetch,task",
                    "--allow",
                    "Read",
                    "--allow",
                    "Grep",
                    "--allow",
                    "Glob",
                    "--deny",
                    "Bash",
                    "--deny",
                    "Edit",
                    "--deny",
                    "Write",
                    "--deny",
                    "WebFetch",
                    "--deny",
                    "WebSearch",
                    "--deny",
                    "Task",
                    "--deny",
                    "MCPTool(*)",
                ]
            else:
                cmd += [
                    "--reasoning-effort",
                    "medium",
                    "--disallowed-tools",
                    "run_terminal_cmd,search_replace,write,read_file,grep,list_dir,task",
                    "--allow",
                    "MCPTool(microsoft-learn__*)",
                    "--allow",
                    "WebSearch",
                    "--allow",
                    "WebFetch",
                    "--deny",
                    "Bash",
                    "--deny",
                    "Edit",
                    "--deny",
                    "Write",
                    "--deny",
                    "Task",
                ]
            stdin_payload = ""

        else:
            return fail("unsupported", f"Unknown backend: {backend}")

        try:
            proc = subprocess.run(
                cmd,
                input=stdin_payload,
                cwd=str(work_dir),
                env=env,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return fail("timeout", f"Timed out after {timeout}s")

        elapsed_s = round(time.monotonic() - start, 2)
        raw_stdout = proc.stdout or ""
        text = ""
        tool_calls = 0
        cost_usd = 0.0
        err_msg = ""

        if backend == "copilot":
            text, tool_calls = parse_copilot_jsonl(raw_stdout)
            usage_file = tmp_path / "usage.json"
            if usage_file.exists():
                try:
                    u = json.loads(usage_file.read_text(encoding="utf-8"))
                    prem = u.get("totalPremiumRequestCost")
                    if isinstance(prem, (int, float)):
                        cost_usd = float(prem)
                except (OSError, json.JSONDecodeError):
                    cost_usd = 0.0
        elif backend == "opencode":
            text, tool_calls, cost_usd, err_msg = parse_opencode_jsonl(raw_stdout)
        elif backend == "claude":
            if lane in ("repo-audit", "red-team"):
                text, tool_calls, cost_usd, err_msg = parse_claude_stream_json(raw_stdout)
            else:
                try:
                    j = json.loads(raw_stdout)
                    text = str(j.get("result") or "").strip()
                    if isinstance(j.get("total_cost_usd"), (int, float)):
                        cost_usd = float(j["total_cost_usd"])
                    if j.get("is_error"):
                        err_msg = text or "Claude returned is_error=true"
                except json.JSONDecodeError:
                    text = raw_stdout.strip()
        elif backend == "grok":
            try:
                j = json.loads(raw_stdout)
                text = str(j.get("text") or "").strip()
                if isinstance(j.get("total_cost_usd"), (int, float)):
                    cost_usd = float(j["total_cost_usd"])
                if j.get("stopReason") == "cancelled":
                    err_msg = "Grok stopped with stopReason=cancelled"
            except json.JSONDecodeError:
                text = raw_stdout.strip()

        ok = proc.returncode == 0 and not err_msg and bool(text)
        return {
            "backend": backend,
            "model": model,
            "status": "ok" if ok else "error",
            "elapsed_s": elapsed_s,
            "tool_calls": tool_calls,
            "cost_usd": round(cost_usd, 6),
            "error": err_msg or ("" if ok else (proc.stderr or raw_stdout).strip()[:400]),
            "text": text if ok else "",
        }


def apply_playbook(prompt_text: str, playbook: str | None) -> str:
    if playbook:
        return f"Playbook ({playbook}): {PLAYBOOKS[playbook]}\n\n{prompt_text}"
    return prompt_text


def run_slot(
    slot_name: str,
    chain: list[tuple[str, str]],
    prompt_text: str,
    attached_files: list[Path],
    timeout: int,
    allow_payg: bool = False,
    aws_region: str = "us-east-1",
    aws_profile: str | None = None,
) -> tuple[dict[str, object] | None, list[dict[str, object]]]:
    attempts: list[dict[str, object]] = []
    for backend, model in chain:
        res = run_attempt(
            backend=backend,
            model=model,
            lane="red-team",
            prompt_text=prompt_text,
            attached_files=attached_files,
            repo_dir=None,
            timeout=timeout,
            allow_payg=allow_payg,
            aws_region=aws_region,
            aws_profile=aws_profile,
        )
        summary = {k: v for k, v in res.items() if k != "text"}
        summary["slot"] = slot_name
        attempts.append(summary)
        if res["status"] == "ok":
            return res, attempts
    return None, attempts


def build_reaction_prompt(
    original_prompt: str,
    own_label: str,
    own_text: str,
    peer_label: str,
    peer_text: str,
) -> str:
    return (
        f"You are {own_label} in Round 2 of an anonymous multi-lab peer review.\n"
        "Do NOT rewrite your Round 1 answer. React strictly to specific verbatim claims in "
        f"{peer_label}'s Round 1 answer below.\n"
        "Output 3 to 7 single-line bullets, each starting with EXACTLY one of these tags:\n"
        "- [CHALLENGE]: direct disagreement, error, or counter-evidence against a quoted peer claim\n"
        "- [EXPLORE]: blind spot, open question, or edge case neither of us settled yet\n"
        "- [CORE]: decisive point that settles or anchors the decision\n"
        "- [SHIFT]: where the peer changed your own Round 1 position (and why)\n"
        "- [KEEP]: important claim worth keeping intact\n"
        "- [PREMISE]: the single checkable premise or evidence that would flip your verdict\n"
        "Prioritize genuine disagreements, blind spots, and shifts over polite agreement.\n"
        "Preserve dissent: if you dismiss a peer's point, include a one-line reason rather than dropping it silently.\n\n"
        f"--- Original Prompt ---\n{original_prompt}\n\n"
        f"--- Your Round 1 Position ({own_label}) ---\n{own_text}\n\n"
        f"--- Peer Round 1 Position ({peer_label}) ---\n{peer_text}\n"
    )


def parse_reactions(text: str, author_label: str) -> tuple[dict[str, list[str]], list[str]]:
    buckets: dict[str, list[str]] = {tag: [] for tag in REACTION_TAGS}
    matched_lines: list[str] = []
    for line in text.splitlines():
        m = REACTION_TAG_RE.match(line)
        if m:
            tag = m.group(1).upper()
            body = m.group(2).strip()
            if body:
                entry = f"- **{author_label}:** {body}"
                buckets[tag].append(entry)
                matched_lines.append(entry)
    return buckets, matched_lines


def format_panel_markdown(
    playbook: str | None,
    r1_results: dict[str, dict[str, object]],
    r2_results: dict[str, dict[str, object]],
) -> str:
    slots = [name for name, _ in PANEL_SLOTS]
    merged: dict[str, list[str]] = {tag: [] for tag in REACTION_TAGS}
    raw_fallbacks: list[str] = []
    header_parts: list[str] = []
    for slot in slots:
        r1 = r1_results[slot]
        header_parts.append(f"- **{slot}:** `{r1['backend']}` / `{r1['model']}`")
        r2 = r2_results.get(slot, {})
        if r2.get("status") == "ok" and r2.get("text"):
            buckets, matched = parse_reactions(str(r2["text"]), slot)
            if matched:
                for tag in REACTION_TAGS:
                    merged[tag].extend(buckets[tag])
            else:
                raw_fallbacks.append(f"### {slot} (unparsed tags)\n\n{str(r2['text']).strip()}")
        else:
            err = str(r2.get("error") or r2.get("status") or "failed")
            raw_fallbacks.append(f"### {slot} (Round 2 failed)\n\n`{err}`")

    def section(title: str, items: list[str]) -> str:
        body = "\n".join(items) if items else "_None flagged._"
        return f"## {title}\n\n{body}"

    pb_line = f"- **Playbook:** `{playbook}`\n" if playbook else ""
    parts = [
        "# Multi-Lab Panel Synthesis",
        "",
        pb_line + "\n".join(header_parts),
        "",
        "> Consensus ≠ truth — verify every claim against primary docs/code and check Round 1 below for un-reacted solo catches.",
        "",
        section("Contested (CHALLENGE)", merged["CHALLENGE"]),
        "",
        section("Open Questions & Blind Spots (EXPLORE)", merged["EXPLORE"]),
        "",
        section("Pivotal & Changed Views (CORE / SHIFT)", merged["CORE"] + merged["SHIFT"]),
        "",
        section("Falsifiable Flip Premises (PREMISE)", merged["PREMISE"]),
        "",
        section("Kept Agreements (KEEP)", merged["KEEP"]),
    ]
    if raw_fallbacks:
        parts += ["", "## Raw Round 2 Reactions", "", "\n\n".join(raw_fallbacks)]

    parts += ["", "## Round 1 Positions (Check for Un-Reacted Solo Catches)"]
    for slot in slots:
        r1 = r1_results[slot]
        parts += [
            "",
            f"### {slot} (`{r1['backend']}` / `{r1['model']}`)",
            "",
            str(r1["text"]).strip(),
        ]
    return "\n".join(parts) + "\n"


def run_panel(
    prompt_text: str,
    attached_files: list[Path],
    timeout: int,
    playbook: str | None,
    allow_payg: bool = False,
    payg_provider: str = "auto",
    aws_region: str = "us-east-1",
    aws_profile: str | None = None,
    panel_slots: list[tuple[str, list[tuple[str, str]]]] | None = None,
) -> tuple[dict[str, object], str, int]:
    start = time.monotonic()
    r1_results: dict[str, dict[str, object]] = {}
    r1_attempts: list[dict[str, object]] = []
    effective_slots = panel_slots if panel_slots is not None else PANEL_SLOTS

    slot_chains = [
        (
            slot_name,
            list(chain)
            + (
                filter_payg_chain(PANEL_PAYG_OVERFLOW.get(slot_name, []), payg_provider)
                if allow_payg
                else []
            ),
        )
        for slot_name, chain in effective_slots
    ]

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futs = {
            pool.submit(
                run_slot,
                slot_name,
                chain,
                prompt_text,
                attached_files,
                timeout,
                allow_payg,
                aws_region,
                aws_profile,
            ): slot_name
            for slot_name, chain in slot_chains
        }
        for fut in concurrent.futures.as_completed(futs):
            slot_name = futs[fut]
            winner, attempts = fut.result()
            r1_attempts.extend(attempts)
            if winner is not None:
                r1_results[slot_name] = winner

    if len(r1_results) < 2:
        envelope: dict[str, object] = {
            "status": "error",
            "lane": "panel",
            "playbook": playbook,
            "allow_payg": allow_payg,
            "payg_provider": payg_provider if allow_payg else None,
            "elapsed_s": round(time.monotonic() - start, 2),
            "panelists": [
                {
                    "slot": slot,
                    "backend": r1_results[slot]["backend"],
                    "model": r1_results[slot]["model"],
                    "r1_elapsed_s": r1_results[slot]["elapsed_s"],
                    "r2_status": "skipped",
                    "r2_elapsed_s": 0.0,
                }
                for slot, _ in effective_slots
                if slot in r1_results
            ],
            "round1_attempts": r1_attempts,
            "round2_attempts": [],
            "error": f"Panel requires 2 successful Round 1 panelists; got {len(r1_results)}.",
        }
        return envelope, "", 1

    slots = [name for name, _ in effective_slots]
    r2_results: dict[str, dict[str, object]] = {}
    r2_attempts: list[dict[str, object]] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futs = {}
        for idx, slot in enumerate(slots):
            peer = slots[1 - idx]
            r1_own = r1_results[slot]
            r1_peer = r1_results[peer]
            rx_prompt = build_reaction_prompt(
                original_prompt=prompt_text,
                own_label=slot,
                own_text=str(r1_own["text"]),
                peer_label=peer,
                peer_text=str(r1_peer["text"]),
            )
            fut = pool.submit(
                run_attempt,
                backend=str(r1_own["backend"]),
                model=str(r1_own["model"]),
                lane="red-team",
                prompt_text=rx_prompt,
                attached_files=attached_files,
                repo_dir=None,
                timeout=timeout,
                allow_payg=allow_payg,
                aws_region=aws_region,
                aws_profile=aws_profile,
            )
            futs[fut] = slot
        for fut in concurrent.futures.as_completed(futs):
            slot = futs[fut]
            res = fut.result()
            r2_results[slot] = res
            summary = {k: v for k, v in res.items() if k != "text"}
            summary["slot"] = slot
            r2_attempts.append(summary)

    md_text = format_panel_markdown(playbook, r1_results, r2_results)
    envelope = {
        "status": "ok",
        "lane": "panel",
        "playbook": playbook,
        "allow_payg": allow_payg,
        "payg_provider": payg_provider if allow_payg else None,
        "elapsed_s": round(time.monotonic() - start, 2),
        "panelists": [
            {
                "slot": slot,
                "backend": r1_results[slot]["backend"],
                "model": r1_results[slot]["model"],
                "r1_elapsed_s": r1_results[slot]["elapsed_s"],
                "r2_status": r2_results[slot]["status"],
                "r2_elapsed_s": r2_results[slot]["elapsed_s"],
            }
            for slot in slots
        ],
        "round1_attempts": r1_attempts,
        "round2_attempts": r2_attempts,
    }
    return envelope, md_text, 0


def dispatch_lane(
    lane: str,
    backend: str = "auto",
    model: str | None = None,
    prompt_text: str = "",
    attached_files: list[Path] | None = None,
    repo_dir: Path | None = None,
    timeout: int = 150,
    allow_payg: bool = False,
    payg_provider: str = "auto",
    aws_region: str = "us-east-1",
    aws_profile: str | None = None,
    config_path: Path | None = None,
    overrides: dict[str, object] | None = None,
) -> dict[str, object]:
    """Run an ordered lane failover or explicit-backend dispatch using optional overrides."""
    cfg = overrides if overrides is not None else load_router_overrides(config_path)
    lane_chains = cfg["lane_chains"]
    assert isinstance(lane_chains, dict)
    if lane not in lane_chains:
        raise ValueError(f"Unsupported lane for dispatch_lane: {lane}")

    if model and backend == "auto":
        raise ValueError("--model requires an explicit --backend.")

    effective_chain: list[tuple[str, str]] = lane_chains[lane]
    if backend == "auto":
        chain = list(effective_chain) + (
            filter_payg_chain(PAYG_OVERFLOW_CHAINS.get(lane, []), payg_provider)
            if allow_payg
            else []
        )
    else:
        if backend not in VALID_BACKENDS:
            raise ValueError(f"Unsupported backend: {backend}")
        first_match = next((m for b, m in effective_chain if b == backend), None)
        chosen_model = model or first_match or DEFAULT_MODELS.get(lane, {}).get(backend)
        if not chosen_model:
            raise ValueError(
                f"no default model for backend={backend} lane={lane}; pass --model."
            )
        if backend == "opencode":
            validate_opencode_model(chosen_model, allow_payg=allow_payg)
        if lane == "external-review":
            allowed_grok = backend == "grok"
            allowed_payg_grok = (
                backend == "opencode"
                and allow_payg
                and chosen_model.startswith("openrouter/x-ai/")
            )
            if not (allowed_grok or allowed_payg_grok):
                raise ValueError(
                    "Lane 'external-review' enforces strict xAI Grok isolation: only "
                    "--backend grok, or --backend opencode --allow-payg with an "
                    "'openrouter/x-ai/*' model, is permitted."
                )
        chain = [(backend, chosen_model)]

    files = list(attached_files or [])
    attempts: list[dict[str, object]] = []
    winner: dict[str, object] | None = None
    for b, m in chain:
        res = run_attempt(
            backend=b,
            model=m,
            lane=lane,
            prompt_text=prompt_text,
            attached_files=files,
            repo_dir=repo_dir,
            timeout=timeout,
            allow_payg=allow_payg,
            aws_region=aws_region,
            aws_profile=aws_profile,
        )
        attempts.append({k: v for k, v in res.items() if k != "text"})
        if res["status"] == "ok":
            winner = res
            break

    envelope: dict[str, object] = {
        "status": "ok" if winner else "error",
        "lane": lane,
        "allow_payg": allow_payg,
        "payg_provider": payg_provider if allow_payg else None,
        "backend_used": winner["backend"] if winner else None,
        "model_used": winner["model"] if winner else None,
        "elapsed_s": winner["elapsed_s"] if winner else None,
        "tool_calls": winner["tool_calls"] if winner else 0,
        "cost_or_prem": winner["cost_usd"] if winner else 0.0,
        "attempts": attempts,
        "text": str(winner["text"]) if winner else "",
    }
    if not winner:
        envelope["error"] = (
            str(attempts[-1].get("error") or "all attempts failed")
            if attempts
            else "no attempts executed"
        )
    return envelope


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Dispatch read-only/research/review prompts across non-PAYG external AI harnesses with failover."
    )
    parser.add_argument("--lane", required=True, choices=sorted(list(LANE_CHAINS.keys()) + ["panel"]))
    parser.add_argument(
        "--playbook",
        choices=sorted(PLAYBOOKS.keys()),
        default=None,
        help="Optional first-person operator rubric prepended to the prompt.",
    )
    parser.add_argument(
        "--backend",
        default="auto",
        choices=("auto", "copilot", "opencode", "claude", "grok"),
        help="Backend to run, or 'auto' for ordered lane failover (default: auto).",
    )
    parser.add_argument("--model", help="Optional model override when --backend is explicit.")
    prompt_group = parser.add_mutually_exclusive_group(required=True)
    prompt_group.add_argument("--prompt", help="Prompt text.")
    prompt_group.add_argument("--prompt-file", help="Path to UTF-8 prompt file.")
    parser.add_argument("--file", action="append", default=[], help="Attach file(s) (repeatable).")
    parser.add_argument("--repo-dir", help="Public repo directory (required for --lane repo-audit; optional for --lane external-review).")
    parser.add_argument(
        "--timeout",
        type=int,
        default=None,
        help="Per-attempt timeout in seconds (default: 240 for external-review, 150 otherwise).",
    )
    parser.add_argument("--out-md", help="Optional path to write extracted Markdown response.")
    parser.add_argument("--out-json", help="Optional path to write full JSON envelope.")
    parser.add_argument(
        "--allow-payg",
        action="store_true",
        default=False,
        help="Opt in to PAYG/credit overflow via isolated OpenCode (Google AI Studio credits for research/audit, OpenRouter #1 -> Amazon Bedrock #2). Disabled by default.",
    )
    parser.add_argument(
        "--payg-provider",
        choices=("auto", "google", "openrouter", "bedrock"),
        default="auto",
        help="When --allow-payg is set, restrict overflow to a single provider or use 'auto' lane order.",
    )
    parser.add_argument(
        "--aws-region",
        default=os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "us-east-1",
        help="AWS region for --allow-payg Amazon Bedrock runs (default: us-east-1).",
    )
    parser.add_argument(
        "--aws-profile",
        default=None,
        help="Optional AWS CLI profile for --allow-payg Amazon Bedrock runs.",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        overrides = load_router_overrides()
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.lane == "repo-audit":
        if not args.repo_dir:
            print("Error: --repo-dir is required for --lane repo-audit.", file=sys.stderr)
            return 2
        try:
            repo_dir = validate_repo_dir(args.repo_dir, overrides=overrides)
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
    elif args.lane == "external-review":
        if args.repo_dir:
            try:
                repo_dir = validate_repo_dir(args.repo_dir, overrides=overrides)
            except ValueError as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 2
        else:
            repo_dir = None
    else:
        if args.repo_dir:
            print(
                f"Error: --repo-dir is only allowed with --lane repo-audit or --lane external-review (got {args.lane}).",
                file=sys.stderr,
            )
            return 2
        repo_dir = None

    effective_timeout = (
        args.timeout
        if args.timeout is not None
        else (240 if args.lane == "external-review" else 150)
    )

    if args.lane == "panel" and (args.backend != "auto" or args.model):
        print("Error: --lane panel does not accept --backend or --model overrides.", file=sys.stderr)
        return 2

    if args.model and args.backend == "auto":
        print("Error: --model requires an explicit --backend.", file=sys.stderr)
        return 2

    if args.prompt_file:
        p = Path(args.prompt_file).expanduser().resolve()
        if not p.is_file():
            print(f"Error: --prompt-file not found: {p}", file=sys.stderr)
            return 2
        prompt_text = p.read_text(encoding="utf-8")
    else:
        prompt_text = args.prompt

    prompt_text = apply_playbook(prompt_text, args.playbook)

    attached_files: list[Path] = []
    for raw_f in args.file:
        fp = Path(raw_f).expanduser().resolve()
        if not fp.is_file():
            print(f"Error: --file not found: {fp}", file=sys.stderr)
            return 2
        attached_files.append(fp)

    if args.lane == "panel":
        panel_slots = overrides["panel_slots"]
        assert isinstance(panel_slots, list)
        envelope, text, rc = run_panel(
            prompt_text=prompt_text,
            attached_files=attached_files,
            timeout=args.timeout,
            playbook=args.playbook,
            allow_payg=args.allow_payg,
            payg_provider=args.payg_provider,
            aws_region=args.aws_region,
            aws_profile=args.aws_profile,
            panel_slots=panel_slots,
        )
        if args.out_md and rc == 0:
            out_md = Path(args.out_md).expanduser().resolve()
            out_md.parent.mkdir(parents=True, exist_ok=True)
            out_md.write_text(text, encoding="utf-8")
            envelope["out_md"] = str(out_md)
            envelope["chars"] = len(text)
        else:
            envelope["text"] = text
        out_str = json.dumps(envelope, indent=2)
        if args.out_json:
            out_json = Path(args.out_json).expanduser().resolve()
            out_json.parent.mkdir(parents=True, exist_ok=True)
            out_json.write_text(out_str, encoding="utf-8")
        print(out_str)
        return rc

    try:
        envelope = dispatch_lane(
            lane=args.lane,
            backend=args.backend,
            model=args.model,
            prompt_text=prompt_text,
            attached_files=attached_files,
            repo_dir=repo_dir,
            timeout=effective_timeout,
            allow_payg=args.allow_payg,
            payg_provider=args.payg_provider,
            aws_region=args.aws_region,
            aws_profile=args.aws_profile,
            overrides=overrides,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    text = str(envelope.get("text") or "")
    if args.out_md and envelope.get("status") == "ok":
        out_md = Path(args.out_md).expanduser().resolve()
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(text, encoding="utf-8")
        envelope.pop("text", None)
        envelope["out_md"] = str(out_md)
        envelope["chars"] = len(text)

    out_str = json.dumps(envelope, indent=2)
    if args.out_json:
        out_json = Path(args.out_json).expanduser().resolve()
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(out_str, encoding="utf-8")

    print(out_str)
    return 0 if envelope.get("status") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
