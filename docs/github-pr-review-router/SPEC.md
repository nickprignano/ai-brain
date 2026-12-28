# GitHub PR Review Helper (`review_pr.py`): Specification

**Status:** Phase 1 & Phase 2 implemented (read-only preview default; HITL-confirmed `COMMENT`-only posting and `--post-from` enabled; `--max-bundle-bytes` remains `48000` pending standalone `copilot` CLI `100 KB` benchmark).
**Related:** [ADR 0025 (accepted)](../knowledge/decisions/0025-github-pr-review-router.md) | [external-ai-router Skill](../../skills/external-ai-router/SKILL.md) | [Decision 0017](../knowledge/decisions/0017-outside-review-for-high-stakes-work.md) | [Guardrails](../guardrails.md)

---

## 0. Goal, Non-Goals, and Design Principles

### Goal

Specify `skills/external-ai-router/scripts/review_pr.py`, a Python 3.11+ standard-library local CLI
helper that sits in front of `skills/external-ai-router/scripts/dispatch_ai.py` to run single-pass,
non-PAYG, cross-family reviews on **public** GitHub pull requests:

1. Validate `owner`, `repo`, PR number, `--model`, `--path`, and numeric bounds; pin
   `GH_HOST=github.com`; verify the target repository is `PUBLIC` and matches `nameWithOwner`;
   require a denyword file unless `--no-denywords` is passed; and run pre-dispatch safety, state,
   and idempotency gates before spending any AI quota.
2. Fetch PR metadata (`headRefOid`, `baseRefName`, `headRefName`, `state`,
   `isCrossRepository`, `commits`) via `gh pr view --json`, fetch `locked` via
   `gh api repos/<owner>/<repo>/pulls/<num>` (since `gh pr view --json` does not expose `locked`),
   and fetch the unified diff via local `gh`, re-checking `headRefOid`
   immediately after the diff fetch to eliminate mixed-commit TOCTOU races.
3. Strip invisible Unicode (`Cf`, `Cc`, `Co`, Tags `U+E0000–U+E007F`) **first**, build the file
   manifest directly from diff headers (avoiding the 100-entry `gh pr view --json files` cap),
   filter noise, enforce a deterministic total bundle byte cap (`48000` B default), scan
   post-strip text with anchored secret/denyword/heuristic checks, and wrap all untrusted PR content
   (including the manifest) inside randomized per-run boundary tags in an ephemeral directory
   outside any git repository.
4. Dispatch inline via `dispatch_ai.py --lane red-team --prompt-file <bundle.md>` with
   `cwd=<tmpdir>`, **zero `--file` arguments**, **zero `--allow-payg`**, and an **allowlisted**
   child environment (dropping all proxy, `NODE_OPTIONS`, cloud, foundry, and `GH_*` variables by
   construction) so backends remain strictly tool-less (`claude --tools ""`,
   `copilot --available-tools none`, `opencode deny *`, `grok --deny *`). Enforce runtime
   `tool_calls == 0` across all attempts.
5. Aggregate attempt meters across **all** `attempts[]` separated by billing unit, sanitize every
   output field and target with a CommonMark-aware sanitizer (force-closing open fences/spans),
   re-run the secret/denyword scan on rendered Zone B output (saving a redacted quarantine copy on
   post-spend scan hit), and emit sanitized prose/structured preview locally by default (`--post none`).
6. In Phase 2, add annotated diff line numbers, fenced-JSON structured extraction with stateful
   unified diff-hunk validation, `--post-from <out-json>` (same artifact previewed and posted),
   full-body + inline-comment HITL confirmation, manual `?page=N` pagination, stable per-user
   `O_EXCL` lockfile, post-prompt `headRefOid` + visibility freshness checks, and `COMMENT`-only
   review events.

### Non-Goals / Deferred (see [ADR 0025](../knowledge/decisions/0025-github-pr-review-router.md))

- **No private or internal repositories.** Per Guardrail 1 and Decision 0017 step 4, `review_pr.py`
  fails closed on `PRIVATE`, `INTERNAL`, or unknown repository visibility.
- **No `--mode panel` in Phase 1 or Phase 2.** Deferred until `dispatch_ai.py`'s
  `build_reaction_prompt()` wraps Round 2 peer positions in fresh per-run randomized boundary tags
  and strips/regenerates the Round 1 nonce.
- **No `--allow-payg` in Phase 1 or Phase 2.** Zero PAYG API spend (Guardrail 5). Deferred until
  `dispatch_ai.py` scopes `clean_env()` credentials per attempt and defines deterministic spend
  caps.
- **No unattended GitHub Actions workflow using consumer OAuth tokens.**
- **No GitHub credentials, filesystem read tools, shell access, or write tools inside external AI
  CLI subprocesses.** `review_pr.py` never passes `--file` or `--repo-dir` to `dispatch_ai.py`.
