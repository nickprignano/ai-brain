"""Offline unit tests for skills/external-ai-router/scripts/review_pr.py."""

from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

REVIEW_PR_PATH = (
    Path(__file__).resolve().parents[1]
    / "skills"
    / "external-ai-router"
    / "scripts"
    / "review_pr.py"
)
REVIEW_SPEC = importlib.util.spec_from_file_location("review_pr", REVIEW_PR_PATH)
assert REVIEW_SPEC is not None and REVIEW_SPEC.loader is not None
review_pr = importlib.util.module_from_spec(REVIEW_SPEC)
sys.modules["review_pr"] = review_pr
REVIEW_SPEC.loader.exec_module(review_pr)

DISPATCH_PATH = REVIEW_PR_PATH.parent / "dispatch_ai.py"
DISPATCH_SPEC = importlib.util.spec_from_file_location("dispatch_ai", DISPATCH_PATH)
assert DISPATCH_SPEC is not None and DISPATCH_SPEC.loader is not None
dispatch_ai = importlib.util.module_from_spec(DISPATCH_SPEC)
DISPATCH_SPEC.loader.exec_module(dispatch_ai)


def _sample_diff() -> str:
    return (
        "diff --git a/src/app.py b/src/app.py\n"
        "--- a/src/app.py\n"
        "+++ b/src/app.py\n"
        "@@ -1,3 +1,4 @@\n"
        " def hello():\n"
        "-    return 'old'\n"
        "+    return 'new'\n"
        "+    # done\n"
        " # end\n"
    )


def _sample_metadata(
    *,
    state: str = "OPEN",
    locked: bool = False,
    head_sha: str = "abc123def456",
    is_fork: bool = False,
) -> dict[str, object]:
    return {
        "number": 42,
        "title": "Sample PR title",
        "body": "Sample PR body.",
        "headRefOid": head_sha,
        "baseRefName": "main",
        "headRefName": "feature/sample",
        "isCrossRepository": is_fork,
        "url": "https://github.com/example-org/example-repo/pull/42",
        "state": state,
        "locked": locked,
        "commits": [{"messageHeadline": "feat: update app"}],
    }


def _synth_gh_token(tag: str = "a1B2c3D4e5F6") -> str:
    return "gh" + "p_" + (tag * 3)


def _synth_jwt() -> str:
    return ".".join(("ey" + "J" + "a1b2c3d4e5f6", "ey" + "J" + "g7h8i9j0k1l2", "m3n4o5p6q7r8s9"))


class IsolatedReviewTestCase(unittest.TestCase):
    """Isolate home/state dirs and override config so tests never touch real local state."""

    def setUp(self) -> None:
        super().setUp()
        self._fake_home_td = tempfile.TemporaryDirectory()
        self.addCleanup(self._fake_home_td.cleanup)
        self.fake_home = Path(self._fake_home_td.name)

        env_patch = mock.patch.dict(
            os.environ,
            {
                "HOME": str(self.fake_home),
                "USERPROFILE": str(self.fake_home),
                "LOCALAPPDATA": str(self.fake_home / "localappdata"),
                "XDG_STATE_HOME": str(self.fake_home / "state"),
            },
            clear=False,
        )
        env_patch.start()
        self.addCleanup(env_patch.stop)
        os.environ.pop(dispatch_ai.CONFIG_ENV, None)
        os.environ.pop(dispatch_ai.GEMINI_HOME_ENV, None)

        home_patch = mock.patch.object(Path, "home", return_value=self.fake_home)
        home_patch.start()
        self.addCleanup(home_patch.stop)


class InputValidationTests(IsolatedReviewTestCase):
    def test_pr_reference_and_slug_validation(self) -> None:
        self.assertEqual(
            review_pr.parse_pr_reference("https://github.com/example-org/example-repo/pull/7", None),
            ("example-org", "example-repo", 7),
        )
        self.assertEqual(
            review_pr.parse_pr_reference(
                "https://github.com/example-org/example-repo/pull/7",
                "example-org/example-repo",
            ),
            ("example-org", "example-repo", 7),
        )
        with self.assertRaises(review_pr.ReviewError):
            review_pr.parse_pr_reference(
                "https://github.com/example-org/example-repo/pull/7",
                "other-org/example-repo",
            )
        for bad_url in (
            "https://evil.example.com/example-org/example-repo/pull/7",
            "https://github.com/example-org/example-repo/pull/7?x=1",
            "https://github.com/example-org/../pull/7",
            "https://github.com/example-org/example-repo/pull/0",
        ):
            with self.assertRaises(review_pr.ReviewError, msg=bad_url):
                review_pr.parse_pr_reference(bad_url, None)

    def test_model_path_and_cli_bounds(self) -> None:
        self.assertEqual(review_pr.validate_model("gpt-6.3-astra"), "gpt-6.3-astra")
        self.assertEqual(
            review_pr.validate_model("github-copilot/claude-sonnet-5.5"),
            "github-copilot/claude-sonnet-5.5",
        )
        for bad_model in ("-x", "--flag", "foo bar", "a;b"):
            with self.assertRaises(review_pr.ReviewError, msg=bad_model):
                review_pr.validate_model(bad_model)
        with self.assertRaises(review_pr.ReviewError):
            review_pr.validate_path_globs(["--bad"])
        with self.assertRaises(review_pr.ReviewError):
            review_pr.validate_path_globs(["a\x00b"])

        # --post comment in non-TTY without --post-from/--yes fails closed with exit 2.
        err = io.StringIO()
        with mock.patch.object(sys.stdin, "isatty", return_value=False), redirect_stderr(err):
            rc = review_pr.main(
                ["https://github.com/example-org/example-repo/pull/1", "--post", "comment", "--no-denywords"]
            )
        self.assertEqual(rc, review_pr.EXIT_CONFIG)

        # --post-from without --post comment|review fails with exit 2.
        err = io.StringIO()
        with redirect_stderr(err):
            rc = review_pr.main(
                ["https://github.com/example-org/example-repo/pull/1", "--post-from", "x.json", "--no-denywords"]
            )
        self.assertEqual(rc, review_pr.EXIT_CONFIG)

        # --yes without --post-from fails with exit 2.
        err = io.StringIO()
        with redirect_stderr(err):
            rc = review_pr.main(
                ["https://github.com/example-org/example-repo/pull/1", "--post", "comment", "--yes", "--no-denywords"]
            )
        self.assertEqual(rc, review_pr.EXIT_CONFIG)

        # --max-bundle-bytes smaller than fixed caps fails with exit 2.
        err = io.StringIO()
        with redirect_stderr(err):
            rc = review_pr.main(
                ["https://github.com/example-org/example-repo/pull/1", "--max-bundle-bytes", "1000", "--no-denywords"]
            )
        self.assertEqual(rc, review_pr.EXIT_CONFIG)

        # --model without explicit --backend fails with exit 2.
        err = io.StringIO()
        with redirect_stderr(err):
            rc = review_pr.main(
                ["https://github.com/example-org/example-repo/pull/1", "--model", "sonnet", "--no-denywords"]
            )
        self.assertEqual(rc, review_pr.EXIT_CONFIG)


