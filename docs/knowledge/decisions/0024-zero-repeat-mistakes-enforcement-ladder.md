---
status: proposed
date: 2026-12-24
decision-makers: [maintainer]
---

# 0024. Enforce operational lessons on a 6-tier Antigravity enforcement ladder

## Context and Problem Statement

Writing operational lessons solely as Markdown prose in `AGENTS.md`, global instruction files, or
topic pages fails to prevent repeat mistakes: instructions compete for context budget, models
drift under long sessions, and unhooked or new threads re-hit solved quoting, tooling, and
verification failures. At the same time, Antigravity's hook runtime imposes strict synchronous
latency limits, camelCase protojson schemas, Windows vs. POSIX execution quirks, and public/private
data-boundary constraints that can break sessions or leak private context if hooks are wired ad
hoc.

How should we turn captured operational lessons into deterministic guardrails across Antigravity
without bloating session context, stalling tool calls, triggering infinite loops, or leaking
private details?

## Decision Drivers

- **Deterministic enforcement over prose reminders:** Route each lesson to the highest
  deterministic tier capable of preventing recurrence before side effects or "done" claims land.
- **Incremental `PreToolUse` `< 50 ms` budget vs. Windows process startup:** Empirically on Windows,
  spawning `py -3` incurs ~181 ms startup overhead (`-S` does not eliminate `py.exe` launcher
  latency) and even direct `python.exe` takes ~57–71 ms median process startup, so total Windows
  subprocess wall-clock latency exceeds `50 ms` and new `PreToolUse` checks must consolidate
  in-process rather than spawning a second hook subprocess.
- **Strict protojson hook contracts & fail-open vs. fail-closed behavior:** Antigravity parses hook
  `stdout` with strict camelCase protojson and fails open on malformed JSON or non-zero exits for
  user/workspace hooks (`SessionStart`, `PreInvocation`, `PostToolUse`, `Stop`, and user/workspace
  `PreToolUse`).
- **Cross-OS parity:** `hooks.json` executes commands via `cmd /c` on Windows (PowerShell 5.1 in
  `run_command`) and `sh -c` on POSIX, with CWD set to the `hooks.json` directory rather than the
  agent's `cwd`, plus `cp1252`, UTF-8 BOM, CRLF, and path-separator differences.
- **Public/private leak boundaries:** Automated friction mining, declarative rules, and session
  context injection must never expose private repo names, raw user prompts, local user home paths,
  or matched secrets/denywords in logs, model context, or `ai-brain` PRs.

## Considered Options

- **Keep prose-only rules and ad hoc manual hooks** — continue appending reminders to global
  instructions and `AGENTS.md`, relying on model recall and occasional one-off hook scripts.
- **Adopt the 4-component, 6-tier enforcement ladder (architecture first)** — specify and validate
  a consolidated enforcement ladder spanning `PreToolUse`, `PostToolUse`, CI checks, `SessionStart`
  / `PreInvocation`, `Stop`, `archive-thread` graduation triage, and an offline `transcript.jsonl`
  friction miner before building production hook code.
- **Rely solely on Tier 3 CI checks** — catch mistakes only on pull requests after wasted agent
  turns and local failures have already occurred.

## Decision Outcome

Chosen option: **"Adopt the 4-component, 6-tier enforcement ladder (architecture first)"**, because
each tier catches failures that lower tiers miss while preserving `< 50 ms` in-process `PreToolUse`
evaluation, strict loop-termination bounds, and explicit public/private isolation. Implementation of
production hook scripts and skill updates remains deferred until the pre-implementation validation
spikes pass and this decision is accepted by the maintainer.

### Architecture Overview: The 6-Tier Ladder & 4 Roadmap Components