- **No `APPROVE` or `REQUEST_CHANGES` review events, no auto-merge, and no execution of commands or
  URLs returned by a reviewer.** Output is advisory only and requires human verification (Decision
  0017).
- **No third-party Python dependencies and no edits to `dispatch_ai.py` in Phase 1 or Phase 2.**

### Phase 1 vs Phase 2 Output Boundary

- **Phase 1 (implemented):** Emits sanitized advisory **prose**, partial-coverage banner,
  provenance footer, and unit-safe attempt meters (`--post none`).
- **Phase 2 (implemented):** Adds line-number-annotated diffs (`[R<n>]`/`[L<n>]`/`[L<old>|R<new>]`),
  fenced-JSON extraction with clean prose fallback, stateful diff-hunk validation/anchoring
  (excluding renamed-file `LEFT` anchors and downgrading overflow/out-of-hunk items to the body),
  `schema_version: 2` reports with canonical `content_sha256`, `--post-from <out-json>`,
  `--allow-fork-post`, `--yes` (requiring `--post-from`), full-body + inline-comment HITL
  confirmation, manual `?page=N` pagination, stable per-user `O_EXCL` lockfile, `65,536`-char body
  cap (re-sanitized after trimming), `PATCH` TOCTOU re-fetch, and `--post comment` / `--post review`
  (`COMMENT`-only).

---

## 1. Architecture & Trust Boundaries

```text
GitHub PR (github.com/<owner>/<repo>#<num>)
    │  gh repo view / gh pr view / gh pr diff (GH_HOST=github.com)
    ▼
┌──────────────────────────────────────────────────────────────────────┐
│ Zone A — Local Orchestrator (review_pr.py + local gh CLI)            │
│  1. Validate owner/repo/num/URL/--model/--path/numeric bounds        │
│  2. Load denywords (fail closed exit 2 unless --no-denywords)        │
│  3. Check repo visibility (PUBLIC) & assert nameWithOwner match      │
│  4. Fetch PR metadata (headRefOid, state, isCrossRepository, commits)│
│     via `gh pr view --json` + `locked` via `gh api .../pulls/<num>`, │
│     then state/locked gate (CLOSED/MERGED/locked -> exit 3)          │
│  5. [Phase 2, --post != none] non-TTY check, fork check, stable      │
│     per-user O_EXCL lockfile, manual ?page=N author marker check     │
│  6. Fetch unified diff; IMMEDIATELY re-check headRefOid (exit 3)     │
│  7. Strip invisible Unicode (Cf/Cc/Co + Tags U+E0000-U+E007F) FIRST  │
│  8. Stateful diff split -> build manifest from diff headers; filter  │
│     lockfiles/generated/binary; apply component caps & --max-bundle- │
│     bytes (48 KB default); reject empty/0-file diff (exit 4)         │
│  9. Post-strip secret/denyword/heuristic scan (exit 3 on hit)        │
│ 10. Write bundle with <<<UNTRUSTED_PR_DATA_<16-hex>>>> delimiters    │
│     (manifest INSIDE tags) in temp dir outside any git repo          │
│ 11. Print resolved red-team chain; re-check visibility (PUBLIC)      │
│ 12. Spawn dispatch_ai.py --lane red-team --prompt-file <bundle.md>   │
│     (ZERO --file, ZERO --repo-dir, ZERO --allow-payg), cwd=<tmpdir>, │
│     ALLOWLISTED env (TMP/TEMP/TMPDIR redirected into tmpdir), Popen  │
│     in own process group, outer timeout w/ SIGINT/SIGTERM forwarding │
│ 13. Assert tool_calls == 0 across ALL attempts[] (exit 3 if nonzero) │
│     & aggregate unit-safe billing buckets                            │
│ 14. [Phase 2] Parse fenced JSON & validate diff-hunk anchors         │
│ 15. CommonMark sanitize ALL output fields/targets (force-closing     │
│     open fences/spans) & re-run secret/denyword/output-heuristic     │
│     scan (write redacted 0600 quarantine copy on hit -> exit 3)      │
│ 16. Append partial-coverage banner & provenance footer; write        │
│     --out-md / --out-json (0600 fallback file on abort)              │
│ 17. [Phase 2, --post != none] Full-body + inline HITL prompt ->      │
│     IMMEDIATELY re-check headRefOid + visibility -> gh api POST/PATCH│
└──────────────────────────────────┬───────────────────────────────────┘
                                   │ --prompt-file + cwd=tmpdir + allowlisted env
                                   ▼
┌──────────────────────────────────────────────────────────────────────┐
│ Zone B — Isolated External Router (dispatch_ai.py)                   │
│  • Non-PAYG red-team chain only (resolved from trusted user config)  │
│  • Runs in ephemeral temp dir (assert_not_in_git_repo)               │
│  • Zero --file args -> tool-less flags per backend:                  │
│    claude (--tools ""), copilot (--available-tools none),            │
│    opencode (deny *), grok (--deny *)                                │
│  • Returns JSON envelope via stdout (never given caller --out-md)    │
└──────────────────────────────────┬───────────────────────────────────┘
                                   │ untrusted reviewer text
                                   ▼
                     (Back to Zone A steps 13–17)
```

