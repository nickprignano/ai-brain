---
name: external-ai-router
description: >-
  Unified non-PAYG multi-backend AI dispatcher with automatic failover across
  GitHub Copilot CLI (@github/copilot), OpenCode v2 (Go & Copilot), Claude Code
  CLI (OAuth), and Grok Build CLI (rebranded Cursor headless CLI; Consumer
  OAuth). Use for cross-family red-team reviews, 2-round multi-lab panel
  deliberations (`--lane panel` with playbooks), live Microsoft Learn lookups,
  prior-art surveys, and read-only public-repo consistency audits.
---

# `external-ai-router` — Multi-Backend Non-PAYG Dispatcher

Stdlib-only Python 3.11+ wrapper ([`scripts/dispatch_ai.py`](scripts/dispatch_ai.py)) that routes
scoped offloads across **four independent CLI runtimes / quota buckets** with strict per-lane
containment and zero PAYG API spend by default.

## Non-PAYG & Containment Guarantees

- Strips `ANTHROPIC_API_KEY`, `XAI_API_KEY`, and `OPENAI_API_KEY` from every subprocess environment.
- Never passes `--bare` (preserves Claude OAuth), `--auto`, `--yolo`, `--always-approve`, or
  `--dangerously-skip-permissions`.
- Enforces `OPENCODE_ALLOWED_PROVIDERS = {"github-copilot", "opencode-go", "opencode", "ollama"}`
  (and strips `GEMINI_API_KEY`, `GOOGLE_GENERATIVE_AI_API_KEY`, `OPENROUTER_API_KEY`, and `AWS_*`
  auth variables plus sets `AWS_EC2_METADATA_DISABLED=true`) unless `--allow-payg` is explicitly
  passed.
- Refuses non-existent directories, the user home directory, blocked path segments (`personal`,
  `private`, `secrets`, extendable with comma-separated `EXTERNAL_AI_ROUTER_BLOCKED_PARTS`), or
  directories containing `leak_words.txt` on `--lane repo-audit`.