class SecretAndUnicodeScannerTests(IsolatedReviewTestCase):
    def test_unicode_invisible_and_tags_stripped_before_scan(self) -> None:
        raw = "hello\u200bworld\U000e0041\U000e0042\u202e!\u00ad\ufeff"
        cleaned = review_pr.strip_invisible_unicode(raw, single_line=True)
        self.assertEqual(cleaned, "helloworld!")

        # Zero-width char inserted inside a GitHub token must be stripped so scanner catches it.
        split_tok = "gh" + "p_" + ("A" * 18) + "\u200b" + ("B" * 18)
        post_strip = review_pr.strip_invisible_unicode(split_tok, single_line=False)
        hits, redacted = review_pr.scan_and_redact_text(post_strip, "bundle", [], set())
        self.assertTrue(any(h.rule == "github_token" for h in hits))
        self.assertIn("[REDACTED:github_token]", redacted)
        self.assertNotIn("A" * 18, redacted)

    def test_benign_corpus_zero_false_positives(self) -> None:
        benign = "\n".join(
            [
                "service: task-management-system-config",
                "monitor: disk-usage-monitoring-service",
                'python_version = "' + "3.11" + ".4.2" + '"',
                "remote: " + "git" + "@" + "github.com:example-org/example-repo.git",
                'api_key = "<api-key>"',
                'password = "changeme"',
                'secret = "aaaaaaaaaaaaaaaaaaaa"',
                "doc_ip = 192.0.2.10",
                "home = /home/user/project",
                "email = dev@example.com",
            ]
        )
        hits, _ = review_pr.scan_and_redact_text(benign, "benign", [], set())
        self.assertEqual(hits, [])

    def test_high_confidence_secrets_and_inline_credentials(self) -> None:
        samples = [
            ("github_token", _synth_gh_token()),
            ("provider_token", "sk" + "-" + "liveSyntheticToken1234567890"),
            ("provider_token", "sk" + "_live_" + ("9AbCdEfGhIjK" * 2)),
            ("provider_token", "xox" + "b-" + "1234567890-abcdef"),
            ("provider_token", "npm" + "_" + ("z9Y8x7W6v5U4" * 3)),
            ("provider_token", "hf" + "_" + "Q1w2E3r4T5y6U7i8O9p0"),
            ("provider_token", "pypi" + "-" + "A1b2C3d4E5f6G7h8I9j0"),
            ("bearer_token", "Authorization: " + "Bearer " + "SyntheticBearerTokenVal12345"),
            ("jwt", _synth_jwt()),
            ("url_userinfo", "https://alice:" + "SynthPass123" + "@service.example.com/api"),
            ("inline_credential", '"client_secret": "' + 'X9!kL2@pQ7#mR4$tV8"'),
            ("inline_credential", "api-key: '" + "P3r$9kL2!vW6@zQ1#nB'"),
        ]
        for expected_rule, line in samples:
            hits, redacted = review_pr.scan_and_redact_text(line, "test", [], set())
            self.assertTrue(
                any(h.rule == expected_rule for h in hits),
                f"Expected {expected_rule} for sample line, got {hits}",
            )
            self.assertIn(f"[REDACTED:{expected_rule}]", redacted)

    def test_denywords_fail_closed_and_substr_parity(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            empty_dir = Path(td)
            with self.assertRaises(review_pr.ReviewError) as ctx:
                review_pr.load_denywords(None, no_denywords=False, cwd=empty_dir)
            self.assertEqual(ctx.exception.exit_code, review_pr.EXIT_CONFIG)

            words, files = review_pr.load_denywords(None, no_denywords=True, cwd=empty_dir)
            self.assertEqual(words, [])
            self.assertEqual(files, [])

            wf = empty_dir / "leak_words.txt"
            wf.write_text("# comment\n<placeholder>\nExactWord\nsubstr:InternalCodename\n", encoding="utf-8")
            compiled, found = review_pr.load_denywords(None, no_denywords=False, cwd=empty_dir)
            self.assertEqual(found, [wf.resolve()])
            self.assertEqual(len(compiled), 2)

            hits, redacted = review_pr.scan_and_redact_text("prefixInternalCodenameSuffix", "t", compiled, set())
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0].rule, "denyword")
            self.assertNotIn("InternalCodename", redacted)

            hits_miss, _ = review_pr.scan_and_redact_text("notExactWordHere", "t", compiled, set())
            self.assertEqual(hits_miss, [])

    def test_scoped_heuristic_rules(self) -> None:
        sample_ip = "8.8" + ".8.8"
        text = f"ip={sample_ip} uuid=550e8400-e29b-41d4-a716-446655440000"
        hits_all, _ = review_pr.scan_and_redact_text(text, "t", [], set())
        self.assertEqual({h.rule for h in hits_all}, {"ipv4", "uuid"})
        hits_partial, _ = review_pr.scan_and_redact_text(text, "t", [], {"ipv4"})
        self.assertEqual({h.rule for h in hits_partial}, {"uuid"})