### Trust Boundary Table

| Zone | Components | Credentials Held | Untrusted Input Exposed | Allowed Side Effects |
|---|---|---|---|---|
| **Zone A (Local Orchestrator)** | `review_pr.py`, local `gh` CLI | User's `gh` keyring/env auth (pinned to `github.com`) | PR metadata/diff from GitHub; reviewer text & error strings from Zone B | Local temp files, sanitized `--out-md`/`--out-json`, `0600` quarantine/fallback file; Phase 2 `gh` writes after HITL + freshness gates |
| **Zone B (External Router)** | `dispatch_ai.py`, external AI CLIs (`copilot`, `claude`, `opencode`, `grok`) | Each CLI's own subscription login only; **allowlisted** child env (zero proxies, `NODE_OPTIONS`, cloud/foundry, or `GH_*` vars) | Assembled PR bundle (`Zone C`) wrapped in randomized boundary tags via `--prompt-file` | Tool-less read-only inference (`tool_calls == 0` enforced at runtime); zero repo edits, zero GitHub writes |
| **Zone C (Untrusted PR Content)** | PR title, body, branch names, commit subjects, filenames/manifest, unified diff hunks | None | Arbitrary attacker-controlled content (including fork/cross-repo PRs) | None — treated strictly as data |

**Ambient user-level residue (documented limitation):** External CLIs run under the user's local
account, so user-level instruction files or memory (for example in `$HOME/.claude` or OS keyring
stores) can still be read by the vendor CLI itself even with `cwd=<tmpdir>` and disabled repo
instructions. Mitigations: `--no-custom-instructions` / `--disable-slash-commands` / `--no-memory`
flags in `dispatch_ai.py`, Zone B output secret/denyword scanning, and Phase 2's full-body HITL
preview before posting publicly.

---

## 2. Privacy, Visibility & Prompt-Injection Containment

### 2.1 Repository Visibility & Identity Gate (Fail Closed)

Before fetching PR metadata or diffs, `review_pr.py` validates `owner`/`repo`/`num` (Section 3),
sets `GH_HOST=github.com`, and runs:

```text
gh repo view <owner>/<repo> --json isPrivate,visibility,nameWithOwner
```

- Failure, timeout, or unparseable JSON → exit `3`.
- Assert `nameWithOwner.lower() == f"{owner}/{repo}".lower()` → else exit `3`.
- Assert `isPrivate is False` and `visibility == "PUBLIC"` → else exit `3`.
- Re-verify `isPrivate is False`, `visibility == "PUBLIC"`, and `nameWithOwner` match immediately
  before spawning `dispatch_ai.py` (and in Phase 2, again **after** the `[y/N]` prompt immediately
  before any `gh api` write).

### 2.2 Env Allowlist, `cwd=<tmpdir>` & Runtime Tool-Less Enforcement

Instead of a brittle denylist, `review_pr.py` constructs the `dispatch_ai.py` subprocess environment
from an **explicit allowlist**:

- **Platform basics:** `PATH`, `HOME`, `USERPROFILE`, `HOMEDRIVE`, `HOMEPATH`, `APPDATA`,
  `LOCALAPPDATA`, `SYSTEMROOT`, `SYSTEMDRIVE`, `WINDIR`, `COMSPEC`, `PATHEXT`, `PROGRAMFILES`,
  `PROGRAMFILES(X86)`, `COMMONPROGRAMFILES`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME`,
  `XDG_CACHE_HOME`, `LANG`, `LC_ALL`, `LC_CTYPE`, `TERM`.
- **Runtime / containment settings set explicitly by `review_pr.py`:**
  - `TMP`, `TEMP`, `TMPDIR` redirected to `review_pr.py`'s ephemeral `TemporaryDirectory`.
  - `AWS_EC2_METADATA_DISABLED="true"`.
  - `PYTHONUTF8="1"`, `PYTHONIOENCODING="utf-8"`.
  - `GEMINI_HOME` preserved only if set (for trusted user `external-ai-router.json` resolution;
    `dispatch_ai.py` never reads override files from repo `cwd`).
- Everything else — including `HTTPS_PROXY`, `HTTP_PROXY`, `ALL_PROXY`, `NO_PROXY`, `NODE_OPTIONS`,
  `NODE_EXTRA_CA_CERTS`, `SSL_CERT_FILE`, `GH_*`, `GITHUB_*`, `ANTHROPIC_*`, `OPENAI_*`,
  `CLAUDE_CODE_*`, `AZURE_*`, `AWS_*`, `OPENCODE_CONFIG*`, `GROK_*` — is **dropped by construction**.

Subprocess execution guarantees:
- Spawn `dispatch_ai.py` with **`cwd=str(temp_dir)`** (never inheriting a PR checkout directory,
  so CLIs cannot load attacker-controlled `CLAUDE.md`, `AGENTS.md`, `.mcp.json`, or hooks).
- Fail closed (exit `2`) if `temp_dir` itself sits inside a git repository.
- Pass `--lane red-team --prompt-file <bundle.md> --backend <backend> [--model <model>] --timeout
  <timeout>` — **zero `--file`**, **zero `--repo-dir`**, **zero `--allow-payg`**, and **never**
  pass the caller's `--out-md` directly to `dispatch_ai.py`.
- **Runtime `tool_calls` assertion:** Check `tool_calls` on every entry of `attempts[]` and on the
  top-level envelope. If **any** attempt reports `tool_calls != 0`, discard output, warn on stderr,
  and exit `3` (takes precedence over exit `1`).

### 2.3 Secret, Denyword & Heuristic Leak Scanner (Post-Strip Input & Output)

The scanner runs on **post-strip** text (after Unicode stripping in Section 2.4) in **two places**:
(a) the assembled PR bundle before writing `--prompt-file`, and (b) **every string field** of
rendered Zone B output and `--out-json` (including `summary`, `prose_fallback`, provenance strings,
top-level `error`, and `attempts[].error`; plus `findings[]` in Phase 2).

**Exit-code precedence:** Any high-confidence secret, denyword, heuristic violation, or
`tool_calls != 0` exits **`3`**, taking precedence over non-`ok` dispatch exit **`1`**.

1. **High-confidence secret patterns (non-bypassable — exit `3`):**
   - Anchored token prefixes (avoids matching kebab-case like `task-management-system-config` or
     `disk-usage-monitoring-service`):
     - GitHub: `(?<![A-Za-z0-9_-])(?:ghp_[A-Za-z0-9]{36}|gh[ousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{22,})`
     - AWS: `(?<![A-Za-z0-9_-])(?:AKIA|ASIA)[0-9A-Z]{16}(?![A-Za-z0-9_-])`
     - OpenAI / Stripe / Slack / npm / HF / PyPI / Google / xAI:
       `(?<![A-Za-z0-9_-])(?:sk-(?:proj-)?[A-Za-z0-9_-]{20,}|sk_(?:live|test)_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|npm_[A-Za-z0-9]{36}|hf_[A-Za-z0-9]{20,}|pypi-[A-Za-z0-9_-]{20,}|AIza[A-Za-z0-9_-]{35}|xai-[A-Za-z0-9_-]{20,})`
   - Private key headers: `-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----`
   - Bearer / JWT / URL userinfo:
     - `Authorization\s*:\s*Bearer\s+[A-Za-z0-9._~+/=-]{16,}` (case-insensitive)
     - `\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b`
     - `https?://[^/\s:@]+:[^/\s@]+@`
   - Deterministic inline credential assignment (supports quoted keys, hyphenated keys like
     `api-key`, `client_secret`, `token`, and symbol characters inside values):
     - Case-insensitive:
       `(?:password|passwd|pwd|secret|client[_-]secret|api[_-]?key|access[_-]token|auth[_-]token|private[_-]key|token)["']?\s*[:=]\s*(?:"([^"\r\n]+)"|'([^'\r\n]+)'|([^\s,;'"`]+))`
     - Triggers when length >= `16` and Shannon entropy >= `3.5` bits/char.
     - Excludes only exact whole-value placeholders: `^<[^>]+>$`, exact lowercased set
       `{"changeme", "example", "dummy", "placeholder", "sample", "your_token_here", "replace_me"}`,
       or single repeated-character runs.
2. **Custom denywords (fail closed by default — exit `2` if missing unless `--no-denywords`):**
   - Auto-discovers repo-root `leak_words.txt` (walking up to `.git`) plus any explicit
     `--deny-words <path>` (exit `2` if missing). Logs active denyword count on stderr (never terms).
   - If zero denyword files are found/loaded, fail closed with exit `2` unless `--no-denywords` is
     explicitly passed.
   - Matches `scripts/leak_check.py`'s `parse_terms` / `compile_term` semantics (`substr:` prefix
     and alphanumeric word-boundary rules). Non-bypassable on hits.
3. **Heuristic leak patterns (fail closed — exit `3`, separately scoped overrides):**
   - `home_path`: `C:\Users\<user>`, `/Users/<user>`, `/home/<user>` excluding generic
     placeholders (`ALLOWED_HOME_USERS`).
   - `email`: email addresses outside `example.com`, `contoso.com`, `users.noreply.github.com`,
     and excluding GitHub SSH remote user (`git@<host>`).
   - `ipv4`: global IPv4 addresses outside RFC 5737 (`192.0.2.0/24`, `198.51.100.0/24`,
     `203.0.113.0/24`), RFC 1918, loopback, and common 4-part software version contexts
     (e.g., `version = "<major>.<minor>.<patch>.<build>"`).
   - `ipv6`: global IPv6 literals outside `2001:db8::/32`, `::1`, `fe80::/10`, `fc00::/7`.
   - `uuid`: standard 8-4-4-4-12 UUID/GUID literals.
   - Zone C input overrides: `--allow-heuristic-rules <csv>`.
   - Zone B output overrides: `--allow-output-heuristic-rules <csv>` (separate opt-in).
4. **Redacted quarantine copy on post-spend output-scan hit:**
   - Never print raw secret/denyword matches on stderr.
   - When Zone B output triggers a secret/denyword/heuristic hit after inference has already run,
     replace matched spans with `[REDACTED:<rule>]`, write the redacted quarantine text to a
     user-private directory (`0o700` dir / `0o600` file on POSIX, outside `TemporaryDirectory`), print
     its path and meter totals to stderr, and exit `3`.

### 2.4 Prompt-Injection Containment (Unicode Strip, Delimiters & CommonMark Sanitizer)

**Unicode invisible-character stripping (runs FIRST on Zone C input & Zone B output, BEFORE
scanning):**
- Strip Unicode categories `Cf` (format, incl. `U+200B–200D`, `U+2060`, `U+FEFF`, `U+00AD`, bidi
  overrides/isolates `U+202A–U+202E`, `U+2066–U+2069`), `Cc` (control, incl. ASCII `0x00–0x1F`,
  `0x7F`, and C1 `U+0080–U+009F`, preserving `\n` and `\t` in multiline blocks and replacing
  `\r`/`\n` with spaces in single-line fields), `Co` (private use), line/paragraph separators
  `U+2028`/`U+2029`, and Unicode Tags block `U+E0000–U+E007F` (blocks ASCII smuggling).

**Input wrapping:**
- Generate a fresh 16-hex nonce via `secrets.token_hex(8)`; regenerate on collision.
- Wrap all untrusted PR fields — title, body, branch names, commit subjects, **manifest** (built from
  diff headers), and diff hunks — inside `<<<UNTRUSTED_PR_DATA_<16-hex>>>>` ...
  `<<</UNTRUSTED_PR_DATA_<16-hex>>>>`.
- Task instructions sit strictly **outside** the boundary tags.

**Output sanitization (CommonMark-aware, strict pass order, force-closing open fences/spans):**
- Track fenced blocks (3+ backticks or `~~~`, matching length) and arbitrary-length inline backtick
  spans.
- Outside code fences/spans, run in **exact order**:
  1. **HTML tags & comments:** Strip/escape all raw HTML tags (`<...>`) and HTML comments
     (`<!-- ... -->`, including unclosed `<!--` to EOF).
  2. **URI scheme allowlist (inline & reference definitions):** Normalize destinations (HTML-entity
     decode, strip whitespace/controls, lowercase, strip `<>`); allow only `https:`, `http:`, and
     `mailto:` on inline links and `[ref]: url` link definitions (strip disallowed destinations,
     leaving plain text).
  3. **Image embeds:** Rewrite inline `![alt](url)`, full ref `![alt][ref]`, collapsed `![ref][]`,
     shortcut `![ref]`, and `[ref]: url` image definitions to `[image omitted: <sanitized-alt>]`.
  4. **ChatOps slash commands:** Wrap `/<cmd>` after optional leading whitespace, `>`, or list
     markers (`-`, `*`, `+`, `<n>.`) in backticks (e.g., `` `/merge` ``).
  5. **`@mentions`:** Wrap `@user` and `@org/team` mentions in backticks (`` `@user` ``).
- **Force-close unclosed fences/spans** before appending the provenance footer or marker so
  nothing can trap the footer inside an attacker-opened code block.
- Sanitize **all** terminal-printed strings (backend, model, `gh` / `dispatch_ai.py` stderr) to
  strip ANSI/control sequences.
- Escape `findings[].path`, manifest filenames, and provenance fields inside code spans using a
  backtick run strictly longer than any embedded backtick run.
- Enforce Decision 0017: never execute commands, open links, add dependencies, or modify accounts
  based on reviewer output.

---

## 3. CLI Contract (`review_pr.py`)

```text
python3 skills/external-ai-router/scripts/review_pr.py <pr> [options]
```

### Strict Input Validation (Exit `2` on Failure)

- `owner`: `^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$`
- `repo`: `^[A-Za-z0-9._-]{1,100}$` and not in `{".", ".."}`
- `num` / `comment_id`: positive base-10 integer (`isinstance(v, int) and not isinstance(v, bool) and v > 0`)
- PR URL: exact `https://github.com/<owner>/<repo>/pull/<num>` (no query/fragment/extra segments)
- `--model`: `^[A-Za-z0-9._:/-]+$` (no leading `-`, prevents argv / `.cmd` shim injection); requires
  explicit `--backend`
