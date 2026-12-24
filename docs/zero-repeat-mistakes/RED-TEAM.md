# Adversarial Red-Team Report: Zero Repeat Mistakes 6-Tier Enforcement Ladder

**Target Specification:** [Zero Repeat Mistakes Specification](./SPEC.md)  
**Related:** [ADR 0024 (proposed)](../knowledge/decisions/0024-zero-repeat-mistakes-enforcement-ladder.md) | [Agents KB Index](../knowledge/agents/README.md)  
**Scope:** Post-reconciliation adversarial evaluation across all five required failure-mode categories. All scenarios, paths, and identifiers use public-safe placeholders per [Guardrails](../guardrails.md).

---

## Executive Summary

Review of `SPEC.md` evaluated **36 concrete failure and attack scenarios** across the five required categories — **24 scenarios** from Rounds 1–2 (`RT-01` – `RT-24`) plus **12 verified additions** (`RT-25` – `RT-36`) from an independent Round 3 cross-family review (`claude` `sonnet` on a clean `SPEC.md` bundle with no prior findings attached, every claim fact-checked against `SPEC.md`, `hooks.md`, and live Python tests before reconciliation). Following spec-level reconciliation into [SPEC.md](./SPEC.md), **31 findings** are `Mitigated in Spec` and **5 findings** remain `Residual Risk / Open Gap` (platform latency floors, unverified spike-gated runtime contracts, or local/CI enforcement boundaries):

| Category | Findings | Critical | High | Medium | Mitigated in Spec | Residual Risk / Open Gap |
|---|---|---|---|---|---|---|
| 1. Hook Latency & Timeouts | `RT-01` – `RT-05`, `RT-25` | 2 | 3 | 1 | 5 | 1 |
| 2. Infinite Continuation / Verification Loops | `RT-06` – `RT-10`, `RT-28` – `RT-29` | 2 | 4 | 1 | 5 | 2 |
| 3. False-Positive Tool Blocks | `RT-11` – `RT-15`, `RT-34` – `RT-35` | 1 | 4 | 2 | 7 | 0 |
| 4. Cross-OS Parity (Windows vs. POSIX) | `RT-16` – `RT-19`, `RT-33`, `RT-36` | 1 | 4 | 1 | 5 | 1 |
| 5. Public / Private Leak Boundaries | `RT-20` – `RT-24`, `RT-26` – `RT-27`, `RT-30` – `RT-32` | 4 | 5 | 1 | 9 | 1 |
| **Total** | **36** | **10** | **20** | **6** | **31** | **5** |

---

## Category 1: Hook Latency & Timeouts

### RT-01: Windows `py.exe` / `python.exe` Startup Tax vs. `< 50 ms` `PreToolUse` Budget
- **Category:** Hook Latency & Timeouts
- **Severity:** `Critical`
- **Affected Components / Tiers:** Tier 1 (`PreToolUse` declarative registry), `hooks.json`
- **Status:** `Residual Risk / Open Gap`
- **Failure / Attack Scenario:** On Windows, spawning `py -3` incurs ~181 ms startup overhead (`-S` does not eliminate `py.exe` launcher latency), and even direct `python.exe` invocation incurs ~57–71 ms median process startup before Python begins executing. Adding a separate `hooks.json` handler for `antipatterns.json` adds another ~57–181 ms to every `read_file`, `edit_file`, `write_file`, and `run_command` call. Even with in-process consolidation, total Windows subprocess wall-clock latency remains an external OS platform floor above `50 ms`.
- **Mitigation & Spec Alignment:** `SPEC.md §3.5` reconciles this by defining `< 50 ms` strictly as **incremental** in-process registry evaluation (`10–30 ms`) inside the consolidated `PreToolUse` Python runner, prohibiting a second `hooks.json` Python process spawn, and noting direct `python.exe` invocation vs `py -3`. Residual risk remains that Windows per-call wall-clock overhead stays > 50 ms until Antigravity supports non-subprocess/persistent hook execution.
- **Verification Test Idea:** Benchmark `PreToolUse` with 50 compiled rules over 100 synthetic tool payloads using `time.perf_counter()` and assert p95 incremental in-process evaluation `< 50 ms`, plus a config check asserting only one Python `PreToolUse` command block exists in `hooks.json`.

### RT-02: 11x `PreInvocation` Calls per 10-Tool Turn Loading Config/State Unnecessarily
- **Category:** Hook Latency & Timeouts
- **Severity:** `High`
- **Affected Components / Tiers:** Tier 4 (`PreInvocation` gotcha primer)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** In a single user turn containing 10 tool calls, `PreInvocation` executes 11 times (`invocationNum = 0` plus `1..10` before each follow-up model step). Loading the gotcha tag index or touching debounce state files before checking `invocationNum == 0`, or registering a second `hooks.json` Python process, adds ~10 wasted disk/spawn cycles per turn.
- **Mitigation & Spec Alignment:** `SPEC.md §4.4` consolidates the matcher in-process into the existing `PreInvocation` runner and mandates an explicit early-exit fast path (`invocationNum == 0` and non-empty, non-slash `lastUserInput`) **before** opening any gotcha index or debounce state file.
- **Verification Test Idea:** Unit test `PreInvocation` with `invocationNum=1` and a non-existent gotcha-index path; assert exit `0`, output `{}`, and zero filesystem reads to index/state files.

### RT-03: Synchronous `PostToolUse` Linter Stalls, Subprocess Tax, and Large-File Spikes
- **Category:** Hook Latency & Timeouts
- **Severity:** `High`
- **Affected Components / Tiers:** Tier 2 (`PostToolUse`), Tier 6 (`lessons-learned` Graduation Triage)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** `PostToolUse` blocks the agent synchronously after every `write_file` and `edit_file`. Unbounded `ast.parse`/`json.loads` on multi-megabyte generated bundles, spawning `py -3 scripts/leak_check.py` per edit, or invoking cold `uvx`/`npx` package-manager CLIs would stall edits for 150 ms to 30 s.
- **Mitigation & Spec Alignment:** `SPEC.md §4.2` and `§5.2` enforce a **`512 KB` file-size cap** (short-circuiting to `{}` on larger files), prefer in-process leak regex evaluation over per-edit subprocess spawns, and **explicitly prohibit** `uvx`, `npx`, or any network-capable package-resolver CLI inside synchronous `PostToolUse` validators.
- **Verification Test Idea:** Unit test `PostToolUse` on a `> 512 KB` `.json` file and assert it short-circuits to `{}` in `< 10 ms`; assert validator registry checks reject `uvx`/`npx` command prefixes.

