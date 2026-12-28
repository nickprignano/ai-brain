"""Unit tests for scripts/leak_check.py."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import leak_check


class LeakCheckTests(unittest.TestCase):
    def test_parse_and_compile_denywords(self) -> None:
        terms = leak_check.parse_terms(
            [
                "",
                "# comment",
                "<placeholder>",
                "AcmeCorp",
                "acmecorp",
                "substr:internal-proj",
                "substr:<ignore>",
            ]
        )
        self.assertEqual(terms, ["AcmeCorp", "substr:internal-proj"])
        compiled = leak_check.compile_terms(terms)

        # Word boundary prevents matching inside a larger identifier.
        self.assertEqual(leak_check.scan_text("myacmecorpname", compiled, check_home=False, check_net=False), [])
        hits = leak_check.scan_text("working for AcmeCorp today", compiled, check_home=False, check_net=False)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0], (1, "matches local denyword"))

        # substr: matches inside larger identifiers.
        hits = leak_check.scan_text("repo_internal-proj_v2", compiled, check_home=False, check_net=False)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0], (1, "matches local denyword"))

    def test_home_paths(self) -> None:
        win_real = "C:\\" + "Users" + "\\alice\\docs"
        posix_real = "/" + "home" + "/alice/project"
        win_ok = "C:\\" + "Users" + "\\user\\docs"
        posix_ok = "/" + "home" + "/<user>/project"
        self.assertTrue(leak_check.find_home_paths(win_real))
        self.assertTrue(leak_check.find_home_paths(posix_real))
        self.assertFalse(leak_check.find_home_paths(win_ok))
        self.assertFalse(leak_check.find_home_paths(posix_ok))

    def test_emails(self) -> None:
        real_email = "alice" + "@" + "corp.invalid"
        ok_example = "alice" + "@" + "example.com"
        ok_contoso = "alice" + "@" + "contoso.com"
        ok_noreply = "123+alice" + "@" + "users.noreply.github.com"
        self.assertTrue(leak_check.find_emails(real_email))
        self.assertFalse(leak_check.find_emails(ok_example))
        self.assertFalse(leak_check.find_emails(ok_contoso))
        self.assertFalse(leak_check.find_emails(ok_noreply))

    def test_public_ipv4s(self) -> None:
        pub = "8." + "8." + "8." + "8"
        priv = "10." + "0." + "0." + "5"
        doc1 = "192." + "0." + "2." + "10"
        doc2 = "198." + "51." + "100." + "1"
        doc3 = "203." + "0." + "113." + "42"
        self.assertEqual(leak_check.find_public_ipv4s(f"host {pub}"), [pub])
        self.assertEqual(leak_check.find_public_ipv4s(f"host {priv} {doc1} {doc2} {doc3}"), [])

    def test_skips_leak_words_file(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "leak_words.txt").write_text("SecretWord\n", encoding="utf-8")
            (root / "note.md").write_text("contains SecretWord here\n", encoding="utf-8")
            compiled = leak_check.compile_terms(leak_check.load_words(root / "leak_words.txt"))
            findings = leak_check.scan_paths(root, compiled)
            self.assertEqual(findings, [("note.md", 1, "matches local denyword")])

    def test_outbound_prefixes_parsed(self) -> None:
        default_terms = leak_check.parse_terms(
            [
                "PlainTerm",
                "substr:plain-sub",
                "outbound:PrivateRepo",
                "outbound-substr:internal-suffix",
            ]
        )
        self.assertEqual(default_terms, ["PlainTerm", "substr:plain-sub"])
        terms = leak_check.parse_terms(
            [
                "outbound:PrivateRepo",
                "outbound:privaterepo",
                "outbound-substr:internal-suffix",
                "outbound:<placeholder>",
            ],
            include_outbound=True,
        )
        self.assertEqual(terms, ["PrivateRepo", "substr:internal-suffix"])
        compiled = leak_check.compile_terms(terms)
        self.assertEqual(
            leak_check.scan_text("myprivatereponame", compiled, check_home=False, check_net=False, check_secrets=False),
            [],
        )
        self.assertEqual(
            leak_check.scan_text("ref PrivateRepo here", compiled, check_home=False, check_net=False, check_secrets=False),
            [(1, "matches local denyword")],
        )
        self.assertEqual(
            leak_check.scan_text("pkg_internal-suffix_v1", compiled, check_home=False, check_net=False, check_secrets=False),
            [(1, "matches local denyword")],
        )

    def test_secret_tokens_and_uuids(self) -> None:
        fake_key = "sk-" + "a" * 20
        real_uuid = "-".join(("1" * 8, "2" * 4, "3" * 4, "4" * 4, "5" * 12))
        allowed_uuid = "550e8400-e29b-41d4-a716-446655440000"
        self.assertTrue(leak_check.find_secret_tokens(f"token={fake_key}"))
        self.assertEqual(leak_check.find_uuids(f"id={allowed_uuid}"), [])
        self.assertEqual(leak_check.find_uuids(f"id={real_uuid}"), [real_uuid])
        hits = leak_check.scan_text(f"{fake_key}\n{real_uuid}\n{allowed_uuid}\n", [], check_home=False, check_net=False)
        self.assertEqual(len(hits), 2)
        self.assertEqual(hits[0][0], 1)
        self.assertEqual(hits[1][0], 2)

    def test_stdin_cli(self) -> None:
        import io
        from contextlib import redirect_stdout

        with tempfile.TemporaryDirectory() as td:
            words_file = Path(td) / "words.txt"
            words_file.write_text("HardSecret\noutbound:SecretProj\n", encoding="utf-8")
            orig_stdin = sys.stdin
            try:
                sys.stdin = io.StringIO("clean diff text\n")
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(leak_check.main(["--words", str(words_file), "--require-words", "--stdin"]), 0)
                sys.stdin = io.StringIO("mentions SecretProj\n")
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(leak_check.main(["--words", str(words_file), "--require-words", "--stdin"]), 0)
                sys.stdin = io.StringIO("mentions HardSecret\n")
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(leak_check.main(["--words", str(words_file), "--require-words", "--stdin"]), 1)
                sys.stdin = io.StringIO("mentions SecretProj\n")
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(
                        leak_check.main(
                            ["--words", str(words_file), "--require-words", "--include-outbound", "--stdin"]
                        ),
                        1,
                    )
            finally:
                sys.stdin = orig_stdin


if __name__ == "__main__":
    unittest.main()