- `--path`: non-empty, no leading `-`, no null bytes
- Numeric bounds: `--timeout > 0`, `--max-bundle-bytes > fixed_caps + overhead` (exit `2` if
  remaining diff budget `<= 0`)

### CLI Arguments & Defaults

| Argument | Default | Description |
|---|---|---|
| `pr` (positional) | required | PR number (with `--repo` or inferred via `gh`) or exact `https://github.com/<owner>/<repo>/pull/<n>` URL |
| `--repo <owner>/<repo>` | inferred from URL / `gh` | Explicit repo override; must match URL repo if both supplied |
| `--backend {auto,copilot,opencode,claude,grok}` | `auto` | Passed to `dispatch_ai.py --lane red-team` |
| `--model <id>` | `None` | Optional model override (validated; requires explicit `--backend`) |
| `--timeout <sec>` | `180` | Per-attempt timeout (`> 0`) |
| `--deny-words <path>` | `None` | Additional denyword file (repo-root `leak_words.txt` auto-discovered) |
| `--no-denywords` | `false` | Explicit opt-out when no denyword file exists (fails closed exit `2` otherwise) |
| `--allow-heuristic-rules <csv>` | `""` | Zone C input-only override: subset of `home_path,email,ipv4,ipv6,uuid` |
| `--allow-output-heuristic-rules <csv>` | `""` | Zone B output-only override: subset of `home_path,email,ipv4,ipv6,uuid` |
| `--include-lockfiles` | `false` | Include lockfiles normally excluded (binary patches stay header-only) |
| `--path <glob>` | repeatable | Restrict included diff files to matching repo-relative POSIX glob(s) |
| `--max-bundle-bytes <n>` | `48000` | Total assembled bundle byte cap (default `48000` pending `100 KB` benchmark) |
| `--truncate` | `false` | Drop largest whole-file diffs first until within budget (sets `partial_coverage`) |
| `--allow-closed` | `false` | Allow `--post none` preview on `CLOSED`/`MERGED` PRs |
| `--allow-fork-post` | `false` | Explicit opt-in to post reviews/comments on cross-repository (fork) PRs |
| `--post {none,comment,review}` | `none` | `none` (local preview), `comment` (idempotent issue comment), or `review` (`COMMENT`-only) |
| `--post-from <path>` | `None` | Post a previously previewed `schema_version: 2` `--out-json` report without re-running inference |
| `--yes` | `false` | Skip interactive `[y/N]` prompt (requires `--post-from` and `--post != none`) |
| `--out-md <path>` | `None` | Write sanitized Markdown review output |
| `--out-json <path>` | `None` | Write sanitized, scanned structured JSON report (`schema_version: 2`, `content_sha256`) |

