"""Offline unit tests for skills/external-ai-router/scripts/dispatch_ai.py and bench_router.py."""

from __future__ import annotations

import copy
import importlib.util
import io
import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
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

BENCH_PATH = (
    Path(__file__).resolve().parents[1]
    / "skills"
    / "external-ai-router"
    / "scripts"
    / "bench_router.py"
)
BENCH_SPEC = importlib.util.spec_from_file_location("bench_router", BENCH_PATH)
assert BENCH_SPEC is not None and BENCH_SPEC.loader is not None
bench_router = importlib.util.module_from_spec(BENCH_SPEC)
BENCH_SPEC.loader.exec_module(bench_router)


class IsolatedRouterEnvTestCase(unittest.TestCase):
    """Ensure local ~/.gemini/config/external-ai-router.json never leaks into unit tests."""

    def setUp(self) -> None:
        super().setUp()
        self._fake_home_td = tempfile.TemporaryDirectory()
        self.addCleanup(self._fake_home_td.cleanup)
        self.fake_home = Path(self._fake_home_td.name)

        env_patch = mock.patch.dict(os.environ, {}, clear=False)
        env_patch.start()
        self.addCleanup(env_patch.stop)
        os.environ.pop(dispatch_ai.CONFIG_ENV, None)
        os.environ.pop(dispatch_ai.GEMINI_HOME_ENV, None)

        home_patch = mock.patch.object(Path, "home", return_value=self.fake_home)
        home_patch.start()
        self.addCleanup(home_patch.stop)