1. **Declarative Known-Antipatterns Registry in `PreToolUse` (Tier 1):**
   - Consolidate an in-process stdlib JSON evaluator (`antipatterns.json`, pinned strictly to the
     hook install dir — never the workspace root, loaded with `utf-8-sig`) inside the existing
     `PreToolUse` runner (`< 50 ms` incremental budget, explicit `timeout: 5`, zero extra Windows
     `py -3` / `python.exe` process spawn).
   - Hardcoded security, secret, leak, and protected-path gates (`force_ask` on `hooks.json`,
     `local_antipatterns.json`, baseline `antipatterns.json`, hook `scripts/*.py`, and
     `.agents/hooks.json`, symlink/junction-resolved) execute first, `flush()` + `os._exit(0)` on
     `deny`, and fail-closed on config/parser errors. Declarative Tier 1B antipattern rules execute
     next inside isolated `try/except Exception` (fail-open with visible diagnostic on registry
     parse/lint errors) with precedence `deny > force_ask > ask` and `"allow"` prohibited.
   - Support logical `written_text` expansion (`write_file.Content`, `edit_file.Replacement`,
     `edit_file.Edits[*].Replacement`), canonical whitespace-free JSON stringification
     (`ensure_ascii=False`) for `call_mcp_tool.Arguments`, static ReDoS lint bounds (`<= 512` chars,
     no backreferences, lookbehinds, nested quantifiers, or chained `.*.*`), benchmark gates covering
     both `"a" * 10_000 + "!"` and rule-shaped near-miss inputs, and Tier 1B-only scan caps
     (`<= 256 KB` / `<= 8,192` chars/line on `written_text`, `<= 64 KB` on `CommandLine`/`Path`/
     `Arguments`; Tier 1A never skips long lines). Prefer literal/token matchers over regexes,
     label `run_command` rules advisory, and exclude registry/fixture paths (`**/*antipatterns.json`).
   - Scope `pathGlobs` / `excludePathGlobs` using a stdlib `**` glob-to-regex helper (casefolding
     both paths and patterns on `win32` and `darwin`; failing non-matching on out-of-workspace
     `pathGlobs`; `repoMarkers` boolean-only, never executed/imported). Separate public baseline
     rules from `<gemini_home>/config/local_antipatterns.json` overrides (never inside git repos;
     `repoAllowlist` banned in public baseline files; `.git/config` remotes never used as an offline
     visibility proxy).

2. **Lifecycle Hooks (`PostToolUse`, `SessionStart`, `PreInvocation`, `Stop`) (Tiers 2, 4, 5):**
   - **Cross-OS `hooks.json` invocation:** Ban `~` inside trailing script arguments (`cmd /c` does
     not expand it), `./` executable prefixes under `cmd /c`, unescaped `%` in `cmd /c` strings, and
     executable repo-committed `.agents/hooks.json` without an explicit trust model (default to
     OS-generated local `<gemini_home>/config/hooks.json`). Enforce `sys.version_info >= (3, 11)`,
     guarded UTF-8 `reconfigure()`, `utf-8-sig` reads + `\r\n` -> `\n` normalization on disk and
     args, and shared OS-aware path resolution against `payload["cwd"]`.
   - **`PostToolUse` (Tier 2, `write_file|edit_file`):** Short-circuit to `{}` on `payload["error"]`,
     scratch/artifact paths, JSONC/templates/invalid-fixture files, or files `> 512 KB`. Run only
     fast in-process validators (`ast.parse` for `*.py`, `json.loads` for `*.json`, and a **pinned
     `<gemini_home>` leak checker** — never executing workspace `scripts/leak_check.py`; `uvx`/
     `npx`/network calls banned). Fail open (`{}`) on timeouts, `UnicodeDecodeError`, or `ValueError`
     (null bytes); emit `EDIT APPLIED ON DISK (do not retry Target)` on failure, with strict no-echo
     (`rule <id>, line <N>` only) for leak checks.
   - **`SessionStart` (Tier 4):** Skip UNC/OneDrive cloud-placeholder paths, probe local workspace
     root markers (depth `1–2`) to inject a compact (`<= 400` tokens) dynamic-first runtime brief
     with home-directory prefixes scrubbed. Define the pinned `verification_commands.json` table
     (`utf-8-sig`, anchored `^...$` full-command match rejecting `;`/`&&`/`||`/`|`/`$(` and
     `--help`/`--version`/`--collect-only`/`--dry-run`) shared with `PreToolUse` and `Stop`.
   - **`PreInvocation` (Tier 4):** Consolidate in-process; exit `{}` immediately before any disk
     I/O when `invocationNum != 0` or `lastUserInput` is empty or matches a slash-command regex
     (`^/[a-z][a-z0-9_-]*(?:\s|$)`, keeping POSIX paths like `/opt/app/...`). Scan a `<= 2,000`-char
     window, **default strictly to public-only** (inject `visibility: "private"` entries, stored
     only under `<gemini_home>/config/`, only when every active workspace carries an explicit
     private marker), cap at `<= 2` matches, debounce atomically (`NamedTemporaryFile(delete=False)`
     -> close -> `os.replace` with 3× retry) per `conversationId` in `artifactDirectoryPath/scratch/`,
     and emit strict `PreInvocationHookResult` (`injectSteps` + `terminationBehavior`, never
     `additionalContext`).
   - **`Stop` (Tier 5):** Keep disabled globally until subagent exclusion is verified. Allow stop
     (`{"decision": "allow"}`) unless `terminationReason == "NO_TOOL_CALL"`,
     `not payload.get("continuationActive")`, `payload.get("executionNum", 0) == 0` (proto3 omitted
     defaults), `fullyIdle is True`, conversation is top-level, completed (`status == "DONE"`)
     non-scratch code/config edits occurred after the last `USER_EXPLICIT`, and an anchored
     `verification_commands.json` run did not pass (`status == "DONE"`, explicit `exit_code == 0`,
     and `"Command failed to run:" not in content`) in the bounded `512 KB`–`2 MB` tail scan.