### Exit Codes

| Code | Meaning |
|---|---|
| `0` | Success |
| `1` | Runtime error (`gh` failure, `dispatch_ai.py` non-zero without scan/tool violation, outer timeout) |
| `2` | CLI/config validation error (bad slug/URL/`--model`/`--path`/bounds, missing denywords without `--no-denywords`, invalid `--post-from`/`--yes`/non-TTY combination, temp dir inside git repo) |
| `3` | Security/privacy refusal (non-public repo, `nameWithOwner` mismatch, `CLOSED`/`MERGED`/`locked`, secret/denyword/heuristic hit, `tool_calls != 0`, stale `headRefOid`, visibility flip) — **takes precedence over `1`** |
| `4` | Assembled bundle exceeds `--max-bundle-bytes` without `--truncate`, empty/0-file diff, or `HTTP 406` diff limit |

### Total Bundle Budgeting & Diff-Header Manifest

Component byte caps (`20,992` B fixed max + measured instructions/delimiters overhead):
- `title`: `512` B | `body`: `8192` B | `commits`: `4096` B (max 50) | `manifest`: `8192` B |
  diff: `--max-bundle-bytes` minus above.
- **Manifest built directly from diff headers** (`---`/`+++`/`rename from`/`rename to`/`diff --git`),
  never from `gh pr view --json files` (which caps at 100 entries).
