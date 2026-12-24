---
title: "Known errors"
summary: "Errors hit with AI APIs, SDKs, agents and tooling: symptom, cause, fix and source"
topic: troubleshooting
status: verified
last_reviewed: 2026-12-24
---

# Known errors

Errors we've hit, what caused them and what fixed them. Fixes marked *(unverified)* haven't been
confirmed yet.

| Symptom | Cause | Fix | Source |
|---|---|---|---|
| GitHub REST API calls fail from a Cloudflare Worker but work from a browser or curl | GitHub requires a User-Agent header, and fetch() in a Worker doesn't send one | Set a User-Agent header naming your app on every request | [README.md](../platforms/README.md#calling-githubs-api-from-cloudflare-workers) |
| `disallowed_useragent` from Google sign-in inside an Android app | Google OAuth blocks sign-in in embedded WebViews | Wrap the web app as a Trusted Web Activity, or install it as a PWA from Chrome | [README.md](../platforms/README.md#google-sign-in-inside-android-app-wrappers) |
| UnicodeDecodeError: 'charmap' codec can't decode byte ... (or mangled non-ASCII text) when a Python script reads or writes a file on Windows | Before Python 3.15 (PEP 686), open(), Path.read_text() and Path.write_text() without encoding= use the ANSI code page on Windows, not UTF-8 | Pass `encoding="utf-8"` to every text open | [link](https://peps.python.org/pep-0686/) |
| A jq `test("^- \\[x\\]"; "m")` filter misses a ticked checkbox in an issue body | In jq 1.7, tried on a two-line body, `^` matched only at the start of the string, with or without the `"m"` flag | Match a line start with `(^|\n)` instead | *unverified* |
| A pull request opened by a workflow waits forever on required checks that never start | Events caused by a workflow's `GITHUB_TOKEN` don't trigger other workflows, so `pull_request` checks never run on the PR it opens | Close and reopen the PR once (a person's reopen starts them) | [link](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) |
| Markdown code fences in a PR or issue body are stripped or mangled into stray control characters (`\n`, `\t`) after running `gh pr create` from Windows PowerShell 5.1 | Double-quoted PowerShell here-strings (`@"..."@`) and double-quoted strings evaluate backticks as escape sequences before the CLI runs | Use single-quoted here-strings (`@' ... '@`) or `--body-file <path>`, paired with an offline PR-text hygiene check | [README.md](../agents/README.md#pre-tool-guard-pattern-in-process-rules-quoting-and-scoped-instructions) |

## Adding an entry

Add a row to the table above with the exact error text as the symptom, the cause, the fix, and a
source (a KB page or an https link).