3. **Graduation Triage in `archive-thread` (Tier 6 -> Tiers 1–5):**
   - *(Note: previously named `lessons-learned` at the time of [RED-TEAM.md](../../zero-repeat-mistakes/RED-TEAM.md); folded into `archive-thread` while keeping the same Tier 6 contract.)*
   - Support both lightweight mid-thread candidate capture and full end-of-thread closeout triage,
     assigning each durable takeaway to the highest viable deterministic tier.
   - Allow pruning multi-line global-rule prose **only after** the target Tier 1–4 rule/hook is
     implemented, `enabled: true` in `hooks.json`, unit-tested, **and proven alive via a
     canary-deny/canary-fire test**—while preserving concise 1-line invariants in repo `AGENTS.md`
     unless Tier 3 CI enforces the rule everywhere.

4. **Repeat-Friction Miner over `transcript.jsonl` (Tier 6):**
   - Stdlib-only CLI streaming `transcript.jsonl` line-by-line with raw substring pre-filters
     (`"PLANNER_RESPONSE"`, `"tool_calls"`, `"\"status\":\"ERROR\""`, `"INVALID"`, `"\"exit_code\""`,
     `"Command failed to run:"`, `"USER_EXPLICIT"`, `"tool call denied"`) before `json.loads`.
   - Extracts hook denials, command/tool failures (`exit_code is not None and exit_code != 0`,
     `ERROR`/`INVALID`, or `"Command failed to run:"`, step-order correlated against preceding
     `PLANNER_RESPONSE.tool_calls` because `GENERIC` entries lack `tool_call_id`/`name`), and
     count-only/opt-in user-correction stats. Explicitly flags `"ask"` prompt acceptance/rejection
     tracking as unsupported from `transcript.jsonl` alone (rejected `"ask"` logs
     `status == "CANCELED"` identically to manual cancellations).
   - Uses an **allowlist-first `--json` schema** (tool name, allowlisted executable token, exit
     code, normalized rule ID, counts; no free-text `draft_rule_skeleton` regexes or prompt text)
     plus expanded pre-output scrubbing (Windows/WSL/forward-slash/`~user`/UNC paths, workspace
     folder names, UUIDs, non-allowlisted domains, emails, IPv4s, token prefixes, and local
     denywords).

### Red-Team Mitigations & Reconciled State

