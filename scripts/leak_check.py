"""Check repository files for local denywords, home paths, emails, public IPv4s, secrets, and UUIDs.
Standard library only (Python 3.11+).

    python3 scripts/leak_check.py
    python3 scripts/leak_check.py --words leak_words.txt --require-words --staged
    git diff --cached | python3 scripts/leak_check.py --words leak_words.txt --require-words --stdin
    python3 scripts/leak_check.py path/to/file.md
"""

from __future__ import annotations

import argparse
import ipaddress
import os
import re
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", "__pycache__", ".venv", "node_modules"}
SKIP_FILES = {"leak_words.txt", "leak_words.meta.json", ".leak_words.lock"}
SKIP_SUFFIXES = {".pyc", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".zip", ".ico"}

HOME_PATH = re.compile(
    r"(?:[A-Za-z]:[/\\]Users[/\\]|(?<![A-Za-z0-9_.:/])(?:/home|/Users)/)([^\s/\\`\"')\]>]+)"
)
ALLOWED_HOME_USERS = {
    "user",
    "username",
    "public",
    "default",
    "ubuntu",
    "node",
    "vscode",
    "codespace",
    "runner",
}

EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
ALLOWED_EMAIL_DOMAINS = ("example.com", "contoso.com", "users.noreply.github.com")

IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
DOC_NETS = (
    ipaddress.ip_network("192.0.2.0/24"),
    ipaddress.ip_network("198.51.100.0/24"),
    ipaddress.ip_network("203.0.113.0/24"),
)

SECRET_TOKEN = re.compile(
    r"\b(sk-[\w-]{16,}|ghp_\w{20,}|github_pat_\w{20,}|xai-\w{16,}|AKIA[0-9A-Z]{16})"
)
UUID_RE = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
    re.IGNORECASE,
)
ALLOWED_UUIDS = {
    "00000000-0000-0000-0000-000000000000",
    "550e8400-e29b-41d4-a716-446655440000",
}


def parse_terms(lines: Iterable[str], *, include_outbound: bool = False) -> list[str]:
    """Parse denyword lines, skipping blanks, comments, and <placeholders>.

    Supports optional scope/match prefixes: ``substr:``, ``outbound:`` (word
    boundary), and ``outbound-substr:`` (substring match). ``outbound:*``
    rules are skipped by default unless ``include_outbound=True``.
    """
    seen: set[str] = set()
    terms: list[str] = []
    for line in lines:
        raw = line.strip()
        if not raw or raw.startswith(("#", "<")):
            continue
        low = raw.lower()
        if low.startswith("outbound-substr:"):
            if not include_outbound:
                continue
            body = raw[16:].strip()
            if not body or body.startswith("<"):
                continue
            term = f"substr:{body}"
        elif low.startswith("outbound:"):
            if not include_outbound:
                continue
            body = raw[9:].strip()
            if not body or body.startswith("<"):
                continue
            term = body
        elif low.startswith("substr:"):
            body = raw[7:].strip()
            if not body or body.startswith("<"):
                continue
            term = f"substr:{body}"
        else:
            term = raw
        key = term.lower()
        if key not in seen:
            seen.add(key)
            terms.append(term)
    return terms


def load_words(path: Path, *, include_outbound: bool = False) -> list[str]:
    """Load denyword terms from a file; returns [] if the file does not exist."""
    if not path.is_file():
        return []
    return parse_terms(path.read_text(encoding="utf-8").splitlines(), include_outbound=include_outbound)


def compile_term(term: str) -> re.Pattern[str]:
    """Compile a denyword with alphanumeric word boundaries unless prefixed with substr:."""
    if term.lower().startswith("substr:"):
        return re.compile(re.escape(term[7:].strip()), re.IGNORECASE)
    prefix = r"(?<![A-Za-z0-9])" if term[0].isalnum() else ""
    suffix = r"(?![A-Za-z0-9])" if term[-1].isalnum() else ""
    return re.compile(f"{prefix}{re.escape(term)}{suffix}", re.IGNORECASE)


def compile_terms(terms: Iterable[str]) -> list[tuple[str, re.Pattern[str]]]:
    """Compile a sequence of denyword terms into (term, regex) pairs."""
    return [(t, compile_term(t)) for t in terms if t]


def is_home_path_allowed(user: str) -> bool:
    """Return True if a matched home directory username is a documented placeholder."""
    return user.startswith(("<", "$", "%")) or user.lower() in ALLOWED_HOME_USERS


def find_home_paths(line: str) -> list[str]:
    """Return non-placeholder local user home paths found in a line."""
    return [m.group(0) for m in HOME_PATH.finditer(line) if not is_home_path_allowed(m.group(1))]


def find_emails(line: str) -> list[str]:
    """Return non-placeholder email addresses found in a line."""
    return [m.group(0) for m in EMAIL.finditer(line) if not m.group(0).lower().endswith(ALLOWED_EMAIL_DOMAINS)]


def find_public_ipv4s(line: str) -> list[str]:
    """Return global IPv4 addresses outside RFC 5737 documentation ranges."""
    hits: list[str] = []
    for m in IPV4.finditer(line):
        try:
            ip = ipaddress.ip_address(m.group(0))
        except ValueError:
            continue
        if ip.is_global and not any(ip in net for net in DOC_NETS):
            hits.append(str(ip))
    return hits


def find_secret_tokens(line: str) -> list[str]:
    """Return True-equivalent token hits (never echoed verbatim to callers)."""
    return ["secret-token"] if SECRET_TOKEN.search(line) else []


