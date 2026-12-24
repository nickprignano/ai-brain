"""Offline unit tests for skills/external-ai-router/scripts/dispatch_ai.py."""

from __future__ import annotations

import importlib.util
import io
import itertools
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

DISPATCH_PATH = (
    Path(__file__).resolve().parents[1]
    / "skills"
    / "external-ai-router"
    / "scripts"
    / "dispatch_ai.py"
)
SPEC = importlib.util.spec_from_file_location("dispatch_ai", DISPATCH_PATH)
assert SPEC is not None and SPEC.loader is not None
dispatch_ai = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dispatch_ai)


class ExternalAiRouterTests(unittest.TestCase):
    def test_clean_env_strips_payg_by_default(self) -> None:
        fake_env = {
            "PATH": os.environ.get("PATH", ""),
            "ANTHROPIC_API_KEY": "sk-ant-test",
            "XAI_API_KEY": "xai-test",
            "OPENAI_API_KEY": "sk-openai-test",
            "GEMINI_API_KEY": "gem-test",
            "GOOGLE_GENERATIVE_AI_API_KEY": "ggai-test",
            "OPENROUTER_API_KEY": "or-test",
            "AWS_ACCESS_KEY_ID": "AKIA_TEST",
            "AWS_PROFILE": "dev",
        }
        with mock.patch.dict(os.environ, fake_env, clear=True):
            env = dispatch_ai.clean_env(allow_payg=False)
        for key in (
            "ANTHROPIC_API_KEY",
            "XAI_API_KEY",
            "OPENAI_API_KEY",
            "GEMINI_API_KEY",
            "GOOGLE_GENERATIVE_AI_API_KEY",
            "OPENROUTER_API_KEY",
            "AWS_ACCESS_KEY_ID",
            "AWS_PROFILE",
        ):
            self.assertNotIn(key, env)
        self.assertEqual(env.get("AWS_EC2_METADATA_DISABLED"), "true")

    def test_clean_env_allow_payg_keeps_opt_in_vars(self) -> None:
        fake_env = {
            "ANTHROPIC_API_KEY": "sk-ant-test",
            "XAI_API_KEY": "xai-test",
            "OPENAI_API_KEY": "sk-openai-test",
            "OPENROUTER_API_KEY": "or-test",
            "GEMINI_API_KEY": "gem-test",
        }
        with mock.patch.dict(os.environ, fake_env, clear=True):
            env = dispatch_ai.clean_env(
                allow_payg=True,
                aws_region="us-west-2",
                aws_profile="sandbox",
            )
        self.assertNotIn("ANTHROPIC_API_KEY", env)
        self.assertNotIn("XAI_API_KEY", env)
        self.assertNotIn("OPENAI_API_KEY", env)
        self.assertEqual(env.get("OPENROUTER_API_KEY"), "or-test")
        self.assertEqual(env.get("GEMINI_API_KEY"), "gem-test")
        self.assertEqual(env.get("AWS_REGION"), "us-west-2")
        self.assertEqual(env.get("AWS_PROFILE"), "sandbox")

    def test_validate_opencode_model(self) -> None:
        for model in (
            "github-copilot/gpt-6.3-astra",
            "opencode-go/gpt-6-luna",
            "opencode/test-model",
            "ollama/gemma4:latest",
        ):
            dispatch_ai.validate_opencode_model(model, allow_payg=False)

        for payg_model in (
            "google/gemini-4-carbon",
            "openrouter/openai/gpt-6.3-astra",
            "amazon-bedrock/us.anthropic.claude-sonnet-5-5",
        ):
            with self.assertRaises(ValueError):
                dispatch_ai.validate_opencode_model(payg_model, allow_payg=False)
            dispatch_ai.validate_opencode_model(payg_model, allow_payg=True)

        for bad_model in ("no-slash", "unknown-provider/model"):
            with self.assertRaises(ValueError):
                dispatch_ai.validate_opencode_model(bad_model, allow_payg=True)

    def test_validate_repo_dir(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            clean_dir = Path(td) / "public-repo"
            clean_dir.mkdir()
            self.assertEqual(dispatch_ai.validate_repo_dir(str(clean_dir)), clean_dir.resolve())

            with self.assertRaises(ValueError):
                dispatch_ai.validate_repo_dir(str(Path(td) / "missing-dir"))

            with self.assertRaises(ValueError):
                dispatch_ai.validate_repo_dir(str(Path.home()))

            for blocked in ("personal", "private", "secrets"):
                bdir = Path(td) / blocked / "repo"
                bdir.mkdir(parents=True)
                with self.assertRaises(ValueError):
                    dispatch_ai.validate_repo_dir(str(bdir))

            custom_dir = Path(td) / "customvault" / "repo"
            custom_dir.mkdir(parents=True)
            with (
                mock.patch.dict(os.environ, {dispatch_ai.BLOCKED_PATH_PARTS_ENV: "CustomVault, other"}),
                self.assertRaises(ValueError),
            ):
                dispatch_ai.validate_repo_dir(str(custom_dir))

            marker_dir = Path(td) / "marked-repo"
            marker_dir.mkdir()
            (marker_dir / "leak_words.txt").write_text("placeholder\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                dispatch_ai.validate_repo_dir(str(marker_dir))

    def test_filter_payg_chain(self) -> None:
        chain = [
            ("opencode", "google/gemini-4-carbon"),
            ("opencode", "openrouter/openai/gpt-6-luna"),
            ("opencode", "amazon-bedrock/us.openai.gpt-6-luna"),
        ]
        self.assertEqual(
            dispatch_ai.filter_payg_chain(chain, "google"),
            [("opencode", "google/gemini-4-carbon")],
        )
        self.assertEqual(
            dispatch_ai.filter_payg_chain(chain, "openrouter"),
            [("opencode", "openrouter/openai/gpt-6-luna")],
        )
        self.assertEqual(
            dispatch_ai.filter_payg_chain(chain, "bedrock"),
            [("opencode", "amazon-bedrock/us.openai.gpt-6-luna")],
        )
        self.assertEqual(dispatch_ai.filter_payg_chain(chain, "auto"), chain)

    def test_output_parsers_and_panel_formatting(self) -> None:
        oc_stdout = "\n".join(
            [
                json.dumps({"type": "text", "part": {"text": "Line 1"}}),
                json.dumps({"type": "tool_use", "part": {}}),
                json.dumps({"type": "step_finish", "part": {"cost": 0.0025}}),
                "not-json",
                json.dumps({"type": "error", "error": {"message": "boom"}}),
            ]
        )
        self.assertEqual(
            dispatch_ai.parse_opencode_jsonl(oc_stdout),
            ("Line 1", 1, 0.0025, "boom"),
        )

        cp_stdout = "\n".join(
            [
                json.dumps({"type": "tool.execution_start"}),
                json.dumps({"type": "assistant.message", "data": {"content": "Verified."}}),
            ]
        )
        self.assertEqual(dispatch_ai.parse_copilot_jsonl(cp_stdout), ("Verified.", 1))

        cl_stdout = "\n".join(
            [
                json.dumps(
                    {
                        "type": "assistant",
                        "message": {
                            "content": [
                                {"type": "text", "text": "Finding A"},
                                {"type": "tool_use", "name": "Read"},
                            ]
                        },
                    }
                ),
                json.dumps(
                    {
                        "type": "result",
                        "total_cost_usd": 0.1234,
                        "is_error": False,
                    }
                ),
            ]
        )
        self.assertEqual(
            dispatch_ai.parse_claude_stream_json(cl_stdout),
            ("Finding A", 1, 0.1234, ""),
        )

        buckets, matched = dispatch_ai.parse_reactions(
            "- [CHALLENGE]: Needs a test\n- **SHIFT**: Reconsidered option B\n",
            "Panelist A",
        )
        self.assertEqual(len(matched), 2)
        self.assertEqual(len(buckets["CHALLENGE"]), 1)
        self.assertEqual(len(buckets["SHIFT"]), 1)

        r1 = {
            "Panelist A": {"backend": "copilot", "model": "gpt-6.3-astra", "text": "Position A"},
            "Panelist B": {"backend": "claude", "model": "sonnet", "text": "Position B"},
        }
        r2 = {
            "Panelist A": {"status": "ok", "text": "- [CHALLENGE]: Peer missed timeout."},
            "Panelist B": {"status": "ok", "text": "Freeform reaction without tags."},
        }
        md = dispatch_ai.format_panel_markdown("red-team", r1, r2)
        self.assertIn("Peer missed timeout.", md)
        self.assertIn("Freeform reaction without tags.", md)
        self.assertIn("Position A", md)
        self.assertIn("Position B", md)

    def test_cli_argument_guardrails(self) -> None:
        cases = [
            ["dispatch_ai.py", "--lane", "repo-audit", "--prompt", "hi"],
            ["dispatch_ai.py", "--lane", "red-team", "--repo-dir", ".", "--prompt", "hi"],
            ["dispatch_ai.py", "--lane", "panel", "--backend", "copilot", "--prompt", "hi"],
            ["dispatch_ai.py", "--lane", "red-team", "--model", "gpt-6.3-astra", "--prompt", "hi"],
        ]
        for argv in cases:
            stderr_buf = io.StringIO()
            with mock.patch.object(sys, "argv", argv), redirect_stderr(stderr_buf):
                rc = dispatch_ai.main()
            self.assertEqual(rc, 2, f"Expected exit 2 for {argv}, got {rc}")
            self.assertTrue(stderr_buf.getvalue().strip())

    def test_grok_promoted_in_repo_audit_only(self) -> None:
        self.assertIn(("grok", "grok-4.7"), dispatch_ai.LANE_CHAINS["repo-audit"])
        self.assertNotIn(("grok", "grok-4.7"), dispatch_ai.LANE_CHAINS["red-team"])

    def test_panel_premise_and_dissent_prompt(self) -> None:
        rx_prompt = dispatch_ai.build_reaction_prompt(
            original_prompt="Option A or B?",
            own_label="Panelist A",
            own_text="Pick A.",
            peer_label="Panelist B",
            peer_text="Pick B.",
        )
        self.assertIn("[PREMISE]", rx_prompt)
        self.assertIn("Preserve dissent", rx_prompt)

        buckets, matched = dispatch_ai.parse_reactions(
            "- [PREMISE]: Latency under 50 ms flips the choice to A.\n",
            "Panelist A",
        )
        self.assertEqual(len(matched), 1)
        self.assertEqual(len(buckets["PREMISE"]), 1)

        r1 = {
            "Panelist A": {"backend": "copilot", "model": "gpt-6.3-astra", "text": "Pos A"},
            "Panelist B": {"backend": "claude", "model": "sonnet", "text": "Pos B"},
        }
        r2 = {
            "Panelist A": {"status": "ok", "text": "- [PREMISE]: Check quota cap first."},
            "Panelist B": {"status": "ok", "text": "- [KEEP]: Keep rollback path."},
        }
        md = dispatch_ai.format_panel_markdown("contested-decision", r1, r2)
        self.assertIn("## Falsifiable Flip Premises (PREMISE)", md)
        self.assertIn("Check quota cap first.", md)

    def test_assert_not_in_git_repo_and_run_attempt_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fake_repo = Path(td) / "repo"
            nested = fake_repo / "sub" / "tmp"
            nested.mkdir(parents=True)
            (fake_repo / ".git").mkdir()

            with self.assertRaises(ValueError):
                dispatch_ai.assert_not_in_git_repo(nested)

            class FakeTempDir:
                def __init__(self, *args: object, **kwargs: object) -> None:
                    self._path = str(nested)

                def __enter__(self) -> str:
                    return self._path

                def __exit__(self, *args: object) -> None:
                    return None

            with (
                mock.patch.object(dispatch_ai.tempfile, "TemporaryDirectory", FakeTempDir),
                mock.patch.object(dispatch_ai.subprocess, "run") as mock_run,
            ):
                res = dispatch_ai.run_attempt(
                    backend="copilot",
                    model="gpt-6.3-astra",
                    lane="red-team",
                    prompt_text="review",
                    attached_files=[],
                    repo_dir=None,
                    timeout=30,
                )
            self.assertEqual(res["status"], "refused")
            self.assertIn("git repository", str(res["error"]))
            mock_run.assert_not_called()

    def test_run_attempt_copilot_containment(self) -> None:
        def make_proc(stdout: str) -> subprocess.CompletedProcess[str]:
            return subprocess.CompletedProcess(args=[], returncode=0, stdout=stdout, stderr="")

        stdout = json.dumps({"type": "assistant.message", "data": {"content": "OK"}})
        with (
            mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "secret", "OPENROUTER_API_KEY": "secret"}),
            mock.patch.object(dispatch_ai, "resolve_copilot_cmd", return_value=["copilot"]),
            mock.patch.object(dispatch_ai.subprocess, "run", return_value=make_proc(stdout)) as mock_run,
        ):
            res_rt = dispatch_ai.run_attempt("copilot", "gpt-6.3-astra", "red-team", "hi", [], None, 30)
            cmd_rt = mock_run.call_args.args[0]
            env_rt = mock_run.call_args.kwargs["env"]
            self.assertEqual(res_rt["status"], "ok")
            for flag in ("--disable-builtin-mcps", "--no-custom-instructions", "--disallow-temp-dir", "--no-ask-user"):
                self.assertIn(flag, cmd_rt)
            self.assertEqual(cmd_rt[cmd_rt.index("--available-tools") + 1], "none")
            self.assertNotIn("ANTHROPIC_API_KEY", env_rt)
            self.assertNotIn("OPENROUTER_API_KEY", env_rt)
            self.assertEqual(env_rt.get("AWS_EC2_METADATA_DISABLED"), "true")

            dispatch_ai.run_attempt("copilot", "gpt-6.3-astra", "ms-docs", "hi", [], None, 30)
            cmd_docs = mock_run.call_args.args[0]
            self.assertEqual(cmd_docs[cmd_docs.index("--available-tools") + 1], "microsoft-learn")

            with tempfile.TemporaryDirectory() as repo_td:
                dispatch_ai.run_attempt("copilot", "claude-sonnet-5.5", "repo-audit", "hi", [], Path(repo_td), 30)
                cmd_repo = mock_run.call_args.args[0]
                idx = cmd_repo.index("--available-tools")
                self.assertEqual(cmd_repo[idx + 1 : idx + 4], ["view", "glob", "grep"])

    def test_run_attempt_opencode_containment(self) -> None:
        captured: list[tuple[list[str], dict[str, str], dict[str, object]]] = []

        def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            env = kwargs["env"]
            assert isinstance(env, dict)
            cfg_path = Path(env["XDG_CONFIG_HOME"]) / "opencode" / "opencode.json"
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            captured.append((cmd, env, cfg))
            return subprocess.CompletedProcess(
                args=cmd,
                returncode=0,
                stdout=json.dumps({"type": "text", "part": {"text": "OK"}}),
                stderr="",
            )

        with (
            mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "or-secret"}),
            mock.patch.object(dispatch_ai, "resolve_opencode_cmd", return_value=["opencode"]),
            mock.patch.object(dispatch_ai.subprocess, "run", side_effect=fake_run),
        ):
            r_default = dispatch_ai.run_attempt(
                "opencode", "opencode-go/gpt-6-luna", "red-team", "hi", [], None, 30, allow_payg=False
            )
            self.assertEqual(r_default["status"], "ok")
            cmd0, env0, cfg0 = captured[0]
            self.assertIn("--standalone", cmd0)
            self.assertNotIn("OPENROUTER_API_KEY", env0)
            self.assertEqual(cfg0["mcp"], {"servers": {}})
            self.assertEqual(cfg0["permissions"], [{"action": "*", "resource": "*", "effect": "deny"}])
            self.assertNotIn("provider", cfg0)

            r_payg = dispatch_ai.run_attempt(
                "opencode", "openrouter/openai/gpt-6.3-astra", "red-team", "hi", [], None, 30, allow_payg=True
            )
            self.assertEqual(r_payg["status"], "ok")
            _, env1, cfg1 = captured[1]
            self.assertEqual(env1.get("OPENROUTER_API_KEY"), "or-secret")
            self.assertIn("openrouter", cfg1["provider"])

    def test_run_attempt_claude_containment(self) -> None:
        observed: list[tuple[list[str], str, bool]] = []

        with tempfile.TemporaryDirectory() as attach_td:
            spec_file = Path(attach_td) / "spec.md"
            spec_file.write_text("# Spec\n", encoding="utf-8")

            def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
                cwd = Path(str(kwargs["cwd"]))
                stdin_text = str(kwargs["input"])
                observed.append((cmd, stdin_text, (cwd / "spec.md").is_file()))
                out = json.dumps(
                    {
                        "type": "assistant",
                        "message": {"content": [{"type": "text", "text": "OK"}]},
                    }
                )
                return subprocess.CompletedProcess(args=cmd, returncode=0, stdout=out, stderr="")

            with (
                mock.patch.object(dispatch_ai, "resolve_claude_cmd", return_value=["claude"]),
                mock.patch.object(dispatch_ai.subprocess, "run", side_effect=fake_run),
            ):
                res_rt = dispatch_ai.run_attempt(
                    "claude", "sonnet", "red-team", "review", [spec_file], None, 30
                )
                self.assertEqual(res_rt["status"], "ok")
                cmd_rt, stdin_rt, staged_exists = observed[0]
                self.assertNotIn("--bare", cmd_rt)
                for flag in ("--strict-mcp-config", "--no-session-persistence", "--disable-slash-commands", "--no-chrome"):
                    self.assertIn(flag, cmd_rt)
                self.assertEqual(cmd_rt[cmd_rt.index("--effort") + 1], "medium")
                self.assertEqual(cmd_rt[cmd_rt.index("--tools") + 1], "Read")
                self.assertEqual(cmd_rt[cmd_rt.index("--output-format") + 1], "stream-json")
                self.assertIn("--verbose", cmd_rt)
                self.assertTrue(staged_exists)
                self.assertIn("./spec.md", stdin_rt)

                with tempfile.TemporaryDirectory() as repo_td:
                    dispatch_ai.run_attempt(
                        "claude", "sonnet", "repo-audit", "audit", [], Path(repo_td), 30
                    )
                cmd_repo = observed[1][0]
                self.assertNotIn("--bare", cmd_repo)
                self.assertEqual(cmd_repo[cmd_repo.index("--tools") + 1], "Read,Glob,Grep")
                self.assertEqual(cmd_repo[cmd_repo.index("--output-format") + 1], "stream-json")

    def test_run_attempt_grok_containment(self) -> None:
        def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            return subprocess.CompletedProcess(
                args=cmd,
                returncode=0,
                stdout=json.dumps({"text": "OK", "stopReason": "end_turn", "total_cost_usd": 0.01}),
                stderr="",
            )

        with (
            mock.patch.object(dispatch_ai, "resolve_grok_cmd", return_value=["grok"]),
            mock.patch.object(dispatch_ai.subprocess, "run", side_effect=fake_run) as mock_run,
        ):
            res_rt = dispatch_ai.run_attempt("grok", "grok-4.7", "red-team", "hi", [], None, 30)
            self.assertEqual(res_rt["status"], "ok")
            cmd_rt = mock_run.call_args.args[0]
            env_rt = mock_run.call_args.kwargs["env"]
            for var in dispatch_ai.GROK_DISABLE_COMPAT_ENV_VARS:
                self.assertEqual(env_rt.get(var), "false")
            self.assertEqual(cmd_rt[cmd_rt.index("--reasoning-effort") + 1], "medium")
            self.assertEqual(cmd_rt[cmd_rt.index("--deny") + 1], "*")
            self.assertIn("--disable-web-search", cmd_rt)

            with tempfile.TemporaryDirectory() as repo_td:
                repo_path = Path(repo_td)
                res_repo = dispatch_ai.run_attempt("grok", "grok-4.7", "repo-audit", "hi", [], repo_path, 30)
                self.assertEqual(res_repo["status"], "ok")
                cmd_repo = mock_run.call_args.args[0]
                env_repo = mock_run.call_args.kwargs["env"]
                for var in dispatch_ai.GROK_DISABLE_COMPAT_ENV_VARS:
                    self.assertEqual(env_repo.get(var), "false")
                self.assertEqual(cmd_repo[cmd_repo.index("--tools") + 1], "read_file,grep,list_dir")
                self.assertIn("MCPTool(*)", cmd_repo)
                self.assertFalse((repo_path / ".grok").exists())

            res_docs = dispatch_ai.run_attempt("grok", "grok-4.7", "ms-docs", "hi", [], None, 30)
            self.assertEqual(res_docs["status"], "ok")
            cmd_docs = mock_run.call_args.args[0]
            env_docs = mock_run.call_args.kwargs["env"]
            for var in dispatch_ai.GROK_DISABLE_COMPAT_ENV_VARS:
                self.assertEqual(env_docs.get(var), "false")
            self.assertIn("MCPTool(microsoft-learn__*)", cmd_docs)
            disallowed = cmd_docs[cmd_docs.index("--disallowed-tools") + 1]
            self.assertIn("read_file,grep,list_dir", disallowed)
            pairs = list(itertools.pairwise(cmd_docs))
            self.assertNotIn(("--deny", "Read"), pairs)


if __name__ == "__main__":
    unittest.main()