An architecture-stage adversarial review ([RED-TEAM.md](../../zero-repeat-mistakes/RED-TEAM.md))
evaluated `36` failure scenarios (`RT-01`–`RT-36`: `24` from Rounds 1–2 plus `12` verified additions
from an independent Round 3 cross-family review via `claude` `sonnet`) across latency, infinite
loops, false positives, cross-OS parity, and leak boundaries. Following reconciliation, **`31`
findings are `Mitigated in Spec`** inside [SPEC.md](../../zero-repeat-mistakes/SPEC.md) (including
Tier 1A/1B crash/timeout isolation, `force_ask` protected hook paths, pinned `<gemini_home>` leak
checker and baseline registry, anchored `verification_commands.json`, proto3 omitted-default `Stop`
guards and `DONE`-only edit counting, `PostToolUse` no-echo leak summaries and JSONC/template
exclusions, `utf-8-sig` config loads, Python `>= 3.11` guard, inverted public-only `PreInvocation`
default, macOS/Windows casefolding, canary-deny pruning liveness, and allowlist-first miner exports).
**`5` findings remain `Residual Risk / Open Gap`**: `RT-01` (Windows subprocess wall-clock floor
~57–71 ms `python.exe` / ~181 ms `py -3`), `RT-06` and `RT-07` (`Stop` protojson/subagent/idle
spikes), `RT-16` (shared `.agents/hooks.json` cross-OS `PATH`-resolved runner/shim spike), and
`RT-22` (local `leak_words.txt` pre-PR hygiene outside public CI).

### Consequences

- **Good, because** operational lessons graduate from passive prose into deterministic,
  low-latency runtime checks with explicit fail-open/fail-closed boundaries.
- **Good, because** red-team mitigations (`RT-01`–`RT-24`) and verified vs. unverified Antigravity
  hook contracts are documented before any hook script or `SKILL.md` change is written.
- **Bad, because** `PreToolUse`, `PostToolUse`, `SessionStart`, `PreInvocation`, and `Stop` remain
  coupled to Antigravity's undocumented internal protojson and `transcript.jsonl` schemas, so runtime
  updates can alter hook behavior without warning.
- **Bad, because** `"ask"` prompt friction cannot be mined from `transcript.jsonl` alone and
  requires optional local-only hook counters if acceptance/rejection metrics are needed later.
- **Neutral, because** this record captures the architecture only (`status: proposed`); repo
  `AGENTS.md` files and CI checks remain unchanged until implementation PRs are approved.

## Confirmation and Validation Spikes Before Implementation

Before writing production hooks or modifying `hooks.json` / `archive-thread`, execute read-only
diagnostic spikes against Antigravity across IDE and CLI surfaces to settle every flagged
unverified assumption:

1. **`SessionStart` spike:** Log exact `stdin` keys (`workspacePaths`, `cwd`, `lastUserInput`) on
   an empty window, multi-root workspace, resumed session, and `invoke_subagent` child turn.
2. **`Stop` spike (`RT-06`, `RT-07`):** Confirm whether `Stop` triggers on `invoke_subagent` /
   `run_workflow` child conversations (and how to exclude them deterministically), verify
   `{"decision": "allow"}` passes strict protojson without errors/warnings, confirm
   `continuationActive` reset semantics across surfaces, and observe `fullyIdle == false` when
   background tasks are active.
3. **`PostToolUse` & `PreInvocation` / `PreToolUse` spikes:** Confirm UI and model-visible
   behavior when `overwriteResult` replaces `write_file`/`edit_file` confirmation vs. emitting `{}`
   on pass or `payload["error"]`; confirm `PreInvocation` `invocationNum == 0` firing and
   `systemMessage` persistence on multi-turn/resumed sessions; and compare `PreToolUse` `ask` vs.
   `force_ask` UX across IDE and CLI surfaces.
4. **Shared `.agents/hooks.json` cross-OS `PATH`-resolved runner spike (`RT-16`):** Confirm
   `PATH`-resolved runner/shim invocation behavior across Windows `cmd /c` and POSIX `sh -c`
   without `./` relative-executable failures.

## More Information

- Technical specification: [Zero Repeat Mistakes Specification](../../zero-repeat-mistakes/SPEC.md)
- Adversarial red-team report: [Adversarial Red-Team Report](../../zero-repeat-mistakes/RED-TEAM.md)
- Topic index: [Agents and Claude Code](../agents/README.md)
- Related capture enforcement precedent: [0011](0011-family-format-enforced-kb-capture.md) and
  [guardrails.md](../../guardrails.md)