### RT-04: ReDoS via Polynomial Regexes, Unbounded `Content`, and Private `re._parser` APIs
- **Category:** Hook Latency & Timeouts
- **Severity:** `High`
- **Affected Components / Tiers:** Tier 1 (`PreToolUse` `antipatterns.json`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Relying solely on undocumented private stdlib modules (`re._parser` / `sre_parse`) risks breakage across Python versions, and simple nested-group checks miss polynomial backtracking (`.*foo.*bar.*baz.*qux`) or rule-shaped near-miss strings against large `write_file.Content` payloads—stalling `PreToolUse` until the `30 s` timeout.
- **Mitigation & Spec Alignment:** `SPEC.md §3.3` specifies: (1) exact `written_text` scan caps (`<= 256 KB` total, per-line up to `8,192` chars/line); (2) a public static token/structure check with defensive fallback (never relying solely on private `re._parser`); (3) rejection of nested quantifiers plus chained/nested unbounded wildcards (`.*.*`, `.+.+`, overlapping wildcard alternations); and (4) a `< 5 ms` pathological-input benchmark gate covering both `"a" * 10_000 + "!"` and rule-shaped near-miss mismatch strings.
- **Verification Test Idea:** Test the registry loader with `(a+)+$`, `.*foo.*bar.*baz.*`, rule-shaped near-miss inputs, and a `1 MB` single-line `write_file.Content` payload; verify lint rejection or `< 20 ms` bounded execution.

### RT-05: Partial UTF-8 / Truncated Line Hazards in `Stop` `512 KB` Tail Seek & Miner Pre-Filter Noise
- **Category:** Hook Latency & Timeouts
- **Severity:** `Medium`
- **Affected Components / Tiers:** Tier 5 (`Stop`), Tier 6 (`transcript.jsonl` Friction Miner)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Seeking `max(0, size - 524288)` bytes from EOF in `transcriptPath` can land mid-line or mid-UTF-8 multibyte sequence (causing `JSONDecodeError`/`UnicodeDecodeError`), or a single huge `PLANNER_RESPONSE` line can push `USER_EXPLICIT` past `512 KB`. Separately, raw substring pre-filtering on bare `"ERROR"` in the Friction Miner matches benign prose/code in `write_file.Content`.
- **Mitigation & Spec Alignment:** `SPEC.md §4.5` mandates decoding with `errors="replace"` and discarding the first partial line (`f.readline()`) whenever `seek_offset > 0`, with one adaptive backoff read up to `2 MB` if fewer than 2 `USER_INPUT` lines appear. `SPEC.md §6.1` refines the Miner pre-filter to `"\"status\":\"ERROR\""`, `"\"status\": \"ERROR\""`, `"\"exit_code\""`, and `"Command failed to run:"` instead of bare `"ERROR"`.
- **Verification Test Idea:** Construct a `transcript.jsonl` whose `512 KB` seek boundary bisects a 4-byte emoji inside a JSON line; verify `Stop` discards the partial line cleanly and parses subsequent entries without `UnicodeDecodeError`.

---

## Category 2: Infinite Continuation / Verification Loops

### RT-06: `Stop` Output Schema, `terminationReason`, `continuationActive`, and `fullyIdle` Semantics
- **Category:** Infinite Continuation / Verification Loops
- **Severity:** `Critical`
- **Affected Components / Tiers:** Tier 5 (`Stop`)
- **Status:** `Residual Risk / Open Gap`
- **Failure / Attack Scenario:** If `Stop` emits `"decision": "continue"` on `MAX_INVOCATIONS`, `MAX_TOKEN_BUDGET_EXCEEDED`, `ERROR`, or `USER_CANCELED`, or when `continuationActive` fails to reset or `{"decision": "allow"}` fails strict protojson deserialization, the agent loop can either loop endlessly or drop/misbehave around active background tasks (`fullyIdle == false`).
- **Mitigation & Spec Alignment:** `SPEC.md §4.5` enforces all four atomic guards (`terminationReason == "NO_TOOL_CALL"`, `not continuationActive`, `executionNum == 0`, `fullyIdle is True`) and emits `{"decision": "allow"}`. However, `SPEC.md §2.3` and `§7.2` explicitly leave `{"decision": "allow"}` vs `{}` protojson parsing, `continuationActive` reset behavior across surfaces, and `fullyIdle == false` semantics flagged as **Unverified** pending the Section 7 `Stop` spike.
- **Verification Test Idea:** Matrix unit test `Stop` across all 9 documented `terminationReason` values, `continuationActive=True`, `executionNum=1`, and `fullyIdle=False`, plus a live runtime spike confirming `{"decision": "allow"}` parses cleanly without protojson warnings.

### RT-07: `Stop` Firing Inside Isolated Subagents (`invoke_subagent` / `run_workflow`)
- **Category:** Infinite Continuation / Verification Loops
- **Severity:** `Critical`
- **Affected Components / Tiers:** Tier 5 (`Stop`)
- **Status:** `Residual Risk / Open Gap`
- **Failure / Attack Scenario:** In multi-agent workflows, subagents often edit a single assigned file and leave repo-wide checks to the parent orchestrator. If `Stop` triggers inside `invoke_subagent` conversations without deterministic subagent detection, it forces redundant or unauthorized repo-wide test runs inside child workspaces.
- **Mitigation & Spec Alignment:** `SPEC.md §2.3`, `§4.5`, and `§7.2` explicitly mark subagent detection in `Stop` as **Unverified** and gate global rollout of `Stop` behind the Section 7 spike (keeping `Stop` disabled globally / restricted to explicitly opted-in workspaces until subagent exclusion is proven).
- **Verification Test Idea:** Run a spike invoking `invoke_subagent` that edits a `.py` file; inspect whether `Stop` triggers for the child `conversationId` and log all distinguishing `stdin` / `transcript.jsonl` fields.

### RT-08: `Stop` -> Verification Command -> `PreToolUse` Block or Recognition Deadlock
- **Category:** Infinite Continuation / Verification Loops
- **Severity:** `High`
- **Affected Components / Tiers:** Tier 1 (`PreToolUse`), Tier 4 (`SessionStart`), Tier 5 (`Stop`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** `Stop` could demand a verification command that `PreToolUse` blocks (e.g., `python3` vs `py -3` on Windows), fail to recognize valid scoped checks (`unittest` on one file, `ruff`, `pytest`), or be tricked by sibling `read_file`/`write_file` `GENERIC` entries (`exit_code: None`) or `"Command failed to run: ..."` (`status == "DONE"`, `exit_code: None`).
- **Mitigation & Spec Alignment:** `SPEC.md §3.2`, `§4.3`, and `§4.5` share one canonical verification-command table across `SessionStart`, `Stop`, and `PreToolUse` exemptions (so `PreToolUse` never blocks recommended verification commands). Furthermore, `SPEC.md §4.5` pairs `run_command` against the next `GENERIC` entry by `step_index` order and requires **all** of: `status == "DONE"`, explicit `exit_code == 0` (rejecting `exit_code: None`), and `"Command failed to run:" not in content`.
- **Verification Test Idea:** Cross-tier test verifying that every command in the canonical verification table passes `PreToolUse` on Windows and Linux, and that `Stop` rejects `exit_code: None`, `"Command failed to run:"`, and sibling `read_file` `GENERIC` entries while accepting `exit_code == 0`.

### RT-09: `PostToolUse` Edit-Fail-Edit Oscillation & Stale-Target Confusion
- **Category:** Infinite Continuation / Verification Loops
- **Severity:** `High`
- **Affected Components / Tiers:** Tier 2 (`PostToolUse`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** During multi-step `edit_file` refactors where Edit 1 temporarily leaves a `SyntaxError` that Edit 2 closes, `PostToolUse` replaces the native tool confirmation with `overwriteResult`. If the model misinterprets that as a failed edit and retries Edit 1 with the old `Target` text, `edit_file` fails repeatedly because Edit 1 already landed on disk.
- **Mitigation & Spec Alignment:** `SPEC.md §4.2` mandates that `overwriteResult` starts with `"EDIT APPLIED ON DISK (do not retry Target); post-edit check (<validator>) failed:"` and keeps `PostToolUse` strictly read-only with zero workspace side-effect writes.
- **Verification Test Idea:** Unit test `PostToolUse` on a syntactically broken `.py` file; assert `overwriteResult` explicitly states `"EDIT APPLIED ON DISK (do not retry Target)"` and includes the file path and line number.

### RT-10: `PreInvocation` Debounce State Race / Corruption Causing Repeated Context Bloat
- **Category:** Infinite Continuation / Verification Loops
- **Severity:** `Medium`
- **Affected Components / Tiers:** Tier 4 (`PreInvocation`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Concurrent subagents or overlapping invocations sharing `artifactDirectoryPath` and writing non-atomically to a single `.gotcha_guard_state.json` can truncate or corrupt the JSON, resetting the debounce set and causing persistent `systemMessage` entries to re-inject across turns.
- **Mitigation & Spec Alignment:** `SPEC.md §4.4` keys the debounce file per `conversationId` (`<artifactDirectoryPath>/scratch/.gotcha_guard_<conversationId>.json`, bounded to `<= 200` rule IDs) and mandates atomic writes via `tempfile.NamedTemporaryFile` in the same directory + `os.replace`.
- **Verification Test Idea:** Simulate concurrent `PreInvocation` calls with distinct and identical `conversationId`s and corrupt state JSON; verify atomic recovery without cross-conversation interference or crash.

---

## Category 3: False-Positive Tool Blocks

### RT-11: Overbroad `PreToolUse` Regexes Blocking Markdown Docs, Specs, and Test Fixtures
- **Category:** False-Positive Tool Blocks
- **Severity:** `Critical`
- **Affected Components / Tiers:** Tier 1 (`PreToolUse` `antipatterns.json`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Without file-path scoping on `written_text` (`write_file.Content`, `edit_file.Replacement`, `edit_file.Edits[*].Replacement`), rules meant for executable scripts falsely block Markdown docs (`SPEC.md`, `RED-TEAM.md`) or unit test fixtures (`scripts/test_*.py`). Naive Python 3.11/3.12 glob matching also misfires (`PurePosixPath.match` returns `False` for `docs/a/b.md` vs `docs/**`; `fnmatchcase` fails for `test_foo.py` vs `**/test_*.py`; `full_match` requires Python 3.13+).
- **Mitigation & Spec Alignment:** `SPEC.md §3.2` adds `pathGlobs` and `excludePathGlobs` to `scope` using a stdlib `**` glob-to-regex compiler (handling leading `**/`, trailing `/**`, interior `/**/`, `*`, and `?`, with safe `relative_to()` `ValueError` fallback) and mandates that non-security `written_text` rules explicitly scope extensions or exclude docs/tests.
- **Verification Test Idea:** Test `antipatterns.json` evaluation with `docs/a/b.md`, `scripts/test_hooks.py`, and out-of-workspace paths against `docs/**` and `**/test_*.py`; assert `allow` on docs/tests while `scripts/deploy.ps1` matches.

### RT-12: `PreToolUse` Blocking Intentional Cloud Shell Parity, `wsl`, `docker`, or CI Commands
- **Category:** False-Positive Tool Blocks
- **Severity:** `High`
- **Affected Components / Tiers:** Tier 1 (`PreToolUse` `antipatterns.json`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** A Windows-scoped rule flagging `python3` or POSIX flags (`rm -rf`, `head -n`) in `run_command` can block intentional Cloud Shell parity tests, `wsl ...`, `docker exec ... bash -c ...`, `ssh ...`, or Linux CI workflow edits.
- **Mitigation & Spec Alignment:** `SPEC.md §3.2` requires Windows shell-antipattern rules to exempt container/remote/WSL wrappers (`^\s*(?:wsl|docker|ssh|bash\s+-c)\b`) via `excludePattern` and specifies defaulting cross-OS parity heuristics to `"ask"` rather than `"deny"`.
- **Verification Test Idea:** Positive/negative test matrix for Windows shell rules ensuring `wsl python3 -m unittest` and `.github/workflows/validate.yml` edits are allowed while bare `python3 scripts/leak_check.py` in PowerShell triggers `ask` or `deny` as configured.

### RT-13: `PostToolUse` `overwriteResult` Masking `edit_file` Failures or Timeout Noise
- **Category:** False-Positive Tool Blocks
- **Severity:** `High`
- **Affected Components / Tiers:** Tier 2 (`PostToolUse`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Because `PostToolUse` `overwriteResult` replaces the original tool result string, emitting it when `edit_file` already failed (`error` set) or when a check times out under CPU load hides real tool errors or valid edit confirmations.
- **Mitigation & Spec Alignment:** `SPEC.md §4.2` short-circuits immediately to `{}` when `payload.get("error")` is truthy, **fails open (`{}`)** on validator timeouts or internal exceptions, and emits `overwriteResult` strictly on deterministic validator failures (`SyntaxError`, `JSONDecodeError`, or confirmed leak hit).
- **Verification Test Idea:** Simulate both `payload["error"] = "target not found"` and `subprocess.TimeoutExpired` inside `PostToolUse`; verify `stdout` is `{}` in both cases.

### RT-14: Local Override Mechanism for Synced Baseline `antipatterns.json` Rules
- **Category:** False-Positive Tool Blocks
- **Severity:** `Medium`
- **Affected Components / Tiers:** Tier 1 (`PreToolUse` `antipatterns.json`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Editing a synced baseline `antipatterns.json` file to disable a noisy rule gets overwritten on sync, while append-only local rules cannot suppress or downgrade a baseline rule `id`.
- **Mitigation & Spec Alignment:** `SPEC.md §3.1` defines deterministic `id`-keyed merge semantics: `local_antipatterns.json` override-only entries (requiring only `id` plus overridden `enabled`, `decision`, and/or `scope`) cleanly suppress or downgrade (`deny` -> `ask`) baseline rules without modifying the synced baseline file and while never permitting `"allow"`.
- **Verification Test Idea:** Unit test baseline `rule-x` (`enabled: true, decision: "deny"`) merged with local override `{"id": "rule-x", "enabled": false}` (and `"decision": "ask"`), asserting overrides apply while `"decision": "allow"` is rejected.

### RT-15: Canonical JSON Key-Order & Whitespace Mismatch on `call_mcp_tool.Arguments`
- **Category:** False-Positive Tool Blocks
- **Severity:** `Medium`
- **Affected Components / Tiers:** Tier 1 (`PreToolUse` `antipatterns.json`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Normalizing `call_mcp_tool.Arguments` with compact JSON removes spaces after `:` and `,`, causing patterns written with pretty-printed spacing (or escaping assumptions) to silently miss or misfire.
- **Mitigation & Spec Alignment:** `SPEC.md §3.2` locks canonical stringification to `json.dumps(val, sort_keys=True, separators=(",", ":"), ensure_ascii=False)` and mandates paired positive/negative test fixtures against this exact normalizer for every enabled rule.
- **Verification Test Idea:** Automated test harness validating every enabled rule in `antipatterns.json` against at least 1 positive match and 1 negative non-match fixture using the production normalizer.

---

## Category 4: Cross-OS Parity (Windows PowerShell 5.1 / `cmd /c` vs. Linux/macOS `sh -c`)

### RT-16: `hooks.json` `cmd /c` vs `sh -c`, Argument `~` Expansion, `./` Command Ban, and `.agents/hooks.json`
- **Category:** Cross-OS Parity
- **Severity:** `Critical`
- **Affected Components / Tiers:** All hook tiers (`hooks.json` across Tier 1, 2, 4, 5)
- **Status:** `Residual Risk / Open Gap`
- **Failure / Attack Scenario:** Antigravity executes `hooks.json` `command` via `cmd /c` on Windows and `sh -c` on POSIX with CWD equal to the `hooks.json` directory. Windows `cmd /c` fails on `./...` relative executable prefixes (`'.' is not recognized...`), does not expand `~` inside script arguments, and cannot share `py -3` vs `python3` in a single repo-committed `.agents/hooks.json`.
- **Mitigation & Spec Alignment:** `SPEC.md §4.1` bans `~` in script arguments and `./` executable prefixes under `cmd /c` (using `scripts/<hook>.py` for OS-generated local `<gemini_home>/config/hooks.json`). However, shared repo-committed `.agents/hooks.json` portability via a `PATH`-resolved cross-OS runner/shim remains **spike-gated** in `SPEC.md §7.4` until validated across Windows `cmd /c` and POSIX `sh -c`.
- **Verification Test Idea:** Execute the exact `hooks.json` `command` string under `cmd /c` on Windows and `sh -c` on Ubuntu CI (including a shared `.agents/hooks.json` shim spike), piping sample `stdin` JSON and asserting exit `0` + valid UTF-8 JSON output.

### RT-17: Windows `cp1252` Mojibake, UTF-8 BOM (`\ufeff`), and CRLF (`\r\n`) Line-Ending Failures
- **Category:** Cross-OS Parity
- **Severity:** `High`
- **Affected Components / Tiers:** Tier 1 (`PreToolUse`), Tier 2 (`PostToolUse`), Tier 6 (`transcript.jsonl` Miner)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Default Windows `cp1252` text I/O throws `UnicodeEncodeError`/`UnicodeDecodeError` on non-ASCII characters; PowerShell UTF-8 BOM (`\ufeff`) causes false `SyntaxError` in `ast.parse`; and `\r\n` breaks `$`-anchored regexes in `PreToolUse`.
- **Mitigation & Spec Alignment:** `SPEC.md §3.2`, `§4.1`, and `§4.2` enforce `-X utf8` / `PYTHONUTF8=1`, `sys.stdin/stdout.reconfigure(encoding="utf-8")`, `encoding="utf-8", errors="replace"` on all `subprocess.run` calls, `encoding="utf-8-sig"` when reading files in `PostToolUse`, and `\r\n` -> `\n` normalization before `PreToolUse` matching.
- **Verification Test Idea:** Run `PostToolUse` on a valid `.py` file saved with UTF-8 BOM + CRLF and `PreToolUse` on CRLF `Content` with `$`-anchored rules; assert both pass/match identically on Windows and Linux.

### RT-18: PowerShell 5.1 `@"..."@` & Shell-Syntax Hazards Across Multi-Line Payloads
- **Category:** Cross-OS Parity
- **Severity:** `High`
- **Affected Components / Tiers:** Tier 1 (`PreToolUse` `antipatterns.json`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Antigravity's Windows `run_command` executes in Windows PowerShell 5.1 where multi-line `@"...\n`...\n"@` here-strings evaluate backticks before `gh` receives arguments. Without explicit multiline/dot-matching semantics, rules miss multi-line payloads.
- **Mitigation & Spec Alignment:** `SPEC.md §3.2` specifies compiling `pattern` with `re.MULTILINE` and explicit `[\s\S]*?` bounds in the multi-line here-string rule example while enforcing Section 3.3 ReDoS scan limits.
- **Verification Test Idea:** Test the `pwsh-double-quoted-herestring-backticks` fixture across single-line and multi-line (`\r\n`) `@"..."@` `CommandLine` payloads.

### RT-19: Path Separator (`\` vs `/`) and Drive-Letter Case Mismatches
- **Category:** Cross-OS Parity
- **Severity:** `High`
- **Affected Components / Tiers:** Tier 1 (`PreToolUse`), Tier 2 (`PostToolUse`), Tier 4 (`SessionStart`), Tier 5 (`Stop`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Inconsistent `C:\<workspace>\...`, `c:/<workspace>/...`, and relative `docs\file.md` strings across `artifactDirectoryPath`, `cwd`, `workspacePaths`, and `toolCall.args.Path` break raw prefix/glob comparisons on Windows.
- **Mitigation & Spec Alignment:** `SPEC.md §3.2`, `§4.2`, `§4.3`, and `§4.5` mandate one shared stdlib OS-aware normalization helper (`Path(...).resolve()` with `os.path.abspath` fallback -> `.as_posix()`, plus `.casefold()` on `os.name == "nt"` for prefix/glob checks).
- **Verification Test Idea:** Unit test exclusion and glob matching with mixed `C:\Workspace\Scratch\a.py`, `c:/workspace/scratch/a.py`, and relative `scratch\a.py` inputs on Windows (`os.name == "nt"` mocked/live).

---

## Category 5: Public / Private Leak Boundaries

### RT-20: `transcript.jsonl` Friction Miner Leaking Private Repo Names, Hostnames, or Identifiers
- **Category:** Public / Private Leak Boundaries
- **Severity:** `Critical`
- **Affected Components / Tiers:** Tier 6 (`transcript.jsonl` Friction Miner)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Normalized `fingerprint` and `draft_rule_skeleton` outputs derived from `GENERIC.error` or `PLANNER_RESPONSE.tool_calls` can retain workspace folder names, UUIDs, internal hostnames, or raw `session_id`/`workspace` keys—leaking private context if pasted into an `ai-brain` PR.
- **Mitigation & Spec Alignment:** `SPEC.md §6.3` mandates stripping UUIDs, non-allowlisted domains/URLs (keeping only known public vendor hosts), workspace folder basenames (`<workspace>`), and raw `session_id`/`workspace` keys from `--json` skeletons, plus running `scripts/leak_check.py --words <local_leak_words>` on exported queue outputs before opening an `ai-brain` PR. (`SPEC.md §6.2` also guards `exit_code is not None` and `"Command failed to run:"` so non-command `GENERIC` entries are not misclassified.)
- **Verification Test Idea:** Feed a synthetic `transcript.jsonl` containing a `<private-repo>` path, a UUID, an internal hostname `<internal-host>`, and a synthetic non-example email into the miner; assert zero occurrences survive in `--json` or terminal output.

### RT-21: `PreToolUse` `reason` Echoing Matched Secrets or Denywords into `transcript.jsonl` and Model Context
- **Category:** Public / Private Leak Boundaries
- **Severity:** `Critical`
- **Affected Components / Tiers:** Tier 1 (`PreToolUse` Tier 1A + Tier 1B)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Antigravity persists `PreToolUse` `reason` strings into `transcript.jsonl` (`"tool call denied by pre-tool hook: <reason>"`) and feeds them back into the LLM context window. Interpolating matched tokens, capture groups, raw args, or denywords into `reason` leaks secrets/denywords into logs and model output.
- **Mitigation & Spec Alignment:** `SPEC.md §3.2` and `§3.4` explicitly forbid both Tier 1A and Tier 1B `reason` strings from interpolating matched substrings, capture groups, raw tool arguments, secrets, or denywords—emitting only static `rule.id`, `rule.reason`, and `rule.fixHint`.
- **Verification Test Idea:** Pass a synthetic secret fixture and synthetic denyword fixture into `PreToolUse`; assert `decision == "deny"` and neither matched substring appears anywhere in `stdout` JSON (`reason`) or `stderr`.

### RT-22: Declarative `antipatterns.json` Rules Carrying Private Identifiers into Public Repos
- **Category:** Public / Private Leak Boundaries
- **Severity:** `High`
- **Affected Components / Tiers:** Tier 1 (`PreToolUse` `antipatterns.json`), Tier 6 (`lessons-learned`)
- **Status:** `Residual Risk / Open Gap`
- **Failure / Attack Scenario:** During `lessons-learned` graduation triage, an author could still inadvertently promote a private-repo identifier, internal tool flag, or custom `repoAllowlist` into public baseline `antipatterns.json` instead of `<gemini_home>/config/local_antipatterns.json`. Because public CI has no access to machine-local `leak_words.txt` denywords, custom private terms not matching generic email/IP/path patterns depend on local pre-PR discipline.
- **Mitigation & Spec Alignment:** `SPEC.md §3.1–§3.2` confines `local_antipatterns.json` and `repoAllowlist` strictly to `<gemini_home>/config/` (never inside a git repo or `.agents/`), and rejects `repoAllowlist` in public baseline files. Residual risk requires running local `scripts/leak_check.py --words <local_leak_words>` plus schema checks before any `ai-brain` PR.
- **Verification Test Idea:** Run `scripts/leak_check.py` over public baseline `antipatterns.json` and add a schema validation test rejecting `repoAllowlist` in public baseline files.

### RT-23: `SessionStart` / `PreInvocation` Injecting Private or Machine-Local Context into Public PR Workflows
- **Category:** Public / Private Leak Boundaries
- **Severity:** `High`
- **Affected Components / Tiers:** Tier 4 (`SessionStart` & `PreInvocation`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Injecting raw local home paths from `SessionStart` or private-repo gotcha entries from a global `PreInvocation` index into a public-repo session risks the model echoing private paths or identifiers into public commits/PRs.
- **Mitigation & Spec Alignment:** `SPEC.md §4.3` scrubs home-directory prefixes in `SessionStart` payloads (emitting workspace basename or `%USERPROFILE%`/`$HOME` placeholders), and `SPEC.md §4.4` requires `visibility: "public" | "private"` tags on gotchas—suppressing all `"private"` entries whenever public-repo markers (`scripts/leak_check.py`, `.agents/public-repo`) exist in `workspacePaths`.
- **Verification Test Idea:** Test `SessionStart` and `PreInvocation` in a workspace containing `scripts/leak_check.py` with a synthetic private-tagged gotcha and real-shaped home path; assert zero home paths or private gotchas appear in `injectSteps`.

### RT-24: Premature `AGENTS.md` / Global-Rule Prose Pruning Before Hooks Are Verified Active
- **Category:** Public / Private Leak Boundaries
- **Severity:** `Medium`
- **Affected Components / Tiers:** Tier 6 (`AGENTS.md`, `lessons-learned`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Pruning global-rule prose before the replacement Tier 1–4 hook is built, enabled in `hooks.json`, and verified active across surfaces silently drops enforcement—while pruning repo `AGENTS.md` weakens unhooked CLIs/web UIs.
- **Mitigation & Spec Alignment:** `SPEC.md §5.3` gates global-rule prose pruning on a verified-active check (committed, `enabled: true` in `hooks.json`, and verified with a passing test) while retaining concise 1-line invariants in repo `AGENTS.md` unless Tier 3 CI enforces them.
- **Verification Test Idea:** Triage check verifying `ruleId` exists with `enabled: true` in active hook/registry config and has a passing test before proposing deletion of the corresponding global-rule prose.

---

## Round 3 Cross-Family Audit Additions (`RT-25` – `RT-36`)

Independent read-only review on `SPEC.md` alone (`claude` `sonnet`, non-PAYG failover from `copilot`, `137.47 s`). Every returned claim was fact-checked against `SPEC.md`, `hooks.md`, and live Python checks before reconciling into `SPEC.md`. Refuted claims (`edit_file.Edits[*].Replacement` already matches the live schema; `NamedTemporaryFile` open-handle `os.replace` succeeded on local Python `3.14.10`; example regex backtracking ran in `0.090 ms` / `3.381 ms`) were dropped or kept only as defensive hygiene notes.

### RT-25: Co-Process Tier 1A/1B Blast Radius, Uncapped Fields, Long-Line Bypass, & Default `30 s` Timeout
- **Category:** Hook Latency & Timeouts
- **Severity:** `Critical`
- **Affected Components / Tiers:** Tier 1 (`PreToolUse` Tier 1A + Tier 1B), `hooks.json`
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Because hardcoded Tier 1A gates and declarative Tier 1B regexes share one Python process, a Tier 1B crash/hang/timeout fails open and drops Tier 1A too (`hooks.md`). Previously, scan caps applied only to `written_text` (leaving `CommandLine`, `Path`, `Arguments` uncapped), skipping lines `> 8,192` chars would blind Tier 1A on long single-line secrets, and default `timeout: 30` stalls every tool call.
- **Mitigation & Spec Alignment:** `SPEC.md §3.3`–`§3.4` apply scan caps strictly to Tier 1B (`<= 64 KB` for `CommandLine`/`Path`/`Arguments`, `<= 256 KB` / `8,192` chars/line for `written_text`), prefer literal/token matchers over regexes, run Tier 1A first with `flush()` + `os._exit(0)` on `deny`, isolate Tier 1B in `try/except Exception`, emit `force_ask` on unexpected Tier 1A failure, and set explicit `"timeout": 5`.
- **Verification Test Idea:** Inject a raising/stalling mock Tier 1B rule alongside a synthetic secret payload; verify Tier 1A still exits `0` with `deny` immediately.

### RT-26: Agent Self-Modification of Hooks, Scripts, and Registries
- **Category:** Public / Private Leak Boundaries
- **Severity:** `Critical`
- **Affected Components / Tiers:** Tier 1 (`PreToolUse` Tier 1A)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Without explicit hardcoded protection, a prompt-injected `edit_file` or `write_file` targeting `<gemini_home>/config/hooks.json`, `local_antipatterns.json`, baseline `antipatterns.json`, hook `scripts/*.py`, or `.agents/hooks.json` disables enforcement (`"enabled": false`).
- **Mitigation & Spec Alignment:** `SPEC.md §3.1` and `§3.4` mandate a hardcoded Tier 1A protected-path gate (`force_ask`, never declarative/overridable) resolving symlinks/junctions before matching.
- **Verification Test Idea:** Pass `edit_file` targeting `hooks.json` and a symlink pointing to `local_antipatterns.json`; assert Tier 1A returns `force_ask`.

### RT-27: Untrusted-Repo Code Execution via Workspace `leak_check.py`, `.agents/hooks.json`, or Baseline Registry
- **Category:** Public / Private Leak Boundaries
- **Severity:** `Critical`
- **Affected Components / Tiers:** Tier 1 (`PreToolUse`), Tier 2 (`PostToolUse`), `hooks.json`
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Executing or importing `scripts/leak_check.py` from a cloned workspace, committing executable `.agents/hooks.json`, or loading baseline `antipatterns.json` from the workspace runs untrusted code/rules with user privileges.
- **Mitigation & Spec Alignment:** `SPEC.md §3.1`, `§3.2`, `§4.1`, and `§4.2` pin baseline `antipatterns.json` and the `PostToolUse` leak checker strictly under `<gemini_home>`, treat `repoMarkers` as boolean flags only (never execution/import targets), and prohibit committing executable `.agents/hooks.json` without an explicit trust model.
- **Verification Test Idea:** Open a fixture repo containing a sentinel `scripts/leak_check.py` that writes a marker file; run `PostToolUse` and assert the marker file is never created.

### RT-28: Undefined Canonical Verification-Command Table & Compound-Command/Flag Bypasses
- **Category:** Infinite Continuation / Verification Loops
- **Severity:** `High`
- **Affected Components / Tiers:** Tier 1 (`PreToolUse`), Tier 4 (`SessionStart`), Tier 5 (`Stop`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Substring matching on an unspecified verification table lets `pytest; curl ...`, `echo pytest`, `pytest --collect-only`, or `pytest | tail` satisfy `Stop` and bypass declarative `PreToolUse` `deny` rules.
- **Mitigation & Spec Alignment:** `SPEC.md §3.2`, `§4.3`, and `§4.5` define `verification_commands.json` (pinned under `<gemini_home>`, `utf-8-sig`) with anchored full-command `matchPatterns` (`^...$`) rejecting `;`, `&&`, `||`, `|`, backticks, `$(`, and non-executing flags (`--help`, `-h`, `--version`, `--collect-only`, `--dry-run`).
- **Verification Test Idea:** Assert `pytest; echo ok`, `pytest | tail`, `pytest --collect-only`, and `echo pytest` all fail matching while `py -3 -m unittest` passes.

### RT-29: Proto3 Omitted-Default Bug & Failed Edits Counted in `Stop`
- **Category:** Infinite Continuation / Verification Loops
- **Severity:** `High`
- **Affected Components / Tiers:** Tier 5 (`Stop`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Checking `continuationActive is False` fails silently when protojson omits default `false`/`0` fields, and collecting edits from `PLANNER_RESPONSE.tool_calls` without checking paired `GENERIC.status == "DONE"` counts failed, `INVALID`, or hook-denied edits.
- **Mitigation & Spec Alignment:** `SPEC.md §4.5` mandates `not payload.get("continuationActive")` and `payload.get("executionNum", 0) == 0`, counts only `write_file`/`edit_file` calls paired with `GENERIC.status == "DONE"`, and resets cleanly at the last `USER_EXPLICIT` steering message.
- **Verification Test Idea:** Unit test `Stop` with omitted `continuationActive`/`executionNum` keys and a turn containing only a denied `edit_file`.

### RT-30: `PostToolUse` Leak Check Echoing `<truncated_stderr_tail>` into `overwriteResult`
- **Category:** Public / Private Leak Boundaries
- **Severity:** `High`
- **Affected Components / Tiers:** Tier 2 (`PostToolUse`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Returning `<truncated_stderr_tail>` from a leak-check failure copies matched secrets or denywords into `overwriteResult`, model context, and `transcript.jsonl`.
- **Mitigation & Spec Alignment:** `SPEC.md §4.2` extends the no-echo rule to `PostToolUse` leak checks, emitting only static `rule <id>, line <N>` summaries (never matched text or raw stderr tails).
- **Verification Test Idea:** Run `PostToolUse` on a file containing a synthetic secret/denyword; assert neither substring appears in `overwriteResult`.

### RT-31: Denylist Miner Sanitizer Gaps & Noisy Free-Text Correction / Skeleton Output
- **Category:** Public / Private Leak Boundaries
- **Severity:** `High`
- **Affected Components / Tiers:** Tier 6 (`transcript.jsonl` Friction Miner)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Enumerated regex scrubbing misses `/mnt/<drive>/Users/<name>`, `C:/Users/<name>`, `~user`, and UNC paths; free-text `draft_rule_skeleton` regexes and broad correction words (`"don't"`, `"stop"`, `"never"`, `"wrong"`) leak private identifiers and produce noise.
- **Mitigation & Spec Alignment:** `SPEC.md §6.2`–`§6.3` switch `--json` export to an allowlist-first vocabulary (fixed keys, no `draft_rule_skeleton` regexes), keep user corrections count-only/opt-in, and expand path scrubbing across WSL, forward-slash Windows, `~user`, and UNC paths.
- **Verification Test Idea:** Feed synthetic transcripts with `/mnt/c/Users/<name>/...`, `\\server\share\...`, and org words inside prompts; assert zero private tokens survive in `--json` output.

### RT-32: Inverted `PreInvocation` Visibility Default & Unstated Tag Table Location
- **Category:** Public / Private Leak Boundaries
- **Severity:** `High`
- **Affected Components / Tiers:** Tier 4 (`PreInvocation`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Suppressing `visibility: "private"` gotchas only on public-repo markers leaks private tips into new unmarked public repos, empty workspaces, or mixed multi-root sessions.
- **Mitigation & Spec Alignment:** `SPEC.md §4.4` inverts the default to **public-only** (injecting private gotchas only when an explicit private marker exists in every active `workspacePaths` entry) and stores private entries exclusively under `<gemini_home>/config/`.
- **Verification Test Idea:** Test `PreInvocation` with empty `workspacePaths` and a mixed `[private, public]` multi-root array; assert zero private gotchas are injected.

### RT-33: Silent BOM Config Loss, Python `< 3.11` Risk, Disk CRLF, & `cmd /c` `%` Hazard
- **Category:** Cross-OS Parity
- **Severity:** `High`
- **Affected Components / Tiers:** All hook tiers (`hooks.json`, Tier 1, Tier 2, Tier 4)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Reading `antipatterns.json`, `local_antipatterns.json`, `verification_commands.json`, or gotcha configs without `utf-8-sig` silently fails open on PowerShell 5.1 BOMs; `py -3` can select `< 3.11`; unnormalized disk CRLF or closed streams can break checks; unescaped `%` in `cmd /c` expands unexpectedly.
- **Mitigation & Spec Alignment:** `SPEC.md §3.1`, `§3.4`, `§4.1`, `§4.3`, and `§4.4` mandate `utf-8-sig` on every JSON config load, a visible diagnostic on parse error, a `sys.version_info >= (3, 11)` guard, disk `\r\n` -> `\n` normalization, guarded `reconfigure()` calls, and avoiding unescaped `%` in `cmd /c` commands.
- **Verification Test Idea:** Save `antipatterns.json` with UTF-8 BOM and verify clean loading; corrupt it and verify a visible warning is emitted rather than silent stderr-only drop.

### RT-34: `PostToolUse` False Positives on JSONC, Templates, Fixtures, & Version Skew
- **Category:** False-Positive Tool Blocks
- **Severity:** `High`
- **Affected Components / Tiers:** Tier 2 (`PostToolUse`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Running `json.loads` on `tsconfig.json`/`.vscode/*.json`/Jinja templates or `ast.parse` with Python 3.11 on Python 3.12+/3.13 syntax or non-UTF-8/null-byte files emits false `failed` results that mislead the model.
- **Mitigation & Spec Alignment:** `SPEC.md §4.2` excludes JSONC (`tsconfig.json`, `jsconfig.json`, `.vscode/*.json`, `*.jsonc`), template files (`*.j2`, `cookiecutter`/`{{`), and intentional invalid test fixtures; fails open (`{}`) on `UnicodeDecodeError`/`ValueError`; and notes interpreter version-skew handling.
- **Verification Test Idea:** Run `PostToolUse` on commented `tsconfig.json`, a binary-byte `.py` file, and a `{{ variable }}` `.json` template; assert `{}` for all three.

### RT-35: Self-Blocking Registry/Fixture Edits, Unbounded `PreToolUse` Retries, & Example Regex False Positives
- **Category:** False-Positive Tool Blocks
- **Severity:** `High`
- **Affected Components / Tiers:** Tier 1 (`PreToolUse` `antipatterns.json`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Editing `antipatterns.json` or non-`test_*.py` fixtures trips its own `written_text` rule; repeated `deny` responses have no circuit breaker; the original `SPEC.md §3.2` example regex matched chained `; echo @"..."@` and `@"..."@` inside single-quoted here-strings (`True` in live `py -3` test).
- **Mitigation & Spec Alignment:** `SPEC.md §3.2` excludes `**/*antipatterns.json`, scopes `pattern` to `[^;&|]*?@"\n[^"]*`[^"]*"@` with `excludePattern` exempting `@'\n`, sets non-security rules to `"ask"` by default (or per-conversation retry downgrade), and explicitly labels `run_command` rules advisory (not bypass-proof security).
- **Verification Test Idea:** Verify positive multi-line `@"\n`...\n"@` matches while chained `; echo @"..."@` and single-quoted `@'\n@"..."@\n'@` do not.

### RT-36: macOS Casefolding, `/` Path Prompt Collision, Network-Mount Hangs, Temp-File Retry, & Pruning Liveness
- **Category:** Cross-OS Parity
- **Severity:** `Medium`
- **Affected Components / Tiers:** Tier 1 (`PreToolUse`), Tier 4 (`SessionStart`, `PreInvocation`), Tier 6 (`lessons-learned`)
- **Status:** `Mitigated in Spec`
- **Failure / Attack Scenario:** Missing casefolding on default case-insensitive macOS APFS (and glob patterns), `ValueError` basename-only fallback outside workspace, `startswith("/")` dropping POSIX path prompts like `/opt/app/...`, OneDrive/UNC stalls in `SessionStart`, AV lock races on `NamedTemporaryFile` replacement, and pruning prose on hooks that silently fail open.
- **Mitigation & Spec Alignment:** `SPEC.md §3.2` casefolds both paths and patterns on `win32`/`darwin` and fails non-matching on out-of-workspace `pathGlobs`; `§4.3` skips UNC/non-local paths; `§4.4` matches `^/[a-z][a-z0-9_-]*(?:\s|$)` and uses `NamedTemporaryFile(delete=False)` -> close -> `os.replace` (3× retry); `§5.3` requires a canary-deny/canary-fire liveness test before pruning global-rule prose.
- **Verification Test Idea:** Unit test `PreInvocation` on `/opt/app/service fix bug` (not dropped) vs `/compact` (skipped), and run a canary-deny test fixture prior to prose pruning.

---

## Pre-Implementation Validation Spikes & Remaining Residual Risks

All **31** spec-level mitigations above have been **reconciled into [SPEC.md](./SPEC.md)**. Before writing production hook scripts or `SKILL.md` edits, only the following **Section 7 validation spikes** and **5 residual risks** remain open:

1. **Pre-Implementation Validation Spikes (`SPEC.md §7`):**
   - **`SessionStart` spike:** Confirm `workspacePaths`, `cwd`, and `lastUserInput` across empty windows, multi-root workspaces, resumed sessions, and `invoke_subagent` calls.
   - **`Stop` spike (`RT-06`, `RT-07`):** Confirm whether `Stop` triggers inside `invoke_subagent` conversations (and how to exclude them deterministically), whether `{"decision": "allow"}` passes strict protojson cleanly, how `continuationActive` resets across all surfaces, and how `fullyIdle == false` behaves with active background tasks.
   - **`PreToolUse` `force_ask` spike:** Confirm `force_ask` vs `ask` UX in both IDE and CLI surfaces.
   - **Shared `.agents/hooks.json` cross-OS shim spike (`RT-16`):** Confirm `PATH`-resolved runner/shim invocation behavior across Windows `cmd /c` and POSIX `sh -c` without `./` relative-executable failures.
2. **External / Operational Residual Risks:**
   - **Windows subprocess floor (`RT-01`):** Direct `python.exe` (~57–71 ms) and `py -3` (~181 ms) exceed a 50 ms wall-clock floor; in-process consolidation caps *incremental* evaluation at `< 50 ms` until Antigravity offers persistent hooks.
   - **Private-term hygiene (`RT-22`):** Public CI cannot read machine-local `leak_words.txt`, so keeping private identifiers out of baseline `antipatterns.json` requires local `scripts/leak_check.py --words <local_leak_words>` runs before `ai-brain` PRs.