def find_uuids(line: str) -> list[str]:
    """Return non-placeholder UUIDs found in a line."""
    return [m.group(0) for m in UUID_RE.finditer(line) if m.group(0).lower() not in ALLOWED_UUIDS]


def scan_text(
    text: str,
    compiled: list[tuple[str, re.Pattern[str]]],
    check_home: bool = True,
    check_net: bool = True,
    check_secrets: bool = True,
) -> list[tuple[int, str]]:
    """Return (line_number, message) findings for a text block without echoing denywords."""
    findings: list[tuple[int, str]] = []
    for n, line in enumerate(text.splitlines(), 1):
        if check_home and find_home_paths(line):
            findings.append((n, "local user home path; use %USERPROFILE%, $HOME, or a placeholder"))
        if check_net:
            if find_emails(line):
                findings.append((n, "email address; use a placeholder such as user@contoso.com"))
            for ip in find_public_ipv4s(line):
                findings.append((n, f"public IP {ip}; use a 10.x or RFC 5737 documentation address"))
        if check_secrets:
            if find_secret_tokens(line):
                findings.append((n, "possible API key or token prefix; remove before committing"))
            if find_uuids(line):
                findings.append((n, "UUID; use a neutral placeholder such as <id>"))
        if any(rx.search(line) for _, rx in compiled):
            findings.append((n, "matches local denyword"))
    return findings


def should_skip(path: Path, root: Path) -> bool:
    """Return True for directories, binaries, and local denyword lifecycle artifacts."""
    if not path.is_file():
        return True
    if path.name in SKIP_FILES or path.name.endswith(".leak_words.tmp"):
        return True
    if path.suffix.lower() in SKIP_SUFFIXES:
        return True
    try:
        parts = path.resolve().relative_to(root.resolve()).parts
    except ValueError:
        parts = path.parts
    return any(part in SKIP_DIRS for part in parts)


def staged_paths(root: Path) -> list[Path]:
    """Return git-staged added/copied/modified paths under root."""
    r = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    return [root / line for line in r.stdout.splitlines() if line.strip()]


def scan_paths(
    root: Path = ROOT,
    compiled: list[tuple[str, re.Pattern[str]]] = (),
    paths: Iterable[Path] | None = None,
    check_home: bool = True,
    check_net: bool = True,
    check_secrets: bool = True,
) -> list[tuple[str, int, str]]:
    """Scan text files under root (or explicit paths) and return (rel, line, msg) findings."""
    candidates = sorted(root.rglob("*")) if paths is None else list(paths)
    findings: list[tuple[str, int, str]] = []
    root_resolved = root.resolve()
    for p in candidates:
        if should_skip(p, root):
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        if "\x00" in text[:4096]:
            continue
        try:
            rel = p.resolve().relative_to(root_resolved).as_posix()
        except ValueError:
            rel = p.as_posix()
        for line_no, msg in scan_text(
            text,
            compiled,
            check_home=check_home,
            check_net=check_net,
            check_secrets=check_secrets,
        ):
            findings.append((rel, line_no, msg))
    return findings


def format_finding(rel: str, line_no: int, msg: str, gha: bool) -> str:
    """Format a finding for GitHub Actions annotations or plain terminal output."""
    if gha:
        return f"::error file={rel},line={line_no}::{msg}"
    return f"error: {rel}:{line_no}: {msg}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=ROOT, help="repository root to scan")
    ap.add_argument("--words", type=Path, help="denyword file (defaults to <root>/leak_words.txt if present)")
    ap.add_argument("--require-words", action="store_true", help="fail if the denyword file is missing")
    ap.add_argument("--staged", action="store_true", help="scan only git-staged files")
    ap.add_argument("--stdin", action="store_true", help="scan text read from stdin (e.g., diff or PR body)")
    ap.add_argument("--no-home-paths", action="store_true", help="disable local user home-path checks")
    ap.add_argument("--no-net", action="store_true", help="disable email and public IPv4 checks")
    ap.add_argument("--no-secrets", action="store_true", help="disable token-prefix and UUID checks")
    ap.add_argument(
        "--include-outbound",
        action="store_true",
        help="also enforce outbound:/outbound-substr: rules",
    )
    ap.add_argument("paths", nargs="*", type=Path, help="optional specific files to scan")
    args = ap.parse_args(argv)

    root = args.root.resolve()
    words_path = args.words if args.words is not None else (root / "leak_words.txt")
    if args.require_words and not words_path.is_file():
        print(f"error: denyword file not found: {words_path}")
        return 1

    compiled = compile_terms(load_words(words_path, include_outbound=args.include_outbound))
    gha = os.environ.get("GITHUB_ACTIONS", "").lower() == "true"
    if args.stdin:
        text = sys.stdin.read()
        findings = [
            ("<stdin>", line_no, msg)
            for line_no, msg in scan_text(
                text,
                compiled,
                check_home=not args.no_home_paths,
                check_net=not args.no_net,
                check_secrets=not args.no_secrets,
            )
        ]
    else:
        if args.paths:
            targets: list[Path] | None = [p if p.is_absolute() else root / p for p in args.paths]
        elif args.staged:
            targets = staged_paths(root)
        else:
            targets = None

        findings = scan_paths(
            root,
            compiled,
            paths=targets,
            check_home=not args.no_home_paths,
            check_net=not args.no_net,
            check_secrets=not args.no_secrets,
        )
    for rel, line_no, msg in findings:
        print(format_finding(rel, line_no, msg, gha=gha))
    if findings:
        print(f"{len(findings)} leak issue(s) found")
        return 1
    print(f"leak check passed ({len(compiled)} denyword(s) active)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