- Excludes default lockfiles (`package-lock.json`, `pnpm-lock.yaml`, `yarn.lock`, `Cargo.lock`,
  `poetry.lock`, `uv.lock`, `composer.lock`, `Gemfile.lock`, `go.sum`), minified/sourcemaps
  (`*.min.js`, `*.min.css`, `*.map`), and binary diffs (header-only summary).
- Rejects empty / 0-included-file diffs (exit `4`).

### User-Private Fallback & Quarantine Directory

Whenever a paid/quota-funded review aborts after inference (output-scan hit, runtime error without
`--out-md`/`--out-json`), write the sanitized (or `[REDACTED:<rule>]` quarantined) output to a
stable user-private directory (e.g., `$XDG_STATE_HOME/external-ai-router/reviews` or
`%LOCALAPPDATA%\external-ai-router\reviews`, `0o700` dir / `0o600` file on POSIX) **outside** the
auto-deleted `TemporaryDirectory`, and print its exact path on stderr.

---

## 4. Envelope Parsing, Unit-Safe Meters & Phase 2 Posting Design

### `dispatch_ai.py` Envelope & Billing Buckets

Read `status`, `backend_used`, `model_used`, `elapsed_s`, `tool_calls`, `attempts[]`, and `text`
from stdout JSON (never trust top-level `cost_or_prem`). Aggregate across **all** `attempts[]`:

| Field | Rule |
|---|---|
| `copilot_requests` | Count of attempts where `backend == "copilot"` or `model.startswith("github-copilot/")` |
| `opencode_go_usage` | Sum of `cost_usd` where `backend == "opencode"` and `model.startswith("opencode-go/")` |
| `subscription_list_usd` | Sum of `cost_usd` where `backend in {"claude", "grok"}` |
| `unmetered_attempts` | Count of attempts with `status in {"timeout", "error", "unavailable"}` or missing usage data (NOT merely `cost_usd == 0.0` on a healthy subscription run) |

### Phase 2 Implementation Details

- **Same-artifact preview-then-post (`--post-from <out-json>`):**
  - Verifies canonical SHA-256 content hash (`content_sha256`) recorded in `schema_version: 2`
    `<out-json>`, re-scans all text fields, re-validates `headRefOid` + `PUBLIC` visibility, and
    posts **without** re-running inference.
  - `--yes` requires `--post-from`. Interactive `[y/N]` prompt prints the **full rendered body and
    every inline comment** before asking `Post to GitHub? [y/N]`.
- **Annotated diff line numbers:** Annotates each diff line shown to the model with `[R<n>]`,
  `[L<n>]`, or `[L<old>|R<new>]` inside the untrusted block so line-number extraction is reliable.
- **Stateful unified diff hunk parser:** Tracks `old_remaining`/`new_remaining` and line counters so
  hunk-body YAML `---`, `++i`, `-- a/...`, and embedded `@@ ` cannot spoof headers; excludes
  renamed-file `LEFT` anchors so they downgrade cleanly to the review body.
- **Manual `?page=N` pagination:** Fetches `issues/<num>/comments?per_page=100&page=N` and
  `pulls/<num>/reviews?per_page=100&page=N` manually up to 10 pages (never `--paginate --slurp`),
  checking `gh --version` (`>= 2.20.0`) before posting.
- **Stable per-user lockfile:** Stored in the user-private state dir using `O_EXCL` with PID +
  `900s` mtime TTL and stale-lock reclaim (Windows `OpenProcess` + POSIX `os.kill(pid, 0)`).
- **Pin `headRefOid` (not moving `baseRefOid`):** Avoids spurious stale exits when unrelated PRs
  merge to `main`.
- **65,536-char GitHub body cap:** Trims body content first, **re-runs sanitization** (force-closing
  open fences/spans), then appends provenance footer + scoped final-line idempotency marker.
- **`PATCH` TOCTOU:** Re-fetches the target comment by validated integer `comment_id` and confirms
  `user.login.lower() == auth_login.lower()` and the final-line marker immediately before `PATCH`.

---

## 5. Quota, Timeout & Process-Cleanup Controls

- **Non-PAYG single-pass chain:** Resolved via `dispatch_ai.load_router_overrides()` (trusted user
  config only, never repo `cwd`). Print the resolved chain on stderr at startup.
- **Deterministic outer timeout:**
  - `slack = max(60, int(0.25 * chain_len * timeout))`
  - `outer_timeout = (chain_len * timeout) + slack`
