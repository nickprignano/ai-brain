"""Offline unit tests for skills/external-ai-router/scripts/dispatch_ai.py."""

from __future__ import annotations

import importlib.util
import io
import json
import os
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


if __name__ == "__main__":
    unittest.main()