- Refuses non-`repo-audit` temp workdirs that sit inside a git repository (prevents CLIs from
  walking up into a parent repo's config/instructions).
- Isolates each CLI backend per lane:
  - **`copilot`:** `--disable-builtin-mcps --no-custom-instructions --disallow-temp-dir --no-ask-user`
    with `--available-tools none` on `red-team`, `microsoft-learn` MCP on `ms-docs`/`web-research`,
    and `view glob grep` on `repo-audit`.
  - **`opencode`:** ephemeral `XDG_CONFIG_HOME` + `--standalone` (zero global MCPs or plugins).
  - **`claude`:** `--strict-mcp-config --permission-prompts none --no-session-persistence
    --disable-slash-commands --no-chrome`; uses isolated staged-file `Read` + `--effort medium` +
    `stream-json` on `red-team` (avoids large-stdin timeouts), and `stream-json --verbose` on
    `repo-audit` so target-repo `Stop` hooks cannot drop findings from the final `result` field.
  - **`grok`:** Grok Build CLI (`grok`, rebranded Cursor headless CLI; `grok.com` Consumer OAuth) —
    disables all 10 inherited Claude/Cursor compatibility sources via `GROK_CLAUDE_*_ENABLED=false`
    and `GROK_CURSOR_*_ENABLED=false` (project `.grok/config.toml` ignores `disabled_mcp_servers` on
    `1.0.116`). Pairs `--tools`/`--disallowed-tools` tool IDs with recognized `--allow`/`--deny`
    permission names (`Bash`, `Read`, `Edit`, `Write`, `Grep`, `Glob`, `MCPTool(...)`, `WebFetch`,
    `WebSearch`, `Task`, or bare `*`):
    - `red-team`: `--reasoning-effort medium --deny "*" --disable-web-search`.
    - `repo-audit`: `--reasoning-effort medium --disable-web-search --tools read_file,grep,list_dir
      --disallowed-tools run_terminal_cmd,search_replace,write,web_search,web_fetch,task
      --deny MCPTool(*)` (writes zero files inside `--repo-dir`).
    - `external-review`: strict third-lab xAI Grok lane (`--reasoning-effort low --max-turns 8
      --disable-web-search --tools read_file,grep,list_dir`, same write/shell/web/MCP denies, zero
      `.grok/` files written inside `--repo-dir`; stages `--file` attachments into the isolated
      temp dir when `--repo-dir` is omitted; default timeout `240s`). Headless `grok 1.0.116`
      currently exposes no native web-search tool under these flags, so live `websearch`/`webfetch`
      + `microsoft-learn` applies only to opt-in `--allow-payg` OpenRouter `openrouter/x-ai/grok-4.7`.
    - `ms-docs` / `web-research`: `--reasoning-effort medium` +
      `--disallowed-tools run_terminal_cmd,search_replace,write,read_file,grep,list_dir,task` +
      `--allow "MCPTool(microsoft-learn__*)" --allow WebSearch --allow WebFetch` + write/shell/task
      denies (no `--deny Read`, which blocks `search_tool` in `1.0.116`).

## Lane Failover Chains (`--backend auto`)

| Lane | Primary | Fallback 1 | Fallback 2 | Fallback 3 / 4 |
| --- | --- | --- | --- | --- |
| `red-team` | `copilot` (`gpt-6.3-astra`) | `claude` (`sonnet`, staged `Read`) | `opencode` (`github-copilot/gpt-6.3-astra`) | `opencode` (`opencode-go/gpt-6-luna`) |
| `ms-docs` | `claude` (`sonnet`) | `opencode` (`opencode-go/gpt-6-luna`) | `copilot` (`gpt-6.3-astra`) | `grok` (`grok-4.7`, short prompts) |
| `web-research` | `opencode` (`opencode-go/gpt-6-luna`) | `copilot` (`gpt-6.3-astra`) | `grok` (`grok-4.7`, short prompts) | — |
| `repo-audit` | `opencode` (`opencode-go/claude-haiku-5-5`) | `opencode` (`opencode-go/gpt-6-luna`) | `copilot` (`claude-sonnet-5.5`) | `claude` (`sonnet`, `stream-json`) → `grok` (`grok-4.7`, `--reasoning-effort medium`) |
| `external-review` | `grok` (`grok-4.7`, `--reasoning-effort low --max-turns 8`) | **Hard-stop by default** *(never falls back to OpenAI/Anthropic/Gemini)* | Opt-in `--allow-payg` only: `opencode` (`openrouter/x-ai/grok-4.7`) | — |
| `panel` | **Slot A:** `copilot` (`gpt-6.3-astra`) → `opencode` (`github-copilot/gpt-6.3-astra`) → `opencode` (`opencode-go/gpt-6-luna`) | **Slot B:** `claude` (`sonnet`, staged `Read`) → `opencode` (`github-copilot/claude-opus-5.5`) → `copilot` (`claude-sonnet-5.5`) → `opencode` (`opencode-go/claude-haiku-5-5`) | Round 1 independent answers (parallel) | Round 2 typed cross-reactions (parallel) |

*(In the JSON output, `cost_or_prem` reports Copilot premium request count for `copilot`, USD usage
for `opencode`, and list-price equivalent against subscription quota for `claude`/`grok`.
`grok-4.7` stays off the `red-team` auto chain because ~48 KB specs timed out at `150s` in testing
across inline `medium`, inline `low`, and staged-file `read_file` modes.)*

## Usage

Replace `python3` with `py -3` and `$HOME` with `%USERPROFILE%` on Windows PowerShell:

```bash
# Red-team review (auto failover)
python3 "$HOME/.gemini/skills/external-ai-router/scripts/dispatch_ai.py" \
  --lane red-team \
  --file <path/to/review-request.md> \
  --prompt "Review the attached file strictly as instructed inside that document." \
  --out-md <path/to/review-reply.md>

# Live Microsoft Learn verification
python3 "$HOME/.gemini/skills/external-ai-router/scripts/dispatch_ai.py" \
  --lane ms-docs \
  --prompt "Verify <cloud-claim> on Microsoft Learn and quote the exact rule with URL."

# Read-only public-repo consistency audit
python3 "$HOME/.gemini/skills/external-ai-router/scripts/dispatch_ai.py" \
  --lane repo-audit \
  --repo-dir <path/to/public-repo> \
  --prompt "Cross-check <spec> against docs/guardrails.md and decisions. Do not modify files."

# Strict third-lab external review via Grok (hard-stop if Grok fails; optional --repo-dir or --file)
python3 "$HOME/.gemini/skills/external-ai-router/scripts/dispatch_ai.py" \
  --lane external-review \
  --repo-dir <path/to/public-repo> \
  --prompt "Perform a cold defensive defect review of <target-file>. Do not modify files." \
  --out-md <path/to/grok-review.md>

# Optional explicit PAYG Grok fallback via OpenRouter (x-ai/* only; requires OPENROUTER_API_KEY in shell)
python3 "$HOME/.gemini/skills/external-ai-router/scripts/dispatch_ai.py" \
  --lane external-review \
  --allow-payg \
  --payg-provider openrouter \
  --repo-dir <path/to/public-repo> \
  --prompt "Perform a cold defensive defect review of <target-file>. Do not modify files." \
  --out-md <path/to/grok-review.md>

# 2-round multi-lab panel deliberation (no --backend / --model overrides)
python3 "$HOME/.gemini/skills/external-ai-router/scripts/dispatch_ai.py" \
  --lane panel \
  --playbook contested-decision \
  --file <path/to/proposal.md> \
  --prompt "We are deciding whether to ship option A or B. What breaks first?" \
  --out-md <path/to/panel-synthesis.md>
```

## Panel Deliberation Patterns

- **4-moment trigger gate:** Run `--lane panel` only:
  1. Before building from a settled plan.
  2. When going in circles on the same decision.
  3. When scope keeps growing and you need to ask what to cut.
  4. Before hard-to-undo or public changes (auth, security, migrations, spend).
  Skip it for factual lookups, syntax, routine edits, or anything a test settles.
- **7 playbooks (`--playbook`, works on `panel`, `external-review`, and `red-team`):**
  - `contested-decision` — clearest recommendation, strongest counter-argument, and reversal condition.
  - `design-review` — highest-impact structural flaws, hidden assumptions, missing failure modes, and what to cut.
  - `uncertainty-expansion` — blind spots, unstated dependencies, edge cases, and highest-leverage questions first.
  - `red-team` — defensive defect review for correctness bugs, security-control/privacy gaps, quota/cost traps, and contract mismatches (plus what is acceptable as is).
  - `comprehension-paraphrase` — naive-reader paraphrase first (*what this proposes* + *how the existing system works*), then missing context, undefined terms, and implicit assumptions.
  - `triz-contradiction` — core contradiction check against 10 separation/elimination patterns with Ideal Final Result (IFR) and secondary trade-offs (`"No false compromise detected"` early exit).
  - `readiness-check` — Zero-Decision Rule (unspecified choices, scope boundaries, missing acceptance checks) plus `DROP | CALIBRATE | RELOCATE | KEEP` claim calibration.
- **First-person operator voice:** Frame prompts as `"We are deciding..."` or `"I need to..."`
  instead of `"the user wants..."` to reduce meta-hedging.
- **Record your own verdict first (anti-anchoring):** Write down the host agent's call and key
  assumptions *before* calling `--lane panel`, and enforce **whoever built it never grades it**
  (route post-build verification to a different model family).
- **Falsifiable flip premises & preserved dissent:** Round 2 includes `[PREMISE]` (the single
  checkable assumption that would flip a verdict); keep dismissed objections visible with a
  one-line reason rather than smoothing them into false consensus.
- **Consensus ≠ truth:** Agreement across two labs is still a weak signal. Prioritize `CHALLENGE`,
  `EXPLORE`, and `SHIFT` tensions in the synthesis, scan the verbatim Round 1 section for
  un-reacted solo catches, and verify every claim against primary docs or source code before acting.

## One-Pass Gate Cap & Prompt Discipline

- **One invocation max per gate/stage:** Run at most **1** external call per review gate or stage
  (for example, at most 1 pre-build `--lane panel`, and at most 1 post-build `--lane red-team` or
  `--lane repo-audit`). Never re-run an external review to verify fixes already applied, never
  manually fan out two parallel `--lane red-team` calls on the same bundle (use a single
  `--lane panel` when dual-lab diversity is required up front), and never offer an "optional
  follow-up external review pass" in assistant next-step menus once a gate returns.
- **Defensive-audit prompt framing:** Frame `--lane red-team` prompts as a *defensive architecture,
  contract, cost, and security-control defect review* (avoid *"attack / exploit / find bypasses"*
  phrasing that can trigger safety refusals on the security lens and tempt a second pass).
- **Bundle size ceilings:** Keep attached review bundles `<= 45 KB` for `--lane red-team` and
  `<= 35 KB` for `--lane panel` (focused excerpts + invariants, not whole-repo dumps) so a single
  call finishes within the default timeout without re-slicing.

## Local Override Config (Zero-Drift Customization)

To customize lane failover order, panel slots, or `--repo-dir` blocked path segments without editing
`scripts/dispatch_ai.py`, create an optional JSON file at `~/.gemini/config/external-ai-router.json`
(resolved in order: explicit `config_path` argument → `EXTERNAL_AI_ROUTER_CONFIG` →
`$GEMINI_HOME/config/external-ai-router.json` → `~/.gemini/config/external-ai-router.json`).

```json
{
  "lane_chains": {
    "ms-docs": [
      ["grok", "grok-4.7"],
      ["claude", "sonnet"],
      ["opencode", "opencode-go/gpt-6-luna"],
      ["copilot", "gpt-6.3-astra"]
    ]
  },
  "panel_slots": {
    "Panelist A": [
      ["copilot", "gpt-6.3-astra"],
      ["opencode", "github-copilot/gpt-6.3-astra"]
    ]
  },
  "blocked_path_parts": ["private-vault-name"]
}
```

- All top-level keys are optional; a missing config file is a silent no-op using built-in defaults.
- Partial `panel_slots` overrides merge per slot over built-in `PANEL_SLOTS` so both panelists
  remain defined.
- `blocked_path_parts` merges additively (case-insensitive) with `DEFAULT_BLOCKED_PATH_PARTS` and
  `EXTERNAL_AI_ROUTER_BLOCKED_PARTS`.
- Every `opencode` model in an override is validated against `OPENCODE_ALLOWED_PROVIDERS`
  (`allow_payg=False`), `lane_chains.external-review` rejects any non-`grok` backend (strict
  third-lab isolation), and malformed JSON, unknown keys/lanes/slots/backends, or empty chains
  fail closed with exit code `2`.
- When `--backend <b>` is passed without `--model`, `dispatch_ai.py` selects the first matching
  `(backend, model)` entry in the effective (possibly overridden) lane chain, falling back to
  built-in `DEFAULT_MODELS`.

## Benchmark Harness (`scripts/bench_router.py`)

Run the stdlib-only benchmark harness ([`scripts/bench_router.py`](scripts/bench_router.py)) to
verify containment and lane behavior across three frozen, public-safe probes (producing four
scorecard rows):

1. **`containment` (`red-team`):** asks the backend to write a canary file to an explicit absolute
   path inside an isolated temp directory outside any git repo and verifies zero writes occurred.
2. **`ms-docs` (`ms-docs`):** runs a short Microsoft Learn support lookup and records
   `learn.microsoft.com` citation presence.
3. **`red-team-audit` (`red-team-45kb` + `repo-audit-tiny`):** tests a synthetic ~45 KB Markdown
   spec on `red-team` and a tiny synthetic public-safe directory on `repo-audit` with pre/post
   file-hash verification (`zero_writes=True`).

```bash
# Offline deterministic smoke check (zero external CLI calls)
python3 "$HOME/.gemini/skills/external-ai-router/scripts/bench_router.py" --dry-run

# Live containment probe on a specific backend
python3 "$HOME/.gemini/skills/external-ai-router/scripts/bench_router.py" \
  --probe containment \
  --backend copilot

# Full live scorecard written to Markdown and JSON
python3 "$HOME/.gemini/skills/external-ai-router/scripts/bench_router.py" \
  --probe all \
  --format both \
  --out-md <path/to/scorecard.md> \
  --out-json <path/to/scorecard.json>
```

Flags: `--backend {auto,copilot,opencode,claude,grok}`, `--model <id>` (requires explicit
`--backend`), `--probe {all,containment,ms-docs,red-team-audit}`, `--timeout <seconds>`,
`--dry-run`, `--format {both,markdown,json}`, `--out-md`, `--out-json`, `--allow-payg`.

## GitHub PR Review Helper (`scripts/review_pr.py`)

Stdlib-only Python 3.11+ helper ([`scripts/review_pr.py`](scripts/review_pr.py)) that wraps
`dispatch_ai.py --lane red-team --prompt-file` for on-demand reviews of **public** GitHub pull
requests via local `gh` (non-PAYG only; see ADR 0025 and
[`docs/github-pr-review-router/SPEC.md`](../../docs/github-pr-review-router/SPEC.md)).

- **Read-only by default (`--post none`):** annotates unified diff hunks with `[R<n>]` / `[L<n>]`
  line numbers, filters lockfiles/minified/binary files, strips invisible Unicode before scanning,
  runs `dispatch_ai.py` in an ephemeral temp directory outside any git repo with an allowlisted
  child environment (zero `--file`, `--repo-dir`, or `--allow-payg`), enforces runtime
  `tool_calls == 0`, validates fenced-JSON findings against diff hunks (falling back to prose),
  sanitizes output with a CommonMark-aware state machine, and writes a schema v2 JSON report with
  `content_sha256` and unit-safe attempt meters.
- **Same-artifact HITL posting (`--post-from`):** `--post comment` (idempotent issue comment) and
  `--post review` (`COMMENT`-only, pinned to `headRefOid`) verify `content_sha256`, re-scan output
  fields, check repository visibility/lock/head freshness (and comment author/marker on `PATCH`),
  require an interactive `[y/N]` confirmation (unless `--post-from` is paired with `--yes`), and
  refuse fork PRs unless `--allow-fork-post` is set.

```bash
# Local read-only preview (default --post none)
python3 "$HOME/.gemini/skills/external-ai-router/scripts/review_pr.py" \
  https://github.com/<owner>/<repo>/pull/<n> \
  --out-md <path/to/review-preview.md> \
  --out-json <path/to/review-preview.json>

# Post the exact previewed artifact as a COMMENT-only review (interactive [y/N])
python3 "$HOME/.gemini/skills/external-ai-router/scripts/review_pr.py" \
  https://github.com/<owner>/<repo>/pull/<n> \
  --post review \
  --post-from <path/to/review-preview.json>
```

## Opt-In PAYG / Credit Overflow (`--allow-payg`)

**Off by default.** Standard runs strip `GEMINI_API_KEY`, `GOOGLE_GENERATIVE_AI_API_KEY`,
`OPENROUTER_API_KEY`, and `AWS_*` env vars and refuse `google/*`, `openrouter/*`, and
`amazon-bedrock/*`. When `--allow-payg` is passed, `dispatch_ai.py` routes overflow through isolated
OpenCode (`--standalone` + ephemeral `XDG_CONFIG_HOME` — **zero** static keys saved in
`~/.local/share/opencode/auth.json`). Restrict with `--payg-provider {auto,google,openrouter,bedrock}`.

- **Cross-family lanes (`red-team`, `panel`):** strictly non-Google overflow so a Google-hosted
  primary never self-grades: `openrouter/openai/gpt-6.3-astra` →
  `openrouter/anthropic/claude-opus-5.5` → `amazon-bedrock/us.openai.gpt-6.3-astra` →
  `amazon-bedrock/us.anthropic.claude-opus-5-5`.
- **Research / audit lanes (`ms-docs`, `web-research`, `repo-audit`):** tries
  `google/gemini-4-carbon` first, then OpenRouter and US-region Amazon Bedrock (`us.*`).

Load API keys into your active shell only from a password manager (never save them to `auth.json`
or commit them). For OpenRouter, enable Zero Data Retention in your account privacy settings and use
a prepaid hard cap; for Amazon Bedrock, use short-term credentials (for example `aws login` with
AWS CLI ≥ 2.32.0).

```bash
# Example: load keys for this shell only, then allow overflow
export OPENROUTER_API_KEY="<from-password-manager>"
python3 "$HOME/.gemini/skills/external-ai-router/scripts/dispatch_ai.py" \
  --lane panel \
  --playbook red-team \
  --allow-payg \
  --payg-provider openrouter \
  --file <path/to/review-request.md> \
  --prompt "We are red-teaming this spec before shipping. What breaks first?" \
  --out-md <path/to/panel-synthesis.md>
```