- **`subprocess.Popen` process-group management:**
  - Spawn `dispatch_ai.py` via `Popen` in its own process group (`CREATE_NEW_PROCESS_GROUP` on
    Windows; `start_new_session=True` on POSIX).
  - Forward `SIGINT`/`SIGTERM` to the child process group (a `start_new_session=True` child does not
    receive terminal Ctrl-C directly).
  - On outer timeout or signal: POSIX sends `SIGTERM`, waits `5s`, then `SIGKILL`; Windows runs
    `taskkill /T /F /PID <pid>`. Follow with a **bounded** second `communicate(timeout=5)` so a
    surviving grandchild holding stdout cannot hang cleanup.
  - Warn on stderr that unmeasured attempts may have occurred before termination.

---

## 6. Validation Spike 1 Results & Remaining Gate

### Completed Read-Only Probes (2026-12-25, `48000` B cap, real public PR diff, `--post none`)

- **`claude/sonnet`:** `exit 0`, `15.74s`, `tool_calls == 0`, `$0.0940` list-price equiv., `schema_version: 2`, `5/5` structured findings anchored to valid diff-hunk coordinates (`0` downgraded).
- **`opencode/github-copilot/gpt-6.3-astra`:** `exit 0`, `16.42s`, `tool_calls == 0`, `1` Copilot premium request, `schema_version: 2`, `4/4` structured findings anchored to valid diff-hunk coordinates (`0` downgraded).
- **`gh` REST contracts verified:** `gh pr view --json` lacks `locked` (fixed via `gh api repos/<owner>/<repo>/pulls/<num>`); paginated `issues/<num>/comments?per_page=100&page=1`, `pulls/<num>/reviews?per_page=100&page=1`, and `gh api user` verified cleanly.

### Remaining Before Raising Default Cap (`48000` -> `100000` B)

1. **`N = 5` public PR diffs at `100 KB` (Windows + POSIX)** across standalone `copilot` CLI and `claude --tools ""` (require `>= 4/5` parse rate and `p95 <= 120s`).
2. **Renamed-file `LEFT` anchors & stale `commit_id` `422` payload** (renamed-file `LEFT` anchors remain downgraded to the review body defensively until verified live).

---

## 7. Offline Verification & Test Plan

`scripts/test_review_pr.py` (Python stdlib `unittest`, zero live network/`gh`/AI calls) covers:
1. Input/slug/`--model`/`--path`/numeric-bound validation & posting-flag guard checks (`--post-from`, `--yes`, non-TTY).
2. Visibility fail-closed gate, `nameWithOwner` mismatch, `CLOSED`/`MERGED`/`locked` + `--allow-closed`,
   and TOCTOU `headRefOid` / visibility flips.
3. Env allowlist (dropping proxies, `NODE_OPTIONS`, `CLAUDE_CODE_USE_FOUNDRY`,
   `ANTHROPIC_CUSTOM_HEADERS`, `GH_*`, `AWS_*`) + `GH_HOST=github.com` pinning.
4. Explicit `cwd=<tmpdir>`, zero `--file`/`--repo-dir`/`--allow-payg`, caller `--out-md` never
   forwarded, `TMP`/`TEMP`/`TMPDIR` redirected.
5. Runtime `tool_calls != 0` enforcement (output discarded, exit `3`).
6. Anchored secret regexes + benign-diff corpus (`task-management-system-config`,
   `disk-usage-monitoring-service`, 4-part version strings, SSH remote syntax) + `sk_live_`/`xoxb-`/`npm_`/
   `hf_`/`pypi-`/JWT/Bearer/userinfo/quoted+hyphenated inline credentials + `leak_words.txt`
   (`substr:` parity) + `--no-denywords` + separate input/output heuristic flags + redacted `0600`
   quarantine copy + exit precedence (`3` over `1`).
7. Unicode `Cf`/`Cc`/`Co` + Tags (`U+E0000–U+E007F`) stripped **before** scanning.
8. Stateful diff splitting (YAML `---`, `++i`, embedded `@@ `), diff-header manifest, noise filter,
   component truncation, `--max-bundle-bytes`, `--truncate` + `partial_coverage`, empty diff exit `4`.
9. CommonMark sanitizer (nested backticks, `~~~`, unclosed fences force-closed before footer,
   `<!---->/merge`, unclosed `<!--`, reference `javascript:` links, URI allowlist, all 5 image
   forms, ChatOps, `@mentions`, `--out-json` full-string sanitization, terminal escape stripping).
10. Outer timeout (`max(60, int(0.25 * chain_len * timeout))`), `Popen` + bounded second
    `communicate(timeout=5)`, and unit-safe billing buckets (`unmetered_attempts`).
11. Offline `dispatch_ai.py` contract test (`build_parser()`, `LANE_CHAINS["red-team"]`,
    `load_router_overrides()`, stdin/file delivery).