class DiffAndSanitizerTests(IsolatedReviewTestCase):
    def test_stateful_diff_splitter_resists_hunk_spoofing(self) -> None:
        diff = (
            "diff --git a/config.yaml b/config.yaml\n"
            "--- a/config.yaml\n"
            "+++ b/config.yaml\n"
            "@@ -1,4 +1,5 @@\n"
            " key: val\n"
            "---\n"
            "+diff --git a/fake.py b/fake.py\n"
            "+@@ -1,1 +1,1 @@\n"
            " ++i\n"
            " end\n"
            "diff --git a/src/real.py b/src/real.py\n"
            "--- a/src/real.py\n"
            "+++ b/src/real.py\n"
            "@@ -1,1 +1,1 @@\n"
            "-x = 1\n"
            "+x = 2\n"
        )
        parsed = review_pr.split_unified_diff(diff)
        self.assertEqual([f.display_path for f in parsed], ["config.yaml", "src/real.py"])

    def test_bundle_budget_truncate_and_empty_diff(self) -> None:
        big_diff = _sample_diff() + (
            "diff --git a/package-lock.json b/package-lock.json\n"
            "--- a/package-lock.json\n"
            "+++ b/package-lock.json\n"
            "@@ -1,1 +1,1 @@\n"
            "-{}\n"
            '+{"a": 1}\n'
            "diff --git a/big.txt b/big.txt\n"
            "--- a/big.txt\n"
            "+++ b/big.txt\n"
            "@@ -1,1 +1,1 @@\n"
            "-old\n"
            f"+{'z' * 40000}\n"
        )
        with self.assertRaises(review_pr.ReviewError) as ctx:
            review_pr.build_bundle(_sample_metadata(), big_diff, 48000, False, [], allow_truncate=False)
        self.assertEqual(ctx.exception.exit_code, review_pr.EXIT_BUDGET)

        bundle, manifest, nonce = review_pr.build_bundle(
            _sample_metadata(), big_diff, 48000, False, [], allow_truncate=True
        )
        self.assertIn(f"<<<UNTRUSTED_PR_DATA_{nonce}>>>", bundle)
        self.assertIn(f"<<</UNTRUSTED_PR_DATA_{nonce}>>>", bundle)
        self.assertIn("package-lock.json", manifest.excluded_by_filter)
        self.assertIn("big.txt", manifest.truncated_for_budget)
        self.assertTrue(manifest.partial_coverage)
        self.assertEqual([p for p, _ in manifest.included_files], ["src/app.py"])

        # Filtering everything out exits 4.
        with self.assertRaises(review_pr.ReviewError) as ctx2:
            review_pr.build_bundle(_sample_metadata(), _sample_diff(), 48000, False, ["docs/*"], allow_truncate=False)
        self.assertEqual(ctx2.exception.exit_code, review_pr.EXIT_BUDGET)

    def test_commonmark_sanitizer_and_force_close_fence(self) -> None:
        raw = (
            "<!---->/merge\n"
            "  > /approve\n"
            "Ping @alice and @org/security but keep `@bob`.\n"
            "<script>alert(1)</script><img src=x onerror=alert(1)>\n"
            "[click](java&#x09;script:alert(1)) and [ok](https://example.com)\n"
            "[badref]: data:text/html,<script>alert(1)</script>\n"
            "![a](https://evil.example/t.png) ![b][ref] ![c][] ![d]\n"
            "```python\n"
            "x = '@inside_fence'\n"
            "/merge\n"
        )
        out = review_pr.sanitize_markdown(raw)
        self.assertIn("`/merge`", out)
        self.assertIn("`/approve`", out)
        self.assertIn("`@alice`", out)
        self.assertIn("`@org/security`", out)
        self.assertIn("`@bob`", out)
        self.assertNotIn("<script", out)
        self.assertNotIn("<img", out)
        self.assertNotIn("javascript:", out.lower())
        self.assertNotIn("data:text/html", out.lower())
        self.assertIn("https://example.com", out)
        self.assertEqual(out.count("[image omitted:"), 4)
        # Unclosed code fence must be force-closed at the end.
        self.assertTrue(out.rstrip().endswith("```"))
        # Code fence internals preserved untouched.
        self.assertIn("x = '@inside_fence'", out)

        # Unclosed HTML comment strips to EOF.
        self.assertEqual(review_pr.sanitize_markdown("before <!-- secret\nmore"), "before ")