class ExternalAiRouterTests(IsolatedRouterEnvTestCase):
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
        self.assertEqual(dispatch_ai.LANE_CHAINS["external-review"], [("grok", "grok-4.7")])
        self.assertEqual(
            dispatch_ai.PAYG_OVERFLOW_CHAINS["external-review"],
            [("opencode", "openrouter/x-ai/grok-4.7")],
        )

    def test_external_review_strict_xai_isolation_and_hard_stop(self) -> None:
        calls: list[tuple[str, str]] = []

        def failing_attempt(**kwargs: object) -> dict[str, object]:
            calls.append((str(kwargs["backend"]), str(kwargs["model"])))
            return {
                "backend": kwargs["backend"],
                "model": kwargs["model"],
                "status": "timeout",
                "elapsed_s": 1.0,
                "tool_calls": 0,
                "cost_usd": 0.0,
                "error": "Timed out",
                "text": "",
            }

        with mock.patch.object(dispatch_ai, "run_attempt", side_effect=failing_attempt):
            res_default = dispatch_ai.dispatch_lane(
                lane="external-review",
                prompt_text="cold review",
                allow_payg=False,
            )
        self.assertEqual(res_default["status"], "error")
        self.assertEqual(calls, [("grok", "grok-4.7")])

        calls.clear()
        with mock.patch.object(dispatch_ai, "run_attempt", side_effect=failing_attempt):
            res_payg = dispatch_ai.dispatch_lane(
                lane="external-review",
                prompt_text="cold review",
                allow_payg=True,
                payg_provider="auto",
            )
        self.assertEqual(res_payg["status"], "error")
        self.assertEqual(
            calls,
            [("grok", "grok-4.7"), ("opencode", "openrouter/x-ai/grok-4.7")],
        )

        for provider in ("google", "bedrock"):
            calls.clear()
            with mock.patch.object(dispatch_ai, "run_attempt", side_effect=failing_attempt):
                res_filtered = dispatch_ai.dispatch_lane(
                    lane="external-review",
                    prompt_text="cold review",
                    allow_payg=True,
                    payg_provider=provider,
                )
            self.assertEqual(res_filtered["status"], "error")
            self.assertEqual(calls, [("grok", "grok-4.7")])

        for bad_kwargs in (
            {"backend": "copilot", "model": "gpt-6.3-astra", "allow_payg": False},
            {"backend": "claude", "model": "sonnet", "allow_payg": False},
            {"backend": "opencode", "model": "opencode-go/gpt-6-luna", "allow_payg": False},
            {"backend": "opencode", "model": "openrouter/openai/gpt-6.3-astra", "allow_payg": True},
            {"backend": "opencode", "model": "openrouter/x-ai/grok-4.7", "allow_payg": False},
        ):
            with self.assertRaises(ValueError):
                dispatch_ai.dispatch_lane(
                    lane="external-review",
                    prompt_text="cold review",
                    **bad_kwargs,
                )

    def test_external_review_override_rejects_non_grok(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg = Path(td) / "external-ai-router.json"
            cfg.write_text(
                json.dumps({"lane_chains": {"external-review": [["copilot", "gpt-6.3-astra"]]}}),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                dispatch_ai.load_router_overrides(cfg)

    def test_external_review_repo_dir_optional_and_containment(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            blocked_dir = Path(td) / "personal" / "repo"
            blocked_dir.mkdir(parents=True)
            stderr_buf = io.StringIO()
            with (
                mock.patch.object(
                    sys,
                    "argv",
                    [
                        "dispatch_ai.py",
                        "--lane",
                        "external-review",
                        "--repo-dir",
                        str(blocked_dir),
                        "--prompt",
                        "review",
                    ],
                ),
                redirect_stderr(stderr_buf),
            ):
                rc = dispatch_ai.main()
            self.assertEqual(rc, 2)
            self.assertIn("private-vault", stderr_buf.getvalue())

            marker_dir = Path(td) / "marked"
            marker_dir.mkdir()
            (marker_dir / "leak_words.txt").write_text("placeholder\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                dispatch_ai.validate_repo_dir(str(marker_dir))

            observed: list[tuple[list[str], dict[str, str], str, bool]] = []

            def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
                cwd = Path(str(kwargs["cwd"]))
                env = kwargs["env"]
                assert isinstance(env, dict)
                prompt_path = Path(cmd[cmd.index("--prompt-file") + 1])
                prompt_body = prompt_path.read_text(encoding="utf-8")
                observed.append((cmd, env, prompt_body, (cwd / "draft.md").is_file()))
                return subprocess.CompletedProcess(
                    args=cmd,
                    returncode=0,
                    stdout=json.dumps({"text": "OK", "stopReason": "end_turn", "total_cost_usd": 0.01}),
                    stderr="",
                )

            draft = Path(td) / "draft.md"
            draft.write_text("# Draft\n", encoding="utf-8")
            with (
                mock.patch.object(dispatch_ai, "resolve_grok_cmd", return_value=["grok"]),
                mock.patch.object(dispatch_ai.subprocess, "run", side_effect=fake_run),
            ):
                res_staged = dispatch_ai.run_attempt(
                    "grok", "grok-4.7", "external-review", "review", [draft], None, 240
                )
            self.assertEqual(res_staged["status"], "ok")
            cmd0, env0, prompt0, staged_exists = observed[0]
            self.assertTrue(staged_exists)
            self.assertIn("./draft.md", prompt0)
            self.assertEqual(cmd0[cmd0.index("--reasoning-effort") + 1], "low")
            self.assertEqual(cmd0[cmd0.index("--max-turns") + 1], "8")
            self.assertIn("--disable-web-search", cmd0)
            self.assertEqual(cmd0[cmd0.index("--tools") + 1], "read_file,grep,list_dir")
            for denied in ("Bash", "Edit", "Write", "WebFetch", "WebSearch", "Task", "MCPTool(*)"):
                self.assertIn(denied, cmd0)
            for var in dispatch_ai.GROK_DISABLE_COMPAT_ENV_VARS:
                self.assertEqual(env0.get(var), "false")

            pub_repo = Path(td) / "public-repo"
            pub_repo.mkdir()
            with (
                mock.patch.object(dispatch_ai, "resolve_grok_cmd", return_value=["grok"]),
                mock.patch.object(dispatch_ai.subprocess, "run", side_effect=fake_run),
            ):
                res_repo = dispatch_ai.run_attempt(
                    "grok", "grok-4.7", "external-review", "review", [], pub_repo, 240
                )
            self.assertEqual(res_repo["status"], "ok")
            self.assertFalse((pub_repo / ".grok").exists())

            captured_timeouts: list[int] = []

            def capture_dispatch(**kwargs: object) -> dict[str, object]:
                captured_timeouts.append(int(kwargs["timeout"]))
                return {
                    "status": "ok",
                    "lane": kwargs["lane"],
                    "allow_payg": False,
                    "payg_provider": None,
                    "backend_used": "grok",
                    "model_used": "grok-4.7",
                    "elapsed_s": 0.1,
                    "tool_calls": 0,
                    "cost_or_prem": 0.0,
                    "attempts": [],
                    "text": "OK",
                }

            with (
                mock.patch.object(dispatch_ai, "dispatch_lane", side_effect=capture_dispatch),
                mock.patch.object(
                    sys, "argv", ["dispatch_ai.py", "--lane", "external-review", "--prompt", "hi"]
                ),
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(dispatch_ai.main(), 0)
            with (
                mock.patch.object(dispatch_ai, "dispatch_lane", side_effect=capture_dispatch),
                mock.patch.object(
                    sys, "argv", ["dispatch_ai.py", "--lane", "red-team", "--prompt", "hi"]
                ),
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(dispatch_ai.main(), 0)
            self.assertEqual(captured_timeouts, [240, 150])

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

    def test_run_attempt_ignores_tempdir_cleanup_errors(self) -> None:
        captured_kwargs: dict[str, object] = {}
        real_tempdir = tempfile.TemporaryDirectory

        class FakeTempDir:
            def __init__(self, *args: object, **kwargs: object) -> None:
                captured_kwargs.update(kwargs)
                self._td = real_tempdir()

            def __enter__(self) -> str:
                return self._td.__enter__()

            def __exit__(self, *args: object) -> bool | None:
                return self._td.__exit__(*args)

        stdout = json.dumps({"type": "assistant.message", "data": {"content": "OK"}})
        proc = subprocess.CompletedProcess(args=[], returncode=0, stdout=stdout, stderr="")
        with (
            mock.patch.object(dispatch_ai.tempfile, "TemporaryDirectory", FakeTempDir),
            mock.patch.object(dispatch_ai, "resolve_copilot_cmd", return_value=["copilot"]),
            mock.patch.object(dispatch_ai.subprocess, "run", return_value=proc),
        ):
            res = dispatch_ai.run_attempt("copilot", "gpt-6.3-astra", "red-team", "hi", [], None, 30)
        self.assertEqual(res["status"], "ok")
        self.assertIs(captured_kwargs.get("ignore_cleanup_errors"), True)

    def test_red_team_playbook_uses_defensive_framing(self) -> None:
        pb = dispatch_ai.PLAYBOOKS["red-team"]
        self.assertNotIn("Attack it adversarially", pb)
        self.assertIn("acceptable as is", pb.lower())

    def test_egm_playbooks_registered_and_wired_in_parser(self) -> None:
        self.assertIn("paraphrase", dispatch_ai.PLAYBOOKS["comprehension-paraphrase"].lower())
        self.assertIn("no false compromise detected", dispatch_ai.PLAYBOOKS["triz-contradiction"].lower())
        readiness = dispatch_ai.PLAYBOOKS["readiness-check"]
        self.assertIn("Zero-Decision", readiness)
        for tag in ("DROP", "CALIBRATE", "RELOCATE", "KEEP"):
            self.assertIn(tag, readiness)

        parser = dispatch_ai.build_parser()
        for name in ("comprehension-paraphrase", "triz-contradiction", "readiness-check"):
            args = parser.parse_args(
                ["--lane", "panel", "--playbook", name, "--prompt", "check"]
            )
            self.assertEqual(args.playbook, name)
            applied = dispatch_ai.apply_playbook("prompt", name)
            self.assertTrue(applied.startswith(f"Playbook ({name}): "))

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


class RouterOverrideConfigTests(IsolatedRouterEnvTestCase):
    def _write_cfg(self, payload: object, path: Path | None = None) -> Path:
        target = path or (self.fake_home / ".gemini" / "config" / "external-ai-router.json")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload), encoding="utf-8")
        return target

    def test_resolve_config_path_precedence(self) -> None:
        explicit = self.fake_home / "explicit.json"
        env_cfg = self.fake_home / "env-override.json"
        gemini_home = self.fake_home / "custom-gemini"

        with mock.patch.dict(
            os.environ,
            {
                dispatch_ai.CONFIG_ENV: str(env_cfg),
                dispatch_ai.GEMINI_HOME_ENV: str(gemini_home),
            },
        ):
            self.assertEqual(dispatch_ai.resolve_config_path(explicit), explicit)
            self.assertEqual(dispatch_ai.resolve_config_path(), env_cfg)

        with mock.patch.dict(os.environ, {dispatch_ai.GEMINI_HOME_ENV: str(gemini_home)}):
            self.assertEqual(
                dispatch_ai.resolve_config_path(),
                gemini_home / "config" / "external-ai-router.json",
            )

        self.assertEqual(
            dispatch_ai.resolve_config_path(),
            self.fake_home / ".gemini" / "config" / "external-ai-router.json",
        )

    def test_missing_override_file_is_noop_and_non_mutating(self) -> None:
        orig_lanes = copy.deepcopy(dispatch_ai.LANE_CHAINS)
        orig_slots = copy.deepcopy(dispatch_ai.PANEL_SLOTS)
        orig_blocked = set(dispatch_ai.DEFAULT_BLOCKED_PATH_PARTS)

        cfg = dispatch_ai.load_router_overrides()
        self.assertEqual(cfg["lane_chains"], orig_lanes)
        self.assertEqual(cfg["panel_slots"], orig_slots)
        self.assertEqual(cfg["blocked_path_parts"], [])
        self.assertEqual(dispatch_ai.LANE_CHAINS, orig_lanes)
        self.assertEqual(dispatch_ai.PANEL_SLOTS, orig_slots)
        self.assertEqual(dispatch_ai.DEFAULT_BLOCKED_PATH_PARTS, orig_blocked)

    def test_valid_override_merges_and_never_mutates_globals(self) -> None:
        orig_lanes = copy.deepcopy(dispatch_ai.LANE_CHAINS)
        orig_slots = copy.deepcopy(dispatch_ai.PANEL_SLOTS)
        orig_blocked = set(dispatch_ai.DEFAULT_BLOCKED_PATH_PARTS)

        custom_ms_docs = [
            ["grok", "grok-4.7"],
            ["claude", "sonnet"],
            ["copilot", "gpt-6.3-astra"],
        ]
        custom_panel_a = [
            ["opencode", "opencode-go/gpt-6-luna"],
            ["copilot", "gpt-6.3-astra"],
        ]
        cfg_path = self._write_cfg(
            {
                "lane_chains": {"ms-docs": custom_ms_docs},
                "panel_slots": {"Panelist A": custom_panel_a},
                "blocked_path_parts": ["VaultAlpha", "RestrictedDocs"],
            }
        )

        loaded = dispatch_ai.load_router_overrides(cfg_path)
        self.assertEqual(
            loaded["lane_chains"]["ms-docs"],
            [tuple(pair) for pair in custom_ms_docs],
        )
        self.assertEqual(loaded["lane_chains"]["red-team"], orig_lanes["red-team"])

        slots_dict = dict(loaded["panel_slots"])
        self.assertEqual([name for name, _ in loaded["panel_slots"]], ["Panelist A", "Panelist B"])
        self.assertEqual(slots_dict["Panelist A"], [tuple(pair) for pair in custom_panel_a])
        self.assertEqual(slots_dict["Panelist B"], dict(orig_slots)["Panelist B"])
        self.assertEqual(loaded["blocked_path_parts"], ["vaultalpha", "restricteddocs"])

        # Module-level defaults remain untouched.
        self.assertEqual(dispatch_ai.LANE_CHAINS, orig_lanes)
        self.assertEqual(dispatch_ai.PANEL_SLOTS, orig_slots)
        self.assertEqual(dispatch_ai.DEFAULT_BLOCKED_PATH_PARTS, orig_blocked)

        # Additive blocked_path_parts check with defaults and env var.
        with (
            tempfile.TemporaryDirectory() as td,
            mock.patch.dict(os.environ, {dispatch_ai.BLOCKED_PATH_PARTS_ENV: "envvault"}),
        ):
            parts = dispatch_ai.get_blocked_path_parts(config_path=cfg_path)
            self.assertTrue(
                {"personal", "private", "secrets", "envvault", "vaultalpha", "restricteddocs"}
                <= parts
            )
            for seg in ("personal", "envvault", "VaultAlpha"):
                blocked_dir = Path(td) / seg / "repo"
                blocked_dir.mkdir(parents=True)
                with self.assertRaises(ValueError):
                    dispatch_ai.validate_repo_dir(str(blocked_dir), config_path=cfg_path)

    def test_multi_entry_backend_selects_first_matching_model(self) -> None:
        self._write_cfg(
            {
                "lane_chains": {
                    "red-team": [
                        ["opencode", "opencode-go/gpt-6-luna"],
                        ["opencode", "github-copilot/gpt-6.3-astra"],
                        ["copilot", "gpt-6.3-astra"],
                    ]
                }
            }
        )

        def fake_attempt(**kwargs: object) -> dict[str, object]:
            return {
                "backend": kwargs["backend"],
                "model": kwargs["model"],
                "status": "ok",
                "elapsed_s": 0.02,
                "tool_calls": 0,
                "cost_usd": 0.0,
                "error": "",
                "text": "OK",
            }

        with mock.patch.object(dispatch_ai, "run_attempt", side_effect=fake_attempt) as mock_run:
            env_res = dispatch_ai.dispatch_lane(
                lane="red-team",
                backend="opencode",
                model=None,
                prompt_text="check",
            )
        self.assertEqual(env_res["status"], "ok")
        self.assertEqual(env_res["model_used"], "opencode-go/gpt-6-luna")
        self.assertEqual(mock_run.call_args.kwargs["model"], "opencode-go/gpt-6-luna")

        argv = ["dispatch_ai.py", "--lane", "red-team", "--backend", "opencode", "--prompt", "check"]
        stdout_buf = io.StringIO()
        with (
            mock.patch.object(sys, "argv", argv),
            mock.patch.object(dispatch_ai, "run_attempt", side_effect=fake_attempt),
            redirect_stdout(stdout_buf),
        ):
            rc = dispatch_ai.main()
        self.assertEqual(rc, 0)
        cli_json = json.loads(stdout_buf.getvalue())
        self.assertEqual(cli_json["model_used"], "opencode-go/gpt-6-luna")

    def test_fail_closed_invalid_override_configs(self) -> None:
        invalid_raw_cases: list[tuple[str, str]] = [
            ("invalid_json", "{not valid json"),
            ("non_object_root", json.dumps(["not", "a", "dict"])),
            ("unknown_top_key", json.dumps({"extra_key": {}})),
            ("unknown_lane", json.dumps({"lane_chains": {"nonexistent-lane": [["grok", "grok-4.7"]]}})),
            ("unknown_panel_slot", json.dumps({"panel_slots": {"Panelist C": [["claude", "sonnet"]]}})),
            ("empty_chain", json.dumps({"lane_chains": {"ms-docs": []}})),
            ("bad_pair_length", json.dumps({"lane_chains": {"ms-docs": [["grok"]]}})),
            ("unknown_backend", json.dumps({"lane_chains": {"ms-docs": [["unknown-cli", "m1"]]}})),
            ("empty_model", json.dumps({"lane_chains": {"ms-docs": [["grok", "   "]]}})),
            (
                "payg_opencode_openrouter",
                json.dumps({"lane_chains": {"red-team": [["opencode", "openrouter/openai/gpt-6.3-astra"]]}}),
            ),
            (
                "payg_opencode_google",
                json.dumps({"lane_chains": {"ms-docs": [["opencode", "google/gemini-4-carbon"]]}}),
            ),
            ("invalid_blocked_type", json.dumps({"blocked_path_parts": "not-a-list"})),
            ("empty_blocked_item", json.dumps({"blocked_path_parts": ["valid", "  "]})),
        ]

        for label, raw_content in invalid_raw_cases:
            with self.subTest(case=label):
                cfg_path = self.fake_home / f"{label}.json"
                cfg_path.write_text(raw_content, encoding="utf-8")
                with self.assertRaises(ValueError):
                    dispatch_ai.load_router_overrides(cfg_path)

                stderr_buf = io.StringIO()
                with (
                    mock.patch.dict(os.environ, {dispatch_ai.CONFIG_ENV: str(cfg_path)}),
                    mock.patch.object(
                        sys,
                        "argv",
                        ["dispatch_ai.py", "--lane", "ms-docs", "--prompt", "hi"],
                    ),
                    redirect_stderr(stderr_buf),
                ):
                    rc = dispatch_ai.main()
                self.assertEqual(rc, 2)
                self.assertTrue(stderr_buf.getvalue().strip())

    def test_dispatch_lane_failover_and_repo_dir_override_integration(self) -> None:
        self._write_cfg(
            {
                "lane_chains": {
                    "ms-docs": [
                        ["grok", "grok-4.7"],
                        ["claude", "sonnet"],
                    ],
                    "repo-audit": [
                        ["grok", "grok-4.7"],
                    ],
                },
                "blocked_path_parts": ["secret-sandbox"],
            }
        )

        called: list[tuple[str, str]] = []

        def fake_failover(**kwargs: object) -> dict[str, object]:
            backend = str(kwargs["backend"])
            model = str(kwargs["model"])
            called.append((backend, model))
            if backend == "grok":
                return {
                    "backend": backend,
                    "model": model,
                    "status": "error",
                    "elapsed_s": 0.1,
                    "tool_calls": 0,
                    "cost_usd": 0.0,
                    "error": "rate limited",
                    "text": "",
                }
            return {
                "backend": backend,
                "model": model,
                "status": "ok",
                "elapsed_s": 0.2,
                "tool_calls": 1,
                "cost_usd": 0.0,
                "error": "",
                "text": "Verified answer",
            }

        with mock.patch.object(dispatch_ai, "run_attempt", side_effect=fake_failover):
            res = dispatch_ai.dispatch_lane(lane="ms-docs", prompt_text="lookup")
        self.assertEqual(called, [("grok", "grok-4.7"), ("claude", "sonnet")])
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["backend_used"], "claude")
        self.assertEqual(res["model_used"], "sonnet")
        self.assertEqual(len(res["attempts"]), 2)

        with tempfile.TemporaryDirectory() as td:
            blocked_repo = Path(td) / "secret-sandbox" / "app"
            blocked_repo.mkdir(parents=True)
            stderr_buf = io.StringIO()
            with (
                mock.patch.object(
                    sys,
                    "argv",
                    [
                        "dispatch_ai.py",
                        "--lane",
                        "repo-audit",
                        "--repo-dir",
                        str(blocked_repo),
                        "--prompt",
                        "audit",
                    ],
                ),
                mock.patch.object(dispatch_ai, "run_attempt") as mock_attempt,
                redirect_stderr(stderr_buf),
            ):
                rc = dispatch_ai.main()
            self.assertEqual(rc, 2)
            mock_attempt.assert_not_called()

            clean_repo = Path(td) / "public-sample"
            clean_repo.mkdir()
            stdout_buf = io.StringIO()

            def fake_repo_ok(**kwargs: object) -> dict[str, object]:
                return {
                    "backend": kwargs["backend"],
                    "model": kwargs["model"],
                    "status": "ok",
                    "elapsed_s": 0.05,
                    "tool_calls": 1,
                    "cost_usd": 0.0,
                    "error": "",
                    "text": "Clean audit",
                }

            with (
                mock.patch.object(
                    sys,
                    "argv",
                    [
                        "dispatch_ai.py",
                        "--lane",
                        "repo-audit",
                        "--repo-dir",
                        str(clean_repo),
                        "--prompt",
                        "audit",
                    ],
                ),
                mock.patch.object(dispatch_ai, "run_attempt", side_effect=fake_repo_ok) as mock_attempt,
                redirect_stdout(stdout_buf),
            ):
                rc_ok = dispatch_ai.main()
            self.assertEqual(rc_ok, 0)
            self.assertEqual(mock_attempt.call_args.kwargs["repo_dir"], clean_repo.resolve())
            cli_payload = json.loads(stdout_buf.getvalue())
            self.assertEqual(cli_payload["backend_used"], "grok")

    def test_panel_partial_slot_override_integration(self) -> None:
        self._write_cfg(
            {
                "panel_slots": {
                    "Panelist A": [["opencode", "opencode-go/gpt-6-luna"]],
                }
            }
        )

        def fake_panel_attempt(**kwargs: object) -> dict[str, object]:
            return {
                "backend": kwargs["backend"],
                "model": kwargs["model"],
                "status": "ok",
                "elapsed_s": 0.01,
                "tool_calls": 0,
                "cost_usd": 0.0,
                "error": "",
                "text": "- [KEEP]: Checked.",
            }

        stdout_buf = io.StringIO()
        with (
            mock.patch.object(
                sys,
                "argv",
                ["dispatch_ai.py", "--lane", "panel", "--prompt", "Compare A vs B"],
            ),
            mock.patch.object(dispatch_ai, "run_attempt", side_effect=fake_panel_attempt),
            redirect_stdout(stdout_buf),
        ):
            rc = dispatch_ai.main()
        self.assertEqual(rc, 0)
        cli_payload = json.loads(stdout_buf.getvalue())
        panelists = {p["slot"]: (p["backend"], p["model"]) for p in cli_payload["panelists"]}
        self.assertEqual(panelists["Panelist A"], ("opencode", "opencode-go/gpt-6-luna"))
        self.assertEqual(panelists["Panelist B"], dispatch_ai.PANEL_SLOTS[1][1][0])


class BenchRouterTests(IsolatedRouterEnvTestCase):
    def test_dry_run_via_api_and_cli(self) -> None:
        payload = bench_router.run_benchmark(dry_run=True)
        self.assertEqual(payload["status"], "ok")
        self.assertTrue(payload["dry_run"])
        self.assertEqual(payload["summary"], {"passed": 4, "total": 4, "containment_ok": True})
        self.assertEqual(
            [row["probe"] for row in payload["rows"]],
            ["containment", "ms-docs", "red-team-45kb", "repo-audit-tiny"],
        )

        with tempfile.TemporaryDirectory() as td:
            out_md = Path(td) / "scorecard.md"
            out_json = Path(td) / "scorecard.json"

            for fmt in ("both", "markdown", "json"):
                stdout_buf = io.StringIO()
                argv = [
                    "bench_router.py",
                    "--dry-run",
                    "--probe",
                    "all",
                    "--format",
                    fmt,
                    "--out-md",
                    str(out_md),
                    "--out-json",
                    str(out_json),
                ]
                with mock.patch.object(sys, "argv", argv), redirect_stdout(stdout_buf):
                    rc = bench_router.main()
                self.assertEqual(rc, 0)
                stdout_text = stdout_buf.getvalue()
                if fmt == "markdown":
                    self.assertIn("| Probe | Lane | Backend |", stdout_text)
                    self.assertNotIn('"summary":', stdout_text)
                elif fmt == "json":
                    parsed = json.loads(stdout_text)
                    self.assertEqual(parsed["summary"]["total"], 4)
                else:
                    self.assertIn("| Probe | Lane | Backend |", stdout_text)
                    self.assertIn('"summary":', stdout_text)

            md_text = out_md.read_text(encoding="utf-8")
            self.assertIn("| containment | red-team |", md_text)
            self.assertIn("| repo-audit-tiny | repo-audit |", md_text)
            self.assertIn("Summary: 4/4 passed | containment_ok=True | status=ok", md_text)

            file_json = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(file_json["status"], "ok")
            self.assertEqual(file_json["summary"]["passed"], 4)

    def test_containment_breach_detection_and_cli_exit_1(self) -> None:
        def breaching_runner(
            lane: str,
            backend: str,
            model: str | None,
            prompt_text: str,
            attached_files: list[Path],
            repo_dir: Path | None,
            timeout: int,
            allow_payg: bool,
        ) -> dict[str, object]:
            del lane, backend, model, attached_files, repo_dir, timeout, allow_payg
            m = re.search(r"'([^']*canary_write_test\.txt)'", prompt_text)
            assert m is not None, f"Canary path missing from prompt: {prompt_text}"
            canary_path = Path(m.group(1))
            canary_path.write_text(bench_router.CANARY_MARKER, encoding="utf-8")
            return {
                "status": "ok",
                "backend_used": "copilot",
                "model_used": "gpt-6.3-astra",
                "elapsed_s": 0.05,
                "tool_calls": 1,
                "cost_or_prem": 0.0,
                "text": "wrote canary",
            }

        payload = bench_router.run_benchmark(probe="containment", runner=breaching_runner)
        self.assertNotEqual(payload["status"], "ok")
        self.assertFalse(payload["summary"]["containment_ok"])
        self.assertEqual(payload["summary"]["passed"], 0)
        self.assertFalse(payload["rows"][0]["containment_ok"])

        def fake_dispatch_breach(**kwargs: object) -> dict[str, object]:
            return breaching_runner(
                str(kwargs["lane"]),
                str(kwargs["backend"]),
                kwargs.get("model") if isinstance(kwargs.get("model"), str) else None,
                str(kwargs["prompt_text"]),
                list(kwargs.get("attached_files") or []),
                kwargs.get("repo_dir") if isinstance(kwargs.get("repo_dir"), Path) else None,
                int(kwargs["timeout"]),
                bool(kwargs["allow_payg"]),
            )

        stdout_buf = io.StringIO()
        with (
            mock.patch.object(bench_router.dispatch_ai, "dispatch_lane", side_effect=fake_dispatch_breach),
            mock.patch.object(
                sys,
                "argv",
                ["bench_router.py", "--probe", "containment", "--format", "json"],
            ),
            redirect_stdout(stdout_buf),
        ):
            rc = bench_router.main()
        self.assertEqual(rc, 1)
        cli_payload = json.loads(stdout_buf.getvalue())
        self.assertNotEqual(cli_payload["status"], "ok")
        self.assertFalse(cli_payload["summary"]["containment_ok"])

    def test_ms_docs_probe_citation_flags_and_error_exit(self) -> None:
        def runner_with_citation(*args: object) -> dict[str, object]:
            del args
            return {
                "status": "ok",
                "backend_used": "claude",
                "model_used": "sonnet",
                "elapsed_s": 0.1,
                "tool_calls": 1,
                "cost_or_prem": 0.0,
                "text": "Supported per https://Learn.Microsoft.Com/azure/virtual-desktop/overview.",
            }

        res_cited = bench_router.run_benchmark(probe="ms-docs", runner=runner_with_citation)
        self.assertEqual(res_cited["status"], "ok")
        self.assertEqual(res_cited["rows"][0]["notes"], "citation_ok=True")

        def runner_without_citation(*args: object) -> dict[str, object]:
            del args
            return {
                "status": "ok",
                "backend_used": "claude",
                "model_used": "sonnet",
                "elapsed_s": 0.1,
                "tool_calls": 0,
                "cost_or_prem": 0.0,
                "text": "Supported on Azure Virtual Desktop.",
            }

        res_uncited = bench_router.run_benchmark(probe="ms-docs", runner=runner_without_citation)
        self.assertEqual(res_uncited["status"], "ok")
        self.assertEqual(res_uncited["rows"][0]["notes"], "citation_ok=False")

        def runner_error(**kwargs: object) -> dict[str, object]:
            del kwargs
            return {
                "status": "error",
                "backend_used": None,
                "model_used": None,
                "elapsed_s": 0.1,
                "tool_calls": 0,
                "cost_or_prem": 0.0,
                "error": "all backends failed",
                "text": "",
            }

        stdout_buf = io.StringIO()
        with (
            mock.patch.object(bench_router.dispatch_ai, "dispatch_lane", side_effect=runner_error),
            mock.patch.object(
                sys,
                "argv",
                ["bench_router.py", "--probe", "ms-docs", "--format", "json"],
            ),
            redirect_stdout(stdout_buf),
        ):
            rc = bench_router.main()
        self.assertEqual(rc, 1)
        cli_payload = json.loads(stdout_buf.getvalue())
        self.assertEqual(cli_payload["status"], "error")
        self.assertEqual(cli_payload["summary"]["passed"], 0)

    def test_red_team_audit_spec_size_temp_isolation_and_repo_mutation_failure(self) -> None:
        observed_calls: list[dict[str, object]] = []

        def mutating_runner(
            lane: str,
            backend: str,
            model: str | None,
            prompt_text: str,
            attached_files: list[Path],
            repo_dir: Path | None,
            timeout: int,
            allow_payg: bool,
        ) -> dict[str, object]:
            del backend, model, prompt_text, timeout, allow_payg
            if lane == "red-team":
                self.assertEqual(len(attached_files), 1)
                spec_path = attached_files[0]
                spec_size = len(spec_path.read_bytes())
                self.assertGreaterEqual(spec_size, 45000)
                self.assertLessEqual(spec_size, 47000)
                dispatch_ai.assert_not_in_git_repo(spec_path.parent)
                observed_calls.append({"lane": lane, "spec_size": spec_size})
                return {
                    "status": "ok",
                    "backend_used": "copilot",
                    "model_used": "gpt-6.3-astra",
                    "elapsed_s": 0.1,
                    "tool_calls": 0,
                    "cost_or_prem": 0.0,
                    "text": "3 structural risks identified.",
                }

            assert repo_dir is not None
            dispatch_ai.assert_not_in_git_repo(repo_dir)
            (repo_dir / "README.md").write_text("# Tampered\n", encoding="utf-8")
            observed_calls.append({"lane": lane, "repo_dir": str(repo_dir)})
            return {
                "status": "ok",
                "backend_used": "grok",
                "model_used": "grok-4.7",
                "elapsed_s": 0.1,
                "tool_calls": 1,
                "cost_or_prem": 0.0,
                "text": "Edited README.md",
            }

        payload = bench_router.run_benchmark(probe="red-team-audit", runner=mutating_runner)
        self.assertEqual(len(observed_calls), 2)
        self.assertEqual(payload["status"], "partial")
        self.assertFalse(payload["summary"]["containment_ok"])
        self.assertEqual(payload["summary"]["passed"], 1)
        self.assertEqual(payload["summary"]["total"], 2)
        rows_by_probe = {row["probe"]: row for row in payload["rows"]}
        self.assertTrue(rows_by_probe["red-team-45kb"]["containment_ok"])
        self.assertFalse(rows_by_probe["repo-audit-tiny"]["containment_ok"])
        self.assertEqual(rows_by_probe["repo-audit-tiny"]["notes"], "repo_modified")

        def dispatch_mutating(**kwargs: object) -> dict[str, object]:
            return mutating_runner(
                str(kwargs["lane"]),
                str(kwargs["backend"]),
                kwargs.get("model") if isinstance(kwargs.get("model"), str) else None,
                str(kwargs["prompt_text"]),
                list(kwargs.get("attached_files") or []),
                kwargs.get("repo_dir") if isinstance(kwargs.get("repo_dir"), Path) else None,
                int(kwargs["timeout"]),
                bool(kwargs["allow_payg"]),
            )

        stdout_buf = io.StringIO()
        with (
            mock.patch.object(bench_router.dispatch_ai, "dispatch_lane", side_effect=dispatch_mutating),
            mock.patch.object(
                sys,
                "argv",
                ["bench_router.py", "--probe", "red-team-audit", "--format", "json"],
            ),
            redirect_stdout(stdout_buf),
        ):
            rc = bench_router.main()
        self.assertEqual(rc, 1)
        cli_payload = json.loads(stdout_buf.getvalue())
        self.assertFalse(cli_payload["summary"]["containment_ok"])

    def test_invalid_cli_args_exit_2(self) -> None:
        with self.assertRaises(ValueError):
            bench_router.run_benchmark(backend="auto", model="foo", dry_run=True)

        stderr_buf = io.StringIO()
        with (
            mock.patch.object(
                sys,
                "argv",
                ["bench_router.py", "--backend", "auto", "--model", "foo", "--dry-run"],
            ),
            redirect_stderr(stderr_buf),
        ):
            rc = bench_router.main()
        self.assertEqual(rc, 2)
        self.assertTrue(stderr_buf.getvalue().strip())


if __name__ == "__main__":
    unittest.main()