class SubprocessAndEndToEndTests(IsolatedReviewTestCase):
    def test_allowlisted_env_drops_proxies_cloud_and_gh(self) -> None:
        fake_gh = "synth_" + "not_a_token"
        with (
            mock.patch.dict(
                os.environ,
                {
                    "HTTPS_PROXY": "http://proxy.example.com:8080",
                    "HTTP_PROXY": "http://proxy.example.com:8080",
                    "ALL_PROXY": "socks5://proxy.example.com:1080",
                    "NODE_OPTIONS": "--inspect",
                    "CLAUDE_CODE_USE_FOUNDRY": "1",
                    "ANTHROPIC_CUSTOM_HEADERS": "X-Test: 1",
                    "GH_TOKEN": fake_gh,
                    "GITHUB_TOKEN": fake_gh,
                    "GH_CONFIG_DIR": "/tmp/gh",
                    "AWS_ACCESS_KEY_ID": "FAKEKEY",
                },
                clear=False,
            ),
            tempfile.TemporaryDirectory() as td,
        ):
            env = review_pr.build_allowlisted_dispatch_env(Path(td))
            for blocked in (
                "HTTPS_PROXY",
                "HTTP_PROXY",
                "ALL_PROXY",
                "NODE_OPTIONS",
                "CLAUDE_CODE_USE_FOUNDRY",
                "ANTHROPIC_CUSTOM_HEADERS",
                "GH_TOKEN",
                "GITHUB_TOKEN",
                "GH_CONFIG_DIR",
                "AWS_ACCESS_KEY_ID",
            ):
                self.assertNotIn(blocked, env)
            self.assertEqual(env["TMPDIR"], td)
            self.assertEqual(env["TMP"], td)
            self.assertEqual(env["TEMP"], td)
            self.assertEqual(env["AWS_EC2_METADATA_DISABLED"], "true")

    def test_outer_timeout_formula_and_meters(self) -> None:
        self.assertEqual(review_pr.compute_outer_timeout(4, 180), 4 * 180 + max(60, int(0.25 * 4 * 180)))
        self.assertEqual(review_pr.compute_outer_timeout(1, 60), 60 + 60)

        env = {
            "attempts": [
                {"backend": "copilot", "model": "gpt-6.3-astra", "status": "error", "cost_usd": 0.0},
                {"backend": "opencode", "model": "github-copilot/gpt-6.3-astra", "status": "ok", "cost_usd": 0.0},
                {"backend": "opencode", "model": "opencode-go/gpt-6-luna", "status": "ok", "cost_usd": 0.012},
                {"backend": "claude", "model": "sonnet", "status": "ok", "cost_usd": 0.0},
            ]
        }
        m = review_pr.aggregate_meters(env)
        self.assertEqual(m["copilot_requests"], 2)
        self.assertAlmostEqual(m["opencode_go_usage"], 0.012, places=6)
        self.assertAlmostEqual(m["subscription_list_usd"], 0.0, places=6)
        # Only the errored attempt counts as unmetered, not healthy subscription cost_usd=0.0.
        self.assertEqual(m["unmetered_attempts"], 1)

    def test_invoke_dispatch_timeout_kills_group_and_second_communicate(self) -> None:
        fake_proc = mock.MagicMock()
        fake_proc.pid = 99999
        fake_proc.poll.return_value = None
        fake_proc.communicate.side_effect = [
            subprocess.TimeoutExpired(cmd=["python"], timeout=1),
            ("", ""),
        ]
        with tempfile.TemporaryDirectory() as td:
            bundle = Path(td) / "bundle.md"
            bundle.write_text("hi", encoding="utf-8")
            with (
                mock.patch.object(review_pr.subprocess, "Popen", return_value=fake_proc) as popen_mock,
                mock.patch.object(review_pr, "_terminate_process_group") as kill_mock,
            ):
                with self.assertRaises(review_pr.ReviewError) as ctx:
                    review_pr.invoke_dispatch(bundle, Path(td), "auto", None, 10, 70)
                self.assertEqual(ctx.exception.exit_code, review_pr.EXIT_RUNTIME)
                self.assertEqual(popen_mock.call_args.kwargs["cwd"], td)
                kill_mock.assert_called_once_with(fake_proc)
                self.assertEqual(fake_proc.communicate.call_count, 2)
                self.assertEqual(fake_proc.communicate.call_args_list[1].kwargs["timeout"], 5)

    def _run_main_mocked(
        self,
        *,
        repo_view_responses: list[dict[str, object]],
        pr_meta: dict[str, object],
        pr_diff: str,
        head_sha_after_diff: str,
        dispatch_envelope: dict[str, object],
        dispatch_rc: int = 0,
        extra_args: list[str] | None = None,
    ) -> tuple[int, str, str, list[list[str]], dict[str, object]]:
        repo_iter = iter(repo_view_responses)
        recorded_dispatch: dict[str, object] = {}
        gh_calls: list[list[str]] = []

        def fake_gh(args: list[str], timeout: int = 60) -> str:
            gh_calls.append(args)
            if args[:2] == ["repo", "view"]:
                return json.dumps(next(repo_iter))
            if args[:2] == ["pr", "view"] and "headRefOid" in args[-1] and len(args[-1].split(",")) == 1:
                return json.dumps({"headRefOid": head_sha_after_diff})
            if args[:2] == ["pr", "view"]:
                self.assertNotIn("locked", args[-1].split(","))
                return json.dumps(pr_meta)
            if args[:1] == ["api"]:
                return json.dumps({"locked": bool(pr_meta.get("locked", False))})
            if args[:2] == ["pr", "diff"]:
                return pr_diff
            raise AssertionError(f"Unexpected gh call: {args}")

        fake_proc = mock.MagicMock()
        fake_proc.returncode = dispatch_rc
        fake_proc.communicate.return_value = (json.dumps(dispatch_envelope), "")

        def fake_popen(cmd: list[str], **kwargs: object) -> mock.MagicMock:
            recorded_dispatch["cmd"] = cmd
            recorded_dispatch["cwd"] = kwargs["cwd"]
            recorded_dispatch["env"] = kwargs["env"]
            return fake_proc

        out = io.StringIO()
        err = io.StringIO()
        argv = [
            "https://github.com/example-org/example-repo/pull/42",
            "--no-denywords",
            *(extra_args or []),
        ]
        with (
            mock.patch.object(review_pr, "run_gh_command", side_effect=fake_gh),
            mock.patch.object(review_pr.subprocess, "Popen", side_effect=fake_popen),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            rc = review_pr.main(argv)
        return rc, out.getvalue(), err.getvalue(), gh_calls, recorded_dispatch

    def test_end_to_end_happy_path_tool_less_and_no_out_md_forwarded(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out_md = Path(td) / "out.md"
            out_json = Path(td) / "out.json"
            pub = {"isPrivate": False, "visibility": "PUBLIC", "nameWithOwner": "example-org/example-repo"}
            env = {
                "status": "ok",
                "backend_used": "copilot",
                "model_used": "gpt-6.3-astra",
                "tool_calls": 0,
                "attempts": [
                    {
                        "backend": "copilot",
                        "model": "gpt-6.3-astra",
                        "status": "ok",
                        "elapsed_s": 1.2,
                        "tool_calls": 0,
                        "cost_usd": 0.0,
                        "error": "",
                    }
                ],
                "text": "Looks good overall. Check @reviewer.",
            }
            rc, _out, err, _gh, rec = self._run_main_mocked(
                repo_view_responses=[pub, pub],
                pr_meta=_sample_metadata(),
                pr_diff=_sample_diff(),
                head_sha_after_diff="abc123def456",
                dispatch_envelope=env,
                extra_args=["--out-md", str(out_md), "--out-json", str(out_json)],
            )
            self.assertEqual(rc, review_pr.EXIT_OK, err)
            cmd = rec["cmd"]
            assert isinstance(cmd, list)
            self.assertIn("--prompt-file", cmd)
            self.assertNotIn("--file", cmd)
            self.assertNotIn("--repo-dir", cmd)
            self.assertNotIn("--allow-payg", cmd)
            self.assertNotIn("--out-md", cmd)
            md_text = out_md.read_text(encoding="utf-8")
            self.assertIn("`@reviewer`", md_text)
            self.assertIn("Advisory AI review via `external-ai-router`", md_text)
            data = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(data["status"], "ok")
            self.assertEqual(data["meters"]["copilot_requests"], 1)

    def test_visibility_closed_toctou_and_tool_calls_breach(self) -> None:
        priv = {"isPrivate": True, "visibility": "PRIVATE", "nameWithOwner": "example-org/example-repo"}
        rc, _, _, _, rec = self._run_main_mocked(
            repo_view_responses=[priv],
            pr_meta=_sample_metadata(),
            pr_diff=_sample_diff(),
            head_sha_after_diff="abc123def456",
            dispatch_envelope={"status": "ok"},
        )
        self.assertEqual(rc, review_pr.EXIT_SECURITY)
        self.assertEqual(rec, {})

        pub = {"isPrivate": False, "visibility": "PUBLIC", "nameWithOwner": "example-org/example-repo"}
        rc, _, _, _, rec = self._run_main_mocked(
            repo_view_responses=[pub],
            pr_meta=_sample_metadata(locked=True),
            pr_diff=_sample_diff(),
            head_sha_after_diff="abc123def456",
            dispatch_envelope={"status": "ok"},
        )
        self.assertEqual(rc, review_pr.EXIT_SECURITY)
        self.assertEqual(rec, {})

        rc, _, _, _, rec = self._run_main_mocked(
            repo_view_responses=[pub],
            pr_meta=_sample_metadata(state="CLOSED"),
            pr_diff=_sample_diff(),
            head_sha_after_diff="abc123def456",
            dispatch_envelope={"status": "ok"},
        )
        self.assertEqual(rc, review_pr.EXIT_SECURITY)
        self.assertEqual(rec, {})

        # Head SHA advanced during diff fetch -> exit 3 before dispatch.
        rc, _, _, _, rec = self._run_main_mocked(
            repo_view_responses=[pub],
            pr_meta=_sample_metadata(head_sha="sha1"),
            pr_diff=_sample_diff(),
            head_sha_after_diff="sha2",
            dispatch_envelope={"status": "ok"},
        )
        self.assertEqual(rc, review_pr.EXIT_SECURITY)
        self.assertEqual(rec, {})

        # Runtime tool_calls != 0 -> exit 3 even when dispatch status is error.
        rc, _, _, _, _ = self._run_main_mocked(
            repo_view_responses=[pub, pub],
            pr_meta=_sample_metadata(),
            pr_diff=_sample_diff(),
            head_sha_after_diff="abc123def456",
            dispatch_envelope={
                "status": "error",
                "tool_calls": 0,
                "attempts": [
                    {
                        "backend": "claude",
                        "model": "sonnet",
                        "status": "error",
                        "tool_calls": 1,
                        "cost_usd": 0.0,
                        "error": "",
                    }
                ],
            },
            dispatch_rc=1,
        )
        self.assertEqual(rc, review_pr.EXIT_SECURITY)

    def test_output_scan_writes_redacted_quarantine_and_exit_3_precedence(self) -> None:
        pub = {"isPrivate": False, "visibility": "PUBLIC", "nameWithOwner": "example-org/example-repo"}
        secret = _synth_gh_token("Z1y2X3w4V5u6")
        with tempfile.TemporaryDirectory() as td:
            out_json = Path(td) / "out.json"
            rc, _, err, _, _ = self._run_main_mocked(
                repo_view_responses=[pub, pub],
                pr_meta=_sample_metadata(),
                pr_diff=_sample_diff(),
                head_sha_after_diff="abc123def456",
                dispatch_envelope={
                    "status": "ok",
                    "backend_used": "claude",
                    "model_used": "sonnet",
                    "tool_calls": 0,
                    "attempts": [
                        {
                            "backend": "claude",
                            "model": "sonnet",
                            "status": "ok",
                            "tool_calls": 0,
                            "cost_usd": 0.05,
                            "error": "",
                        }
                    ],
                    "text": f"Echoed token: {secret}",
                },
                extra_args=["--out-json", str(out_json)],
            )
            self.assertEqual(rc, review_pr.EXIT_SECURITY)
            self.assertNotIn(secret, err)
            report = json.loads(out_json.read_text(encoding="utf-8"))
            qpath = Path(report["quarantine_path"])
            self.assertTrue(qpath.is_file())
            qtext = qpath.read_text(encoding="utf-8")
            self.assertIn("[REDACTED:github_token]", qtext)
            self.assertNotIn(secret, qtext)

            # Error envelope containing secret exits 3 (precedence over exit 1) and redacts --out-json.
            out_err_json = Path(td) / "err.json"
            rc2, _, err2, _, _ = self._run_main_mocked(
                repo_view_responses=[pub, pub],
                pr_meta=_sample_metadata(),
                pr_diff=_sample_diff(),
                head_sha_after_diff="abc123def456",
                dispatch_envelope={
                    "status": "error",
                    "tool_calls": 0,
                    "attempts": [
                        {
                            "backend": "copilot",
                            "model": "gpt-6.3-astra",
                            "status": "error",
                            "tool_calls": 0,
                            "cost_usd": 0.0,
                            "error": f"bad {secret}",
                        }
                    ],
                    "error": f"failed {secret}",
                },
                dispatch_rc=1,
                extra_args=["--out-json", str(out_err_json)],
            )
            self.assertEqual(rc2, review_pr.EXIT_SECURITY)
            self.assertNotIn(secret, err2)
            err_report = json.loads(out_err_json.read_text(encoding="utf-8"))
            self.assertNotIn(secret, json.dumps(err_report))
            self.assertIn("[REDACTED:github_token]", err_report["error"])

    def test_dispatch_ai_contract(self) -> None:
        parser = dispatch_ai.build_parser()
        args = parser.parse_args(
            ["--lane", "red-team", "--prompt-file", "bundle.md", "--backend", "auto", "--timeout", "180"]
        )
        self.assertEqual(args.lane, "red-team")
        self.assertEqual(args.prompt_file, "bundle.md")
        self.assertIn("red-team", dispatch_ai.LANE_CHAINS)
        overrides = dispatch_ai.load_router_overrides()
        self.assertIn("lane_chains", overrides)
        self.assertTrue(len(overrides["lane_chains"]["red-team"]) >= 1)


class Phase2Tests(IsolatedReviewTestCase):
    def _make_phase2_report(
        self,
        td: Path,
        *,
        repo: str = "example-org/example-repo",
        pr_num: int = 42,
        head_sha: str = "abc123def456",
        rendered_body: str = "Summary line.\n\n---\n*Advisory AI review*",
        comment_body: str = "Summary line.\n\n## Findings\n\n**[HIGH] Bug** (`src/app.py:RIGHT:2`)\n\nDetails.\n\n---\n*Advisory AI review*",
        inline_comments: list[dict[str, object]] | None = None,
    ) -> Path:
        inlines = (
            inline_comments
            if inline_comments is not None
            else [
                {
                    "path": "src/app.py",
                    "side": "RIGHT",
                    "line": 2,
                    "body": "**[HIGH] Bug**\n\nDetails.",
                }
            ]
        )
        digest = review_pr.compute_content_sha256(
            repo=repo,
            pr_num=pr_num,
            head_sha=head_sha,
            rendered_body=rendered_body,
            comment_body=comment_body,
            inline_comments=inlines,
        )
        report = {
            "schema_version": review_pr.SCHEMA_VERSION,
            "status": "ok",
            "repo": repo,
            "pr": pr_num,
            "head_sha": head_sha,
            "content_sha256": digest,
            "rendered_body": rendered_body,
            "comment_body": comment_body,
            "inline_comments": inlines,
        }
        path = td / "preview.json"
        path.write_text(json.dumps(report), encoding="utf-8")
        return path

    def test_annotated_diff_and_renamed_left_downgrade(self) -> None:
        diff = (
            "diff --git a/old_name.py b/new_name.py\n"
            "similarity index 80%\n"
            "rename from old_name.py\n"
            "rename to new_name.py\n"
            "--- a/old_name.py\n"
            "+++ b/new_name.py\n"
            "@@ -10,3 +20,3 @@\n"
            " keep\n"
            "-removed\n"
            "+added\n"
            "\\ No newline at end of file\n"
            " end\n"
            "diff --git a/src/app.py b/src/app.py\n"
            "--- a/src/app.py\n"
            "+++ b/src/app.py\n"
            "@@ -1,2 +1,2 @@\n"
            "-old_val\n"
            "+new_val\n"
            " ctx\n"
        )
        files = review_pr.split_unified_diff(diff)
        self.assertEqual(len(files), 2)
        renamed = files[0]
        self.assertTrue(renamed.is_renamed)
        self.assertIn("[L10|R20]  keep", renamed.annotated_text)
        self.assertIn("[L11] -removed", renamed.annotated_text)
        self.assertIn("[R21] +added", renamed.annotated_text)
        self.assertIn("[L12|R22]  end", renamed.annotated_text)
        # Renamed LEFT anchors excluded; RIGHT anchors allowed.
        self.assertIn(("new_name.py", "RIGHT", 21), renamed.valid_anchors)
        self.assertNotIn(("new_name.py", "LEFT", 11), renamed.valid_anchors)

        normal = files[1]
        self.assertFalse(normal.is_renamed)
        self.assertIn(("src/app.py", "LEFT", 1), normal.valid_anchors)
        self.assertIn(("src/app.py", "RIGHT", 1), normal.valid_anchors)

    def test_structured_extraction_fallback_and_inline_cap_overflow(self) -> None:
        # Malformed JSON falls back to prose cleanly.
        parsed, prose = review_pr.extract_structured_review("```json\n{not json\n```\nPlain review.")
        self.assertIsNone(parsed)
        self.assertIn("Plain review.", prose)

        anchors = {("src/app.py", "RIGHT", i) for i in range(1, 30)}
        findings = [
            {
                "severity": "HIGH",
                "path": "src/app.py",
                "side": "RIGHT",
                "line": i,
                "title": f"Finding {i}",
                "body": f"Body {i}",
            }
            for i in range(1, 23)
        ]
        # Add an out-of-hunk finding and a bool-line finding (must be downgraded, never dropped).
        findings.append(
            {"severity": "LOW", "path": "src/app.py", "side": "RIGHT", "line": 999, "title": "OOH", "body": "Out"}
        )
        findings.append(
            {"severity": "LOW", "path": "src/app.py", "side": "RIGHT", "line": True, "title": "Bool", "body": "Bad"}
        )
        raw_reply = "```json\n" + json.dumps({"summary": "Overview", "findings": findings}) + "\n```"
        structured, _ = review_pr.extract_structured_review(raw_reply)
        assert structured is not None
        summary, inlines, body_findings, all_san = review_pr.validate_and_partition_findings(structured, anchors)
        self.assertEqual(summary, "Overview")
        self.assertEqual(len(inlines), review_pr.MAX_INLINE_COMMENTS)
        self.assertEqual(len(body_findings), 4)
        self.assertEqual(len(all_san), 24)
        reasons = {item["downgrade_reason"] for item in body_findings}
        self.assertEqual(reasons, {"inline_cap_overflow", "out_of_hunk_or_renamed_left", "invalid_anchor"})

    def test_github_body_cap_resanitizes_and_closes_fence(self) -> None:
        long_main = "```python\n" + ("x = 1\n" * 12000)
        marker = review_pr.build_idempotency_marker("example-org", "example-repo", 42, "review", "abc123")
        suffix = f"\n\n---\n*Footer*\n\n{marker}"
        capped = review_pr.enforce_github_body_cap(long_main, suffix)
        self.assertLessEqual(len(capped), review_pr.GITHUB_MAX_BODY_CHARS)
        self.assertTrue(capped.endswith(marker))
        self.assertIn("```", capped.split("[truncated:")[0])
        self.assertEqual(
            review_pr.match_idempotency_marker(capped, "example-org", "example-repo", 42, "review", "abc123"),
            "abc123",
        )
        # Marker not on final line must not match.
        self.assertIsNone(
            review_pr.match_idempotency_marker(capped + "\ntrailing", "example-org", "example-repo", 42, "review")
        )

    def test_lockfile_acquire_contention_and_stale_reclaim(self) -> None:
        lock_path = review_pr.acquire_pr_lock("example-org", "example-repo", 77)
        try:
            self.assertTrue(lock_path.is_file())
            with self.assertRaises(review_pr.ReviewError) as ctx:
                review_pr.acquire_pr_lock("example-org", "example-repo", 77)
            self.assertEqual(ctx.exception.exit_code, review_pr.EXIT_RUNTIME)
        finally:
            review_pr.release_pr_lock(lock_path)
        self.assertFalse(lock_path.exists())

        # Stale dead PID lock gets reclaimed.
        lock_path.write_text(json.dumps({"pid": 99999999, "created_at": 1.0}), encoding="utf-8")
        reclaimed = review_pr.acquire_pr_lock("example-org", "example-repo", 77)
        try:
            data = json.loads(reclaimed.read_text(encoding="utf-8"))
            self.assertEqual(data["pid"], os.getpid())
        finally:
            review_pr.release_pr_lock(reclaimed)

        # Expired mtime lock gets reclaimed even if PID is alive.
        lock_path.write_text(json.dumps({"pid": os.getpid(), "created_at": 1.0}), encoding="utf-8")
        old_ts = 1000.0
        os.utime(lock_path, (old_ts, old_ts))
        reclaimed2 = review_pr.acquire_pr_lock("example-org", "example-repo", 77)
        review_pr.release_pr_lock(reclaimed2)

    def test_manual_pagination_stops_short_and_caps_at_ten_pages(self) -> None:
        seen_endpoints: list[str] = []

        def fake_gh(args: list[str], timeout: int = 60, input_text: str | None = None) -> str:
            ep = args[1]
            seen_endpoints.append(ep)
            self.assertNotIn("--paginate", args)
            self.assertNotIn("--slurp", args)
            if ep.endswith("page=1"):
                return json.dumps([{"id": i} for i in range(100)])
            return json.dumps([{"id": 100}, {"id": 101}])

        with mock.patch.object(review_pr, "run_gh_command", side_effect=fake_gh):
            items = review_pr.fetch_paginated_gh_list("repos/example-org/example-repo/issues/1/comments")
        self.assertEqual(len(items), 102)
        self.assertEqual(len(seen_endpoints), 2)

        cap_calls: list[str] = []

        def fake_gh_full(args: list[str], timeout: int = 60, input_text: str | None = None) -> str:
            cap_calls.append(args[1])
            return json.dumps([{"id": i} for i in range(100)])

        with mock.patch.object(review_pr, "run_gh_command", side_effect=fake_gh_full):
            items_full = review_pr.fetch_paginated_gh_list("repos/example-org/example-repo/issues/1/comments")
        self.assertEqual(len(items_full), 1000)
        self.assertEqual(len(cap_calls), 10)

    def test_post_from_hash_mismatch_and_target_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            rep = self._make_phase2_report(Path(td))
            # Tamper with rendered_body -> exit 3.
            tampered = json.loads(rep.read_text(encoding="utf-8"))
            tampered["rendered_body"] = "TAMPERED"
            rep.write_text(json.dumps(tampered), encoding="utf-8")
            with self.assertRaises(review_pr.ReviewError) as ctx:
                review_pr.load_post_from_report(str(rep), "example-org", "example-repo", 42, [], set())
            self.assertEqual(ctx.exception.exit_code, review_pr.EXIT_SECURITY)

            # Repo mismatch -> exit 2.
            rep2 = self._make_phase2_report(Path(td), pr_num=99)
            with self.assertRaises(review_pr.ReviewError) as ctx2:
                review_pr.load_post_from_report(str(rep2), "example-org", "example-repo", 42, [], set())
            self.assertEqual(ctx2.exception.exit_code, review_pr.EXIT_CONFIG)

    def test_gh_version_fork_refusal_and_output_scan_inline_secret(self) -> None:
        with (
            mock.patch.object(review_pr, "run_gh_command", return_value="gh version 2.19.0\n"),
            self.assertRaises(review_pr.ReviewError) as ctx,
        ):
            review_pr.check_gh_version()
        self.assertEqual(ctx.exception.exit_code, review_pr.EXIT_CONFIG)

        with mock.patch.object(review_pr, "run_gh_command", return_value="gh version 2.94.0\n"):
            self.assertEqual(review_pr.check_gh_version(), (2, 94, 0))

        # Fork PR refused without --allow-fork-post.
        pub = {"isPrivate": False, "visibility": "PUBLIC", "nameWithOwner": "example-org/example-repo"}

        def fake_gh_fork(args: list[str], timeout: int = 60, input_text: str | None = None) -> str:
            if args == ["--version"]:
                return "gh version 2.94.0\n"
            if args[:2] == ["repo", "view"]:
                return json.dumps(pub)
            if args[:2] == ["pr", "view"]:
                return json.dumps(_sample_metadata(is_fork=True))
            if args[:1] == ["api"] and "pulls/42" in args[1]:
                return json.dumps({"locked": False})
            raise AssertionError(f"Unexpected gh call: {args}")

        with (
            mock.patch.object(review_pr, "run_gh_command", side_effect=fake_gh_fork),
            mock.patch.object(sys.stdin, "isatty", return_value=True),
            redirect_stderr(io.StringIO()),
        ):
            rc = review_pr.main(
                ["https://github.com/example-org/example-repo/pull/42", "--post", "comment", "--no-denywords"]
            )
        self.assertEqual(rc, review_pr.EXIT_SECURITY)

        # Output scan catches secret inside inline_comments[0].body.
        secret = _synth_gh_token("Q1w2E3r4T5y6")
        hits, red = review_pr.scan_review_outputs(
            "Clean body",
            "Clean comment",
            [{"path": "src/app.py", "side": "RIGHT", "line": 2, "body": f"leak {secret}"}],
            [],
            set(),
        )
        self.assertTrue(any(h.section == "inline_comments[0].body" for h in hits))
        self.assertNotIn(secret, red)
        self.assertIn("[REDACTED:github_token]", red)

    def test_post_from_review_decline_accept_and_duplicate_skip(self) -> None:
        pub = {"isPrivate": False, "visibility": "PUBLIC", "nameWithOwner": "example-org/example-repo"}
        posted_payloads: list[tuple[list[str], str | None]] = []
        with tempfile.TemporaryDirectory() as td:
            rep = self._make_phase2_report(Path(td))
            marker = review_pr.build_idempotency_marker("example-org", "example-repo", 42, "review", "abc123def456")

            def make_fake_gh(existing_reviews: list[dict[str, object]]):
                def _gh(args: list[str], timeout: int = 60, input_text: str | None = None) -> str:
                    if args == ["--version"]:
                        return "gh version 2.94.0\n"
                    if args[:2] == ["repo", "view"]:
                        return json.dumps(pub)
                    if args[:2] == ["pr", "view"] and args[-1] == "headRefOid":
                        return json.dumps({"headRefOid": "abc123def456"})
                    if args[:2] == ["pr", "view"]:
                        return json.dumps(_sample_metadata())
                    if args == ["api", "user"]:
                        return json.dumps({"login": "reviewer-bot"})
                    if args[:1] == ["api"] and "pulls/42/reviews" in args[1] and "--method" not in args:
                        return json.dumps(existing_reviews)
                    if args[:1] == ["api"] and "pulls/42" in args[1] and "--method" not in args:
                        return json.dumps({"locked": False})
                    if "--method" in args:
                        posted_payloads.append((args, input_text))
                        return json.dumps({"id": 1})
                    raise AssertionError(f"Unexpected gh call: {args}")

                return _gh

            # Decline at HITL prompt -> exit 0, zero writes, fallback saved.
            out_buf = io.StringIO()
            err_buf = io.StringIO()
            with (
                mock.patch.object(review_pr, "run_gh_command", side_effect=make_fake_gh([])),
                mock.patch.object(sys.stdin, "isatty", return_value=True),
                mock.patch("builtins.input", return_value="n"),
                redirect_stdout(out_buf),
                redirect_stderr(err_buf),
            ):
                rc_decl = review_pr.main(
                    [
                        "https://github.com/example-org/example-repo/pull/42",
                        "--post",
                        "review",
                        "--post-from",
                        str(rep),
                        "--no-denywords",
                    ]
                )
            self.assertEqual(rc_decl, review_pr.EXIT_OK)
            self.assertEqual(posted_payloads, [])
            self.assertIn("Inline comments (1)", out_buf.getvalue())
            self.assertIn("Saved fallback" if "Saved fallback" in err_buf.getvalue() else "Post declined", err_buf.getvalue())

            # Accept with --post-from --yes -> posts COMMENT-only review via stdin.
            with (
                mock.patch.object(review_pr, "run_gh_command", side_effect=make_fake_gh([])),
                redirect_stderr(io.StringIO()),
            ):
                rc_acc = review_pr.main(
                    [
                        "https://github.com/example-org/example-repo/pull/42",
                        "--post",
                        "review",
                        "--post-from",
                        str(rep),
                        "--yes",
                        "--no-denywords",
                    ]
                )
            self.assertEqual(rc_acc, review_pr.EXIT_OK)
            self.assertEqual(len(posted_payloads), 1)
            method_args, payload_str = posted_payloads[0]
            self.assertIn("--input", method_args)
            assert payload_str is not None
            payload = json.loads(payload_str)
            self.assertEqual(payload["event"], "COMMENT")
            self.assertEqual(payload["commit_id"], "abc123def456")
            self.assertEqual(len(payload["comments"]), 1)

            # Duplicate review for same head_sha -> skips cleanly without posting.
            posted_payloads.clear()
            existing = [{"user": {"login": "reviewer-bot"}, "body": f"old\n\n{marker}"}]
            with (
                mock.patch.object(review_pr, "run_gh_command", side_effect=make_fake_gh(existing)),
                redirect_stderr(io.StringIO()),
            ):
                rc_dup = review_pr.main(
                    [
                        "https://github.com/example-org/example-repo/pull/42",
                        "--post",
                        "review",
                        "--post-from",
                        str(rep),
                        "--yes",
                        "--no-denywords",
                    ]
                )
            self.assertEqual(rc_dup, review_pr.EXIT_OK)
            self.assertEqual(posted_payloads, [])

    def test_patch_toctou_and_stale_head_after_prompt_fail_closed(self) -> None:
        pub = {"isPrivate": False, "visibility": "PUBLIC", "nameWithOwner": "example-org/example-repo"}
        marker = review_pr.build_idempotency_marker("example-org", "example-repo", 42, "comment", "oldsha")
        posted: list[list[str]] = []

        # PATCH TOCTOU fails when comment author changed before PATCH.
        def fake_gh_toctou(args: list[str], timeout: int = 60, input_text: str | None = None) -> str:
            if args[:2] == ["repo", "view"]:
                return json.dumps(pub)
            if args[:2] == ["pr", "view"] and args[-1] == "headRefOid":
                return json.dumps({"headRefOid": "abc123def456"})
            if args[:1] == ["api"] and "issues/comments/55" in args[1]:
                return json.dumps({"user": {"login": "other-user"}, "body": f"hi\n\n{marker}"})
            if args[:1] == ["api"] and "pulls/42" in args[1]:
                return json.dumps({"locked": False})
            if "--method" in args:
                posted.append(args)
            raise AssertionError(f"Unexpected call: {args}")

        with (
            mock.patch.object(review_pr, "run_gh_command", side_effect=fake_gh_toctou),
            redirect_stderr(io.StringIO()),
            self.assertRaises(review_pr.ReviewError) as ctx,
        ):
            review_pr.post_to_github(
                owner="example-org",
                repo="example-repo",
                pr_num=42,
                post_mode="comment",
                head_sha="abc123def456",
                auth_login="reviewer-bot",
                existing_comment_id=55,
                final_body=f"body\n\n{marker}",
                inline_comments=[],
                has_out_md=False,
            )
        self.assertEqual(ctx.exception.exit_code, review_pr.EXIT_SECURITY)
        self.assertEqual(posted, [])

        # Head SHA advanced before posting -> exit 3, zero writes.
        def fake_gh_stale(args: list[str], timeout: int = 60, input_text: str | None = None) -> str:
            if args[:2] == ["repo", "view"]:
                return json.dumps(pub)
            if args[:2] == ["pr", "view"] and args[-1] == "headRefOid":
                return json.dumps({"headRefOid": "newsha999"})
            if args[:1] == ["api"] and "pulls/42" in args[1]:
                return json.dumps({"locked": False})
            if "--method" in args:
                posted.append(args)
            raise AssertionError(f"Unexpected call: {args}")

        with (
            mock.patch.object(review_pr, "run_gh_command", side_effect=fake_gh_stale),
            redirect_stderr(io.StringIO()),
            self.assertRaises(review_pr.ReviewError) as ctx2,
        ):
            review_pr.post_to_github(
                owner="example-org",
                repo="example-repo",
                pr_num=42,
                post_mode="review",
                head_sha="abc123def456",
                auth_login="reviewer-bot",
                existing_comment_id=None,
                final_body="body",
                inline_comments=[],
                has_out_md=False,
            )
        self.assertEqual(ctx2.exception.exit_code, review_pr.EXIT_SECURITY)
        self.assertEqual(posted, [])


if __name__ == "__main__":
    unittest.main()
