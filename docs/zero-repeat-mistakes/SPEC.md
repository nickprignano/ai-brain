# Zero Repeat Mistakes: 6-Tier Enforcement Ladder Specification

**Status:** draft spec, not built (architecture-only; zero production hook or skill code implemented).  
**Related:** [Adversarial Red-Team Report](./RED-TEAM.md) | [ADR 0024 (proposed)](../knowledge/decisions/0024-zero-repeat-mistakes-enforcement-ladder.md) | [Agents KB Index](../knowledge/agents/README.md)

---

## 0. The Short Answer & Goals

"Discover once -> benefit everywhere forever" shifts operational lessons out of passive Markdown prose and onto the highest deterministic tier capable of preventing recurrence automatically.

**Goals.**
- Specify all four missing components of the 6-tier Antigravity enforcement ladder before writing production hook or skill code:
  1. A declarative known-antipatterns registry evaluated inside `PreToolUse`.
  2. Currently unused lifecycle hooks (`PostToolUse`, `SessionStart`, `PreInvocation`, `Stop`) wired cleanly across Windows and POSIX.
  3. A Graduation Triage workflow inside `lessons-learned` that promotes rules up the ladder and prunes redundant prose.
  4. An offline, stdlib-only repeat-friction miner over `transcript.jsonl` feeding a sanitized promotion queue.
- Ground every hook event, `stdin` field, `stdout` schema, and `transcript.jsonl` structure against verified Antigravity contracts, explicitly flagging unverified or unsupported assumptions.
- Keep all specifications, schemas, and examples public-safe (`AGENTS.md`, `docs/guardrails.md`), using neutral placeholders (`<workspace>`, `<private-repo>`, `<gemini_home>`, `%USERPROFILE%`, `$HOME`).

**Non-goals.**
- No production hook scripts, `hooks.json` edits, or `SKILL.md` edits are part of this specification phase.
- No external Python dependencies (`pip` packages) or network calls inside synchronous hooks; everything in the runtime hook path uses Python 3.11+ standard library only.
- No silent weakening of hardcoded security/leak gates by declarative rules.

---

## 1. The 6-Tier Enforcement Ladder

Each operational lesson is routed to the highest deterministic tier that can catch or prevent the mistake cheaply without false positives:

| Tier | Mechanism | Execution Model | Role in the Ladder | What Belongs Here |
|---|---|---|---|---|
| **1** | `PreToolUse` | Synchronous pre-execution gate (`deny` / `force_ask` / `ask` / `overwrite`) | Prevent bad tool calls before disk/shell/network side effects happen | Hardcoded secret/leak/protected-file gates, MCP-first routing, declarative `antipatterns.json` rules |
| **2** | `PostToolUse` | Synchronous post-edit check (`write_file\|edit_file`) | Catch syntax errors and leaks milliseconds after an edit | In-process `ast.parse` (`*.py`), `json.loads` (`*.json`), scoped single-file leak checks |
| **3** | CI & Repo Checks | Repo-local & GitHub Actions checks | Catch issues introduced outside hooked sessions or via web/unhooked CLIs | `leak_check.py`, `gitleaks`, `unittest`, workflow & schema linters |
| **4** | `SessionStart` & `PreInvocation` | Turn/session context injection (`systemMessage`) | Prime the model with dynamic runtime facts and task-specific gotchas before acting | Workspace stack/verify brief (`SessionStart`), debounced keyword/tag gotcha reminders (`PreInvocation` at `invocationNum == 0`) |
| **5** | `Stop` | Turn-completion done-gate (`continue` / `allow`) | Prevent "done" claims when modified repos skipped their proving check | Correlating turn file edits against repo verification runs in `transcript.jsonl` |
| **6** | `AGENTS.md` / `lessons-learned` / Friction Miner | Human/agent prose, triage workflow, & offline miner | Capture non-mechanical invariants, graduate repeated friction up Tiers 1–5, and prune redundant prose | Compact 1-line repo invariants (`<= 200` lines), mid-thread & closeout triage, ranked `transcript.jsonl` clusters |

---

## 2. Verified vs. Unverified/Unsupported Antigravity Hook & Transcript Contract Matrix

All contracts below are grounded against Antigravity customization documentation (`hooks.md`, `plugins.md`, `rules.md`, `json_configs.md`), local `hooks.json` behavior, reference Python hooks, and observed `transcript.jsonl` files. Items marked **Unverified** or **Unsupported** MUST NOT be assumed safe without the validation spikes in Section 7.

### 2.1 Configuration & Runtime Execution Model (Verified)

- **Config Locations:**
  - Global user config: `<gemini_home>/config/hooks.json`
  - Workspace config: `.agents/hooks.json`
  - Native plugin config: `<plugin_dir>/hooks.json` (must sit at the plugin root, not `hooks/hooks.json`).
- **Merging & Disabling:** Top-level keys are named hook blocks; `"enabled": false` disables all handlers in that block. Multiple named blocks registered for the same event merge and execute **sequentially**.
- **Handler Schema:**
  - `type` (optional, default `"command"`): **Only `"command"` is supported** (HTTP, prompt-based, and async hooks are unsupported).
  - `command` (required): Executed via `sh -c` on Unix/macOS and `cmd /c` on Windows. `~` expands to the user home directory. The spawned process working directory is the directory containing `hooks.json` (**not** the agent's `cwd`).
  - `timeout` (optional int seconds, default `30`).
- **Synchronous Blocking:** All hooks run synchronously and block the agent loop until exit.
- **Protojson Strictness & Fail-Open vs. Fail-Closed:**
  - All JSON keys use **camelCase** (`protojson`).
  - `stdout` is parsed strictly with protojson; unrecognized keys or malformed JSON cause deserialization failure.
  - User and workspace hooks (`SessionStart`, `PreInvocation`, `PostInvocation`, `PostToolUse`, `Stop`, and user/workspace `PreToolUse`) log the error and **fail open** on non-zero exit, missing binary, timeout, or invalid JSON.
  - User/workspace `PreToolUse` still honors a valid `"decision"` (`"allow"`, `"deny"`, `"ask"`, `"force_ask"`) even when unknown keys are present. Organization-required `PreToolUse`, sandbox refusals, and MCP/SDK policy hooks fail **closed**.
  - To block a tool call in `PreToolUse`, the hook MUST exit `0` and emit `{"decision": "deny", "reason": "..."}` on `stdout`.

### 2.2 Common `stdin` Metadata (Verified)

Every hook invocation receives a JSON payload on `stdin` containing:
- `conversationId` (string)
- `workspacePaths` (array of strings)
- `transcriptPath` (string — product-specific directory under `antigravity/`, `antigravity-cli/`, or `antigravity-ide/`)
- `artifactDirectoryPath` (string)
- `modelName` (string)
- `lastUserInput` (string)
- `hookEventName` (string)
- `cwd` (string — agent's active working directory; **may be absent or empty in `SessionStart`**, so callers must treat `cwd` defensively)

### 2.3 Event Contract Matrix

| Event | Config Shape | Verified `stdin` Extras | Verified `stdout` Contract | Verified Constraints & Explicitly Flagged Unverified/Unsupported Assumptions |
|---|---|---|---|---|
| `PreToolUse` | Grouped (`matcher` regex + `hooks`) | `toolCall` (`id`, `name`, `args`), `stepIdx`. Verified native `args` keys: `run_command` (`CommandLine`, `WaitMsBeforeAsync`, `toolSummary`, `IsDaemon`, `NotificationTimeoutSeconds`), `write_file` (`Path`, `Content`, `Overwrite`, `Append`), `edit_file` (`Path`, `Target`, `Replacement`, `Edits`), `read_file` (`Path`), `call_mcp_tool` (`ServerName`, `ToolName`, `Arguments`). | `decision` (`allow` \| `deny` \| `ask` \| `force_ask`), `reason`, `permissionOverrides` (`string[]`), `overwrite` (`object`, shallow top-level merge into `toolCall.args`). | **Verified latency reality:** On Windows, spawning `py -3` incurs ~150 ms process startup overhead before Python begins executing (`-S` does not eliminate `py.exe` launcher latency). A `<50 ms` budget is achievable **in-process** inside a consolidated `PreToolUse` Python runner, **not** by spawning a second `hooks.json` Python process. **Docs quirk:** `hooks.md` prose shows `\|` in matchers, whereas live `hooks.json` uses standard regex alternation `|`. **Unverified:** Exact interactive UX differences between `ask` and `force_ask` across Antigravity surfaces (IDE vs CLI). |
| `PostToolUse` | Grouped (`matcher` + `hooks`) | `toolCall` (`id`, `name`, `args`), `stepIdx`, `error` (string, present when the tool failed). | `{}` or `{"overwriteResult": "<string>"}`. | **Unsupported capability:** `stdin` does **not** include the original tool result string; `overwriteResult` **replaces** (cannot append to) the tool output, and `""` blanks it. Cannot block or revert a completed edit. Runs synchronously after every matched tool call, so slow checks stall every edit. Must inspect `payload.get("error")` first so verification failures never mask an `edit_file` target-mismatch or I/O error. |
| `SessionStart` | Flat (handler list directly) | Common metadata (`workspacePaths`, `conversationId`, `transcriptPath`, `artifactDirectoryPath`, `modelName`). | `{"injectSteps": [{"systemMessage": {"systemMessage": "...", "metadata": {...}}}]}`. | **Unverified assumptions (must validate before rollout):** (1) Exact `workspacePaths` behavior when no workspace is open or in multi-root sessions; (2) Whether `SessionStart` fires on resumed sessions or `invoke_subagent` child conversations; (3) Whether `cwd` and `lastUserInput` are populated or empty at `SessionStart`. |
| `PreInvocation` | Flat (handler list directly) | `invocationNum` (int: `0` at turn start; `1, 2, ...` before follow-up model calls after tool results), `initialNumSteps` (int). | Strict `PreInvocationHookResult`: `{"injectSteps": [...], "terminationBehavior": "" \| "terminate"}`. Supported step objects: `{"systemMessage": {"systemMessage": "...", "metadata": {...}}}`, `{"userMessage": "..."}`, `{"errorMessage": {"userMessage": "..."}}` (`ephemeralMessage` is deprecated). | **Strict protojson schema:** Unknown top-level keys (such as `additionalContext`) fail deserialization and cause the hook to fail open. `metadata.user_markdown` renders UI-only markdown (the model sees only `systemMessage.systemMessage`). Injected `systemMessage` entries persist in the trajectory across turns, requiring both `invocationNum == 0` gating and per-conversation debouncing in `artifactDirectoryPath/scratch/`. |
| `Stop` | Flat (handler list directly) | `executionNum` (int), `terminationReason` (`NO_TOOL_CALL`, `MAX_INVOCATIONS`, `MAX_FORCED_INVOCATIONS`, `MAX_TOKEN_BUDGET_EXCEEDED`, `ERROR`, `USER_CANCELED`, `TERMINAL_STEP_TYPE`, `TERMINAL_CUSTOM_HOOK`, `INJECTED_RESPONSE`), `error`, `fullyIdle` (bool), `continuationActive` (bool: `true` when `executionNum > 0` in the current turn; resets on new user message). | `{"decision": "continue" \| "<other>", "reason": "..."}` (`decision` is marked required; `"continue"` blocks stop and re-enters the model loop; any other value allows stop). | **Unverified assumptions (must validate before rollout):** (1) Whether `Stop` triggers for subagent conversations (`invoke_subagent`) in addition to top-level turns; (2) Whether `{}` vs `{"decision": "allow"}` passes strict protojson when allowing stop (`{"decision": "allow"}` is safer because `decision` is documented as required); (3) Exact lifecycle semantics when `fullyIdle == false` (background tasks or timers still active). |

### 2.4 Observed `transcript.jsonl` Schema & Limits (Verified)

Observed across local `<gemini_home>/antigravity/brain/*/.system_generated/logs/transcript.jsonl`:
- **Format:** Line-delimited JSON objects with common keys:
  - `step_index` (int)
  - `source` (`USER_EXPLICIT`, `MODEL`, `SYSTEM`, `SYSTEM_SDK`)
  - `type` (`USER_INPUT`, `PLANNER_RESPONSE`, `GENERIC`, `CHECKPOINT`, `SYSTEM_MESSAGE`, and rare `ERROR_MESSAGE` on malformed model function calls)
  - `status` (`DONE`, `ERROR`, `CANCELED`, `RUNNING`, and `INVALID` on tool-argument schema validation failures)
  - `created_at` (ISO timestamp)
- **Token telemetry (`PLANNER_RESPONSE` / `CHECKPOINT`):** `input_tokens`, `cache_read_tokens`, `output_tokens`, `model`.
- **Tool invocations (`PLANNER_RESPONSE`):** `tool_calls` array of `{"name": str, "args": dict}`. **Important:** `tool_calls` items carry `name` and `args` **without** a `tool_call_id`.
- **Tool outcomes & hook denials (`GENERIC`):**
  - Non-zero command exits: `exit_code` (int != `0`) and `content` (`"Command exited with code N..."`).
  - Tool/hook errors: `status == "ERROR"` and `error` string (e.g., `"tool call denied by pre-tool hook: <reason>"`).
  - User-canceled / rejected prompts: `status == "CANCELED"`, `content: "...Step was canceled"`, and **no `error` string**.
  - **Important:** `GENERIC` entries carry **no `tool_call_id` or `name` field**, requiring step-ordering correlation against preceding `PLANNER_RESPONSE.tool_calls`.
- **Unsupported `"ask"` tracking in `transcript.jsonl`:** Rejected `"ask"` / `"force_ask"` prompts record `status == "CANCELED"` identically to manual user cancellations, and approved `"ask"` prompts leave no hook marker in `transcript.jsonl`. Tracking `"ask"` acceptance/rejection rates is **unsupported** from `transcript.jsonl` alone.
- **User inputs (`USER_INPUT`):** `source == "USER_EXPLICIT"`, `content` (string).
- **Performance constraint:** Calling `json.loads` on every line across hundreds of historical transcripts stalls (~95 s); streaming line-by-line with raw substring pre-filters before `json.loads` reduces full-corpus scans to a few seconds.

---

## 3. Component 1: Declarative Known-Antipatterns Registry in `PreToolUse`

### 3.1 Storage, Public/Local Separation, & Override Merging

The registry uses a single stdlib-parsed JSON file (`antipatterns.json`, parsed with Python 3.11+ `json` — zero external YAML or schema libraries) loaded in-process by the consolidated `PreToolUse` runner:
- **Public-safe baseline rules** (e.g., cross-shell quoting bugs, `py -3` vs `python3` gotchas, unsafe flag patterns) are documented as examples in `nickprignano/ai-brain`. At runtime, the baseline `antipatterns.json` MUST be loaded strictly from the **hook's own install directory** under `<gemini_home>` — never from the active workspace root — so an untrusted repo cannot supply deny-everything, ReDoS, or `enabled: false` rules.
- **Machine-local / private rules & overrides (`local_antipatterns.json`):** MUST reside strictly under `<gemini_home>/config/` (never inside any git repository or `.agents/`). Both `antipatterns.json` and `local_antipatterns.json` MUST be loaded with `encoding="utf-8-sig"` so PowerShell 5.1 UTF-8 BOMs never cause silent parse failures. Entries in `local_antipatterns.json` merge deterministically by `id` onto the baseline registry: matching `id`s override baseline `enabled`, `decision` (still capped at `deny`/`force_ask`/`ask`, never `allow`), and `scope` without modifying the synced baseline file. Override-only entries (matching an existing baseline `id`) require only `id` plus the overridden keys (`enabled`, `decision`, and/or `scope`), whereas new local rules MUST supply all required schema fields from §3.2. New local `id`s append cleanly.
- **Self-modification protection:** All hook configuration files, hook scripts, and registry files (`antipatterns.json`, `local_antipatterns.json`) are protected by a hardcoded Tier 1A `force_ask` gate (§3.4).

### 3.2 Rule Schema

Each rule object inside `{"version": 1, "rules": [...]}` contains:

```json
{
  "id": "pwsh-double-quoted-herestring-backticks",
  "enabled": true,
  "tools": ["run_command"],
  "targetFields": ["CommandLine"],
  "pattern": "gh\\s+(?:pr|issue)\\s+(?:create|edit|comment)[^;&|]*?@\"\\n[^\"]*`[^\"]*\"@",
  "excludePattern": "^\\s*(?:wsl|docker|ssh|bash\\s+-c)\\b|@'\\n",
  "scope": {
    "os": ["windows"],
    "repoGlobs": [],
    "repoMarkers": [],
    "pathGlobs": [],
    "excludePathGlobs": ["docs/**", "**/test_*.py", "**/tests/**", "**/*antipatterns.json"]
  },
  "decision": "ask",
  "reason": "Double-quoted PowerShell here-strings evaluate backticks before gh runs.",
  "fixHint": "Use a single-quoted here-string (@' ... '@) or --body-file instead.",
  "sourceLesson": "pwsh-gh-herestring-backticks"
}
```

Field specifications:
- `id` (string, required): Unique kebab-case identifier used in logs, `reason` attribution, and `lessons-learned` traceability.
- `enabled` (bool, default `true`): Per-rule kill switch allowing instant suppression of a noisy rule without deleting it.
- `tools` (non-empty `string[]`, required): Antigravity tool names (`run_command`, `write_file`, `edit_file`, `read_file`, `call_mcp_tool`).
- `targetFields` (non-empty `string[]`, required): Exact `toolCall.args` keys (`CommandLine`, `Path`, `Content`, `Replacement`, `Arguments`) or the logical alias **`written_text`**:
  - `written_text` expands automatically to `write_file.Content`, `edit_file.Replacement`, and every `Replacement` item inside `edit_file.Edits[*]`. Normalize `\r\n` -> `\n` on extracted `written_text` / `CommandLine` strings before regex matching.
  - When a selected field is a structured object/dict (notably `call_mcp_tool.Arguments`), normalize it with deterministic canonical JSON stringification (`json.dumps(val, sort_keys=True, separators=(",", ":"), ensure_ascii=False)` — zero spaces after `:` or `,`) before running regex matching. Every enabled rule MUST pass paired positive/negative test fixtures against this normalizer.
- `pattern` (string, required): Python `re` pattern compiled with `re.MULTILINE` (use explicit `[\s\S]` bounds when matching across newlines, as in the multi-line here-string example above) once per invocation after passing static ReDoS lint checks (Section 3.3).
- `excludePattern` (string | null, optional): Secondary regex; if `excludePattern` matches the extracted field value, the rule does not fire. Windows shell-antipattern rules MUST exempt container/remote/WSL wrappers (`^\s*(?:wsl|docker|ssh|bash\s+-c)\b`) via `excludePattern`, and cross-OS parity heuristics SHOULD default to `"ask"` rather than `"deny"`. **Advisory-only notice:** Declarative `run_command` rules are ergonomics guardrails (evadable via variable splitting, base64, or indirection), **not** bypass-proof security boundaries; real security/leak enforcement belongs on content-scanning Tier 1A gates. **Verification-command exemption:** Baseline `PreToolUse` rules targeting `run_command.CommandLine` MUST exempt **only** commands matching an **anchored full-command pattern** from the canonical verification-command table (`verification_commands.json`, §4.3) — never substring matches — so `Stop` (§4.5) never demands a command that `PreToolUse` blocks without creating a compound-command bypass (`pytest; ...`).
- `scope` (object, optional): Deterministic offline environment filters evaluated using one shared OS-aware path-normalization helper (`Path(...).resolve()` with `os.path.abspath` fallback -> `.as_posix()`, plus `.casefold()` on **both** normalized paths and glob patterns when running on case-insensitive filesystems — Windows `sys.platform == "win32"` and default macOS `sys.platform == "darwin"`):
  - `os`: Subset of `["windows", "linux", "macos"]`.
  - `repoGlobs`: Path globs evaluated against normalized forward-slash `cwd` / target `Path`.
  - `repoMarkers`: Marker files checked via bounded `os.path.exists` at workspace root (e.g., `["scripts/leak_check.py", ".agents/public-repo"]`). **Boolean flag only:** `repoMarkers` MUST **never** be executed or imported as code from the workspace (§4.2). Local `repoAllowlist` entries are permitted **only** inside `<gemini_home>/config/local_antipatterns.json` (rejected if present in public baseline `antipatterns.json`).
  - `pathGlobs` / `excludePathGlobs`: File-path globs evaluated against the normalized target `Path` resolved relative to the active workspace root (falling back to `cwd`). When `Path.relative_to()` raises `ValueError` for paths outside the workspace, fail **non-matching** for `pathGlobs` (do **not** fall back to basename-only matching outside the workspace). **Python 3.11/3.12 glob implementation:** Do **not** rely on `PurePosixPath.match` (which returns `False` for `docs/a/b.md` against `docs/**`), `PurePosixPath.full_match` (requires Python 3.13+), or `fnmatchcase` (which returns `False` for `test_foo.py` against `**/test_*.py`). Instead, compile patterns with a small stdlib `**` glob-to-regex helper that translates leading `**/` to `(?:.+/)?` (zero or more path segments), trailing `/**` to `(?:/.*)?`, interior `/**/` to `/(?:.+/)?`, `*` to `[^/]*`, and `?` to `[^/]`. Non-security `written_text` rules MUST explicitly scope to relevant code/config extensions via `pathGlobs` or exclude documentation, test fixtures, **and registry files** (`**/*antipatterns.json`) via `excludePathGlobs` so rules never self-block edits to the registry or its fixtures. Non-security declarative rules SHOULD default to `"ask"` (or apply a per-conversation circuit breaker downgrading `deny` -> `force_ask` after repeated hits on the same rule) to prevent retry loops.
  - **Explicit prohibition:** `scope` MUST **never** parse `.git/config` remote URLs as an offline proxy for public vs. private repository visibility. Git remotes do not encode repository visibility reliably without a network API call, which violates the `<50 ms` synchronous budget.
- `decision` (enum, required): `"deny"` | `"force_ask"` | `"ask"`. **`"allow"` is prohibited** in the declarative schema so an antipattern rule can never override or weaken hardcoded security gates.
- `reason` (string, required): Static explanation of the failure mode. **Never** interpolate matched substrings, capture groups, raw tool arguments, secrets, or denywords into `reason`.
- `fixHint` (string, required): Single-line actionable replacement appended to `reason` (`"<reason> Fix: <fixHint> [rule: <id>]"`).
- `sourceLesson` (string, required): Lesson slug or ADR reference for auditability.

### 3.3 Static ReDoS Lint Bounds & Scan Caps

Because Python's stdlib `re` module lacks a per-match execution timeout and `PreToolUse` blocks the agent loop synchronously, every `pattern` and `excludePattern` MUST pass static lint checks and bounded scan limits:
1. **Length cap:** Reject patterns exceeding `512` characters.
2. **Unsupported backtracking constructs:** Reject backreferences (`\1`–`\9`, `(?P=...)`) and lookbehinds (`(?<=...)`, `(?<!...)`).
3. **Nested & chained quantifier check:** Use a public static token/regex structure check (never relying solely on undocumented private `re._parser` internals without a defensive fallback) to reject nested quantified groups (e.g., `(a+)+`, `(.*)*`, `(a|aa)+`) as well as chained/nested unbounded dot-star patterns (`.*.*`, `.+.+`, overlapping wildcard alternations).
4. **Pathological-input benchmark gate:** Before activating any new rule in `antipatterns.json`, benchmark it in validation tests (`< 5 ms` execution time per rule) against a pathological-input suite containing both `"a" * 10_000 + "!"` and rule-shaped near-miss mismatch inputs (long strings with spaces, slashes, quotes, and repeated tokens such as `("gh pr create --body " + "\"a/b `c\" " * 500)`).
5. **Exact Tier 1B scan caps (never applied to Tier 1A):** Apply scan caps strictly to declarative **Tier 1B** matching — Tier 1A hardcoded secret/leak gates MUST scan complete payloads and never skip long lines. For Tier 1B: cap `written_text` at `<= 256 KB` total per-line up to `8,192` chars/line, and cap `CommandLine`, `Path`, and canonicalized `Arguments` at `<= 64 KB` so huge generated payloads cannot stall matching.
6. **Matcher simplicity preference:** Baseline `antipatterns.json` rules SHOULD prefer literal substring or token matchers where regex is unnecessary, reserving regexes for maintainer-authored rules that pass the lint and benchmark gates above.

### 3.4 Evaluation Order, Blast-Radius Isolation, & Decision Precedence

1. **Tier 1A — Hardcoded security, secret, leak, and protected-file gates execute FIRST.** These gates remain in Python code and fail **closed** if their configuration or local denyword parser errors. Protected-file gates (`force_ask`, never declarative or overridable) MUST cover `<gemini_home>/config/hooks.json`, `<gemini_home>/config/local_antipatterns.json`, baseline `antipatterns.json`, hook `scripts/*.py`, and `.agents/hooks.json`, resolving symlinks/junctions before matching so an agent cannot silently disable its own enforcement. Neither Tier 1A nor Tier 1B `reason` strings may ever echo matched secrets, raw substrings, or denyword terms.
2. **Tier 1A -> Tier 1B crash/timeout isolation:** On any Tier 1A `deny`, emit JSON, call `sys.stdout.flush()`, and terminate immediately (`os._exit(0)`) before loading Tier 1B. Wrap the entire Tier 1B loader/evaluator in its own `try/except Exception` so a registry bug never crashes or drops Tier 1A. Wrap the runner's outer entry point in a defensive handler that emits `force_ask` on unexpected Tier 1A failures, and set an explicit `"timeout": 5` on `PreToolUse` in `hooks.json` (never the `30 s` default).
3. **Tier 1B — Declarative `antipatterns.json` rules execute NEXT.** If `antipatterns.json` or `local_antipatterns.json` is malformed JSON (e.g., BOM or syntax error) or a rule fails static ReDoS lint, **fail open** for that registry/rule so a syntax typo never bricks the session — AND surface a **visible diagnostic** (once-per-session `ask` notice or stderr + visible warning banner), never silent stderr-only drop.
4. **Precedence across matching registry rules:** **`deny > force_ask > ask`** (never `allow`). The evaluator short-circuits on the first `"deny"` match; otherwise it scans remaining matching rules and returns the highest-severity `"force_ask"` or `"ask"` match.

### 3.5 Execution Budget (`< 50 ms`) & In-Process Consolidation

- **Target:** `< 50 ms` **incremental** in-process `PreToolUse` evaluation time on realistic payloads (typical in-process JSON load + 20–50 precompiled regex matches completes in `10–30 ms`; `< 50 ms` strictly governs incremental in-process registry evaluation inside the Python runner, not total OS subprocess wall-clock time).
- **Architectural mandate:** Consolidate the declarative registry evaluator **in-process** inside the existing `PreToolUse` Python runner. Empirically on Windows, direct `python.exe` invocation takes ~57–71 ms median process startup vs. ~181 ms for `py -3`, so total Windows subprocess wall-clock latency still exceeds `50 ms` even with direct `python.exe`—making avoiding a second Python process spawn essential.
- **Why a second `hooks.json` entry fails:** On Windows, launching a second `py -3` handler adds ~150–180 ms of extra launcher/interpreter startup overhead per tool call before Python begins executing (`-S` does not eliminate `py.exe` launcher latency), immediately blowing the budget.

---

## 4. Component 2: Lifecycle Hooks (`PostToolUse`, `SessionStart`, `PreInvocation`, `Stop`)

### 4.1 Cross-OS `hooks.json` Command Invocation Pattern

Antigravity invokes every `command` string via `cmd /c` on Windows and `sh -c` on Linux/macOS, with the process CWD set to the **directory containing `hooks.json`** (not the agent's `cwd`) and `~` expanded only at the leading executable position:
- **What breaks:**
  - `%USERPROFILE%` expands on Windows `cmd /c` but stays a literal string on POSIX `sh -c`.
  - `$HOME` expands on POSIX `sh -c` but stays a literal string on Windows `cmd /c`.
  - Bare `python3` on Windows often hits the Microsoft Store app-execution alias stub or fails; `py -3` does not exist on Linux/macOS.
  - **`~` inside script arguments:** Windows `cmd /c` does **not** expand `~` in trailing arguments (e.g., `py -3 ~/.gemini/scripts/hook.py` passes literal `~` to Python).
  - **Repo-relative `./` commands under `cmd /c`:** Executing `./scripts/...` directly as a command fails under Windows `cmd /c` (`'.' is not recognized as an internal or external command`). Thus, a shared repo-committed `.agents/hooks.json` cannot portably invoke `./scripts/...` across `cmd /c` and `sh -c` without either a `PATH`-resolved runner or OS-specific hook configuration.
  - Relative script paths resolve against the `hooks.json` directory, whereas relative `toolCall.args.Path` values resolve against `payload["cwd"]`.
- **Recommended cross-OS pattern:**
  - **Ban `~` in `hooks.json` script arguments.** Store scripts relative to the `hooks.json` directory (passed as `scripts/<hook>.py` without a leading `./` executable prefix) or resolve home-relative targets inside Python via `Path.home()`.
  - For local `<gemini_home>/config/hooks.json`, generate OS-specific commands from a shared template (`py -3 -X utf8 scripts/<hook>.py` on Windows; `python3 -X utf8 scripts/<hook>.py` on Linux/macOS). Avoid committing executable `.agents/hooks.json` to shared or untrusted repositories without an explicit opt-in trust model (arbitrary command execution on clone/open); default to OS-generated local `<gemini_home>/config/hooks.json` or a documented opt-in install step. If a trusted internal repo shares `.agents/hooks.json` across OSes, use a `PATH`-resolved cross-OS runner/shim (never `./scripts/...`) with UTF-8 I/O enforced (`-X utf8` / `PYTHONUTF8=1`).
  - **Runtime hygiene:** Enforce `sys.version_info >= (3, 11)` at the top of every hook runner (emitting a visible diagnostic if an older interpreter is selected by `py -3` or `python3`). Guard `sys.stdin/stdout.reconfigure(encoding="utf-8")` against closed/mocked streams (`hasattr(..., "reconfigure")`), pass `encoding="utf-8", errors="replace"` on all `subprocess.run` calls to avoid Windows `cp1252` mojibake, normalize `\r\n` -> `\n` on **disk file reads** as well as tool arguments, and avoid unescaped `%` characters in `hooks.json` `cmd /c` command strings.

### 4.2 `PostToolUse`: Scoped Verification on File Edits

- **Registration:** Grouped hook with `matcher: "write_file|edit_file"` and `timeout: 10`.
- **Short-Circuit Pre-Checks (emit `{}` immediately):**
  1. **Tool error guard:** If `payload.get("error")` is truthy, return `{}` immediately. Never overwrite or mask a failed `edit_file` target-mismatch or disk permission error.
  2. **Relative path resolution:** Extract `toolCall.args.Path`. If relative, resolve it against `payload.get("cwd")` using the shared OS-aware normalization helper (`Path(...).resolve()` with `os.path.abspath` fallback -> `.as_posix()`, plus `.casefold()` on `os.name == "nt"` for prefix/exclusion checks) — never `os.getcwd()`, which points to the `hooks.json` directory. If `cwd` is absent/empty, fail open (`{}`).
  3. **Exclusion & size guard:** Return `{}` if the normalized path lies inside `artifactDirectoryPath`, OS temp/scratch directories, binary/non-validated extensions, JSONC files (`tsconfig.json`, `jsconfig.json`, `.vscode/*.json`, `*.jsonc`), template files (`*.j2`, `cookiecutter` / `{{` placeholders), intentional invalid test fixtures, or if file size exceeds **`512 KB`** (preventing multi-megabyte generated bundles from stalling every edit).
- **Scoped Validators (`<= 5 s` cap per check; zero network calls; `uvx`/`npx` banned; never run workspace code):**
  - `*.py`: **In-process** `ast.parse(source, filename=str(path))` or `compile(source, str(path), "exec", dont_inherit=True)` reading with **`encoding="utf-8-sig"`** and normalizing `\r\n` -> `\n`. Runs in `< 1 ms`, incurs zero subprocess overhead, produces no `__pycache__/*.pyc` side effects, and behaves identically across Windows and POSIX. Treat `UnicodeDecodeError` and `ValueError` (null bytes) as fail-open `{}`. Note interpreter skew: if a project targets a newer Python syntax version than the hook runtime, phrase syntax notices as advisory or skip version-mismatched files.
  - `*.json` (excluding JSONC/templates above): In-process stdlib `json.loads` reading with **`encoding="utf-8-sig"`** (`< 1 ms`), failing open on `UnicodeDecodeError`.
  - Public-repo tracked text files (when the workspace root carries a public-repo marker such as `scripts/leak_check.py` or `.agents/public-repo`): run a **pinned in-process leak checker installed under `<gemini_home>`** on the edited path — **never** execute or `import` `scripts/leak_check.py` from a cloned workspace (markers select behavior only; untrusted repo code must never execute inside hooks). Omit `--require-words` so missing local denyword files do not break validation.
  - **Explicit prohibition:** Synchronous `PostToolUse` validators MUST **never** invoke `uvx`, `npx`, any package-resolver/network-capable CLI, or any script loaded from the active workspace.
- **`stdout` Contract (`overwriteResult`, no-echo rule, & fail-open timeout semantics):**
  - Pass: emit `{}` so the native tool result remains untouched.
  - Timeout, `UnicodeDecodeError`, `ValueError` (null bytes), or internal validator exception: log diagnostic to `stderr` and **fail open (`{}`)**; never emit `overwriteResult` on a timeout.
  - Deterministic validator failure (`SyntaxError`, `JSONDecodeError`, or confirmed leak hit):
    - **No-echo rule for leak checks:** Leak-check hits MUST emit only a static rule/line summary with **zero** matched text or raw stderr tails:
      `{"overwriteResult": "EDIT APPLIED ON DISK (do not retry Target); post-edit check (leak_check) failed: rule <id>, line <N>"}`
    - Syntax failures (`ast.parse`, `json.loads`) may emit the truncated parser message/line:
      `{"overwriteResult": "EDIT APPLIED ON DISK (do not retry Target); post-edit check (<validator>) failed:\n<truncated_error_line>"}`
    The explicit `"EDIT APPLIED ON DISK (do not retry Target)"` prefix prevents edit-fail-edit oscillation when multi-step refactors temporarily leave invalid syntax between edits.

### 4.3 `SessionStart`: Dynamic-First Workspace Stack Brief

- **Registration:** Flat handler with `timeout: 5`.
- **Probing Logic:**
  - Read `workspacePaths` (if empty or missing, return `{}`). Normalize paths using the shared OS-aware path helper.
  - Skip UNC (`\\server\share`) and non-local/OneDrive cloud-placeholder paths that could stall under the `timeout: 5` cap, inspecting local root marker files only (max depth `1–2`, bounded file reads): `AGENTS.md`, `pyproject.toml`, `package.json`, `Cargo.toml`, `*.bicep`, `*.tf`, `.github/workflows/`, `scripts/leak_check.py`.
- **Canonical Verification-Command Table (`verification_commands.json`):**
  - Pinned under the hook install directory (never loaded from the workspace root) and parsed with `encoding="utf-8-sig"`. Shared by `PreToolUse` exemptions (§3.2), `SessionStart`, and `Stop` (§4.5).
  - Schema per entry: `{"id": str, "marker": str, "displayCommand": str, "matchPatterns": [str]}`.
  - Every pattern in `matchPatterns` is **anchored (`^...$`)** to a single full command string and MUST reject shell chaining/piping/subshells (`;`, `&&`, `||`, `|`, backticks, `$(`) as well as non-executing flags (`--help`, `-h`, `--version`, `--collect-only`, `--dry-run`). Substring matching is prohibited.
- **Dynamic-First Payload & Home-Path Scrubbing:**
  - Prioritize **dynamic runtime facts** that `AGENTS.md` cannot know: active OS & shell (`Windows PowerShell 5.1` vs `POSIX sh`), native Python command (`py -3` vs `python3`), and detected workspace verification commands sourced from `verification_commands.json`.
  - **Scrub local home-directory prefixes** before emitting `systemMessage` (emit workspace basename or `%USERPROFILE%`/`$HOME` placeholders, never raw local user home paths).
  - Do **not** duplicate static `AGENTS.md` prose already loaded into context.
  - Emit a single concise `systemMessage` capped at `<= 400` tokens.
- **Explicit Unverified Flags:** Spike-test (1) empty `workspacePaths`, (2) multi-root `workspacePaths`, (3) resumed conversations, and (4) subagent spawns before enabling globally.

### 4.4 `PreInvocation`: Debounced Keyword/Tag Gotcha Priming

- **Registration:** Flat handler, consolidated **in-process** into the existing `PreInvocation` Python runner (avoiding an extra ~150 ms Windows spawn).
- **Strict Cadence & Input Fast-Exit (MUST run BEFORE any disk I/O):**
  1. Parse `stdin` and immediately `print("{}")` + exit `0` unless `payload.get("invocationNum", 0) == 0` AND `lastUserInput` is non-empty and does **not** match a known slash-command invocation (`^/[a-z][a-z0-9_-]*(?:\s|$)` — avoiding dropping legitimate prompts starting with POSIX absolute paths like `/opt/app/...`). Do **not** open the gotcha index or debounce state file on `invocationNum > 0`.
- **Bounded Matching & Public-First Visibility Gate:**
  - Scan only a bounded window of `lastUserInput` (first `1,500` chars + last `500` chars, `<= 2,000` chars total) so pasted stack traces or build logs in the middle of a message do not trigger false keyword hits.
  - Match against a compact gotcha tag table (e.g., `powershell`, `bicep`, `github-actions`, `macos-latest`, `cloudflare`, `wrangler`, `qmd`) loaded with `encoding="utf-8-sig"`. Public entries live with the hook install; `visibility: "private"` entries MUST reside exclusively under `<gemini_home>/config/`.
  - **Inverted fail-closed default:** Suppress all `visibility: "private"` gotchas **unless** an explicit positive private-repo marker exists in **every** active `workspacePaths` entry (empty, unknown, or mixed multi-root workspaces default strictly to `public`-only).
  - Cap injected tips at **`<= 2` matches** (`<= 150` tokens each).
- **Per-Conversation Atomic Debounce:**
  - Key debounce state per `conversationId` at `<artifactDirectoryPath>/scratch/.gotcha_guard_<conversationId>.json` (bounded to `<= 200` rule IDs). Ensure `scratch/` exists (`mkdir(parents=True, exist_ok=True)`), write via `tempfile.NamedTemporaryFile(delete=False)` -> write/flush -> close -> `os.replace` with bounded retry (3×) for Windows AV/indexer lock resilience. Because `systemMessage` persists in the trajectory across turns, never inject the same gotcha twice in one conversation.
- **Strict `stdout` Contract:**
  - Emit valid `PreInvocationHookResult` only:
    ```json
    {
      "injectSteps": [
        {
          "systemMessage": {
            "systemMessage": "<concise gotcha reminder>"
          }
        }
      ],
      "terminationBehavior": ""
    }
    ```
  - Never emit unknown keys such as `additionalContext` (strict protojson fails open and drops the injection). Keep `systemMessage.systemMessage` non-empty so the model reads it.

### 4.5 `Stop`: Verification Done-Gate

- **Registration:** Flat handler with `timeout: 5`. **Rollout Gate:** Keep `Stop` **disabled globally** (or restricted to explicitly opted-in workspaces) until the Section 7 subagent-detection spike proves deterministic subagent exclusion.
- **Strict Loop, Idle & Scope Guards (emit `{"decision": "allow"}` immediately unless ALL hold):**
  1. `terminationReason == "NO_TOOL_CALL"` (never block `MAX_INVOCATIONS`, `MAX_FORCED_INVOCATIONS`, `MAX_TOKEN_BUDGET_EXCEEDED`, `ERROR`, `USER_CANCELED`, or terminal hooks).
  2. `not payload.get("continuationActive")` and `payload.get("executionNum", 0) == 0` (proto3/protojson may omit `false`/`0` defaults; checking `is False` would silently disable the gate. Guarantees the gate fires **at most once per user turn**; when `"continue"` re-enters the loop, `continuationActive` flips to `true`).
  3. `fullyIdle is True` (never block when background commands or async tasks are pending).
  4. Conversation is verified to be a top-level user turn, not an isolated subagent (`invoke_subagent` / `run_workflow`).
  5. Workspace has a detectable verification contract recognized by the **canonical verification-command table** shared across `SessionStart`, `Stop`, and `PreToolUse` exemptions (so `Stop` never demands a command that `PreToolUse` blocks, and scoped runs like single-file `unittest` / `ruff` / `pytest` / `leak_check.py` / `npm test` / `cargo test` / `bicep build` / `terraform validate` satisfy the gate).
- **Transcript Correlation & Bounded Tail Fail-Open:**
  - Seek to `max(0, size - 524288)` bytes (`512 KB`) from EOF on `transcriptPath`, decode with `errors="replace"`, and **discard the first partial line (`f.readline()`) whenever `seek_offset > 0`** so a mid-line or mid-UTF-8 seek never triggers `JSONDecodeError`/`UnicodeDecodeError`. If fewer than 2 `USER_INPUT` lines appear inside `512 KB`, allow one adaptive backoff read up to `2 MB` (still discarding the partial first line).
  - **Explicit fail-open:** If `USER_EXPLICIT` is not found within the bounded tail window, return `{"decision": "allow"}` rather than guessing on truncated history.
  - Normalize all edited paths with the shared OS-aware helper and scan entries after the last `USER_EXPLICIT` entry (a mid-turn steering message resets the turn boundary cleanly) using `step_index` ordering:
    - Collect edited paths from `PLANNER_RESPONSE.tool_calls` (`write_file`, `edit_file`) **only when the paired `GENERIC` outcome has `status == "DONE"`** (excluding failed, `INVALID`, and hook-denied calls). Ignore turns where all completed edits fall inside `artifactDirectoryPath`, scratch/temp paths, or non-code/untested files when no repo-wide check applies.
    - Check for a subsequent verification run (`run_command` matching an anchored full-command pattern from `verification_commands.json`, §4.3) whose paired `GENERIC` outcome (`step_index > tool_call_step` and before the next `PLANNER_RESPONSE`) satisfies **all** of: `GENERIC.status == "DONE"`, explicit `GENERIC.exit_code == 0` (never treat `exit_code is None` as passing, since `read_file`/`write_file`, `RUNNING` commands, and `"Command failed to run: ..."` with `status == "DONE"` all carry `exit_code: None`), AND `"Command failed to run:" not in GENERIC.get("content", "")`. Pairing by `step_index` order prevents sibling `read_file`/`write_file` `GENERIC` entries from falsely satisfying `Stop` when a `run_command` failed or stayed `RUNNING`. (Backgrounded commands that finish later via `SYSTEM_MESSAGE` are out of scope here and fail open via the `fullyIdle == True` guard.)
- **Output:**
  - If edits require verification and none passed after the last edit:
    ```json
    {
      "decision": "continue",
      "reason": "Code or config files were modified this turn without a recorded verification run after the last edit. Run the repo verification command and report its result before finishing."
    }
    ```
  - Otherwise emit `{"decision": "allow"}` (explicitly providing required `decision` rather than `{}` to satisfy strict protojson).

---

## 5. Component 3: Graduation Triage Workflow in `lessons-learned`

### 5.1 Two Capture Cadences

1. **Mid-thread capture (lightweight):** Triggered immediately when the user corrects a repeated mistake or a non-obvious environment/tool failure is resolved. Emits a 1-item candidate promotion card (target tier + rule draft or KB target) without derailing the active task.
2. **End-of-thread closeout (full):** Runs the complete capture, graduation triage, prose pruning, and leak/staleness verification pass before session handoff.

### 5.2 Promotion Triage Table

Every durable operational lesson MUST be assigned to the highest viable deterministic tier:

| Symptom / Lesson Type | Target Tier | Concrete Action |
|---|---|---|
| Syntactic tool anti-pattern, bad shell quoting, forbidden path/command, wrong tool used when MCP exists | **Tier 1 (`PreToolUse`)** | Add rule to `antipatterns.json` (or hardcoded gate if security-critical) with `fixHint` |
| File-type syntax failure or leak introduced during edit | **Tier 2 (`PostToolUse`)** | Add fast `< 1 s` in-process local validator for that extension/marker (zero `uvx`/`npx`/network calls) |
| Repo-wide contract invariant (links, schemas, leak hygiene, formatting) | **Tier 3 (CI / Repo Check)** | Add check to repo test suite or CI workflow |
| Stack/environment/tool quirk specific to a technology keyword or repo type | **Tier 4 (`SessionStart` / `PreInvocation`)** | Add workspace marker check (`SessionStart`) or tag entry (`PreInvocation`) |
| Forgotten verification step before finishing a turn | **Tier 5 (`Stop`)** | Ensure repo verification marker is recognized by `Stop` done-gate |
| Architectural judgment, design trade-off, or non-mechanical workflow habit | **Tier 6 (`AGENTS.md` / Topic KB)** | Record in topic KB / ADR; add compact 1-line invariant only if broadly needed |

### 5.3 Global-Rule Prose Pruning Boundary

- **Verified-active pruning gate:** Multi-line explanations and step-by-step "remember not to X" prose inside Antigravity-specific global rules (`<gemini_home>/GEMINI.md`) may be pruned **only after** the corresponding Tier 1–4 rule or hook is implemented, `enabled: true` in `hooks.json`, verified with a unit test, **and confirmed alive with a canary-deny / canary-fire test** (because user/workspace hooks fail open silently, `"enabled": true` alone does not prove liveness). Never prune during the architecture phase or against unverified hook events. This keeps global instructions within the `<= 200` lines / `<= 24 KB` per-file and `20,000`-token `defaultRulesBudget` envelope without silent regressions.
- **What stays in repo `AGENTS.md`:** Repositories remain portable across unhooked environments (web UIs, cloud shells, and other agent CLIs). Repo `AGENTS.md` files MUST keep a concise 1-line invariant for any rule unless **Tier 3 (CI)** enforces it across every commit path.

### 5.4 Public / Private Routing Gate

- **Public-safe, generalizable AI/agent lessons & generic Tier 1–4 patterns:** Propose via PR to `nickprignano/ai-brain`, verified with `leak_check.py` and `unittest`.
- **Machine-local hook scripts, personal denywords, and private project notes:** Route exclusively to the local/private configuration layer. Never copy private repo names, local paths, or session specifics into `ai-brain`.

---

## 6. Component 4: Automated Repeat-Friction Miner over `transcript.jsonl`

### 6.1 Architecture & Streaming Pre-Filter

- **CLI interface:** Stdlib-only Python script (`--days N`, `--workspace <filter>`, `--min-count K`, `--json`) scanning `<gemini_home>/antigravity/brain/*/.system_generated/logs/transcript.jsonl` (and sibling product log roots if present).
- **Streaming performance:** Read each `transcript.jsonl` line-by-line (never load entire files into memory) and apply a cheap raw-string substring pre-filter before calling `json.loads`. The pre-filter MUST retain lines containing any of:
  - `"PLANNER_RESPONSE"` or `"tool_calls"` (needed to pair tool arguments with subsequent outcomes)
  - `"\"status\":\"ERROR\""`, `"\"status\": \"ERROR\""`, or `"INVALID"` (avoiding bare `"ERROR"`, which matches benign code/doc strings inside `write_file.Content`)
  - `"\"exit_code\""`
  - `"Command failed to run:"`
  - `"USER_EXPLICIT"`
  - `"tool call denied"`

### 6.2 Three Friction Signal Extractors

1. **Hook Denials (with explicit `"ask"` caveat):**
   - Matches `GENERIC` entries with `status == "ERROR"` where `error` starts with `"tool call denied by pre-tool hook:"`.
   - Groups by normalized rule prefix / `reason` template.
   - **Unsupported `"ask"` tracking flag:** As noted in Section 2.4, `"ask"` / `"force_ask"` rejections log `status == "CANCELED"` with empty `error`, and approved `"ask"` prompts emit no hook marker in `transcript.jsonl`. Mining `"ask"` prompt friction from `transcript.jsonl` alone is **unsupported**. If `"ask"` telemetry is desired later, hooks must append minimal sanitized counters (`ruleId`, `decision`, `timestamp` — zero args/paths) to a local-only JSONL counter file outside any repository.
2. **Command & Tool Failures:**
   - Matches `GENERIC` entries where `(exit_code is not None and exit_code != 0)` OR `status in ("ERROR", "INVALID")` OR `(status == "DONE" and exit_code is None and "Command failed to run:" in content)`. Guarding `exit_code is not None` prevents non-command `GENERIC` entries (`read_file`, `write_file`, which carry `exit_code: None`) from being misclassified as failures.
   - Correlates backward via `step_index` to the preceding `PLANNER_RESPONSE.tool_calls` entry to recover tool name and normalized command/arg signature.
   - Fingerprints errors by stripping UUIDs, timestamps, line numbers, and local paths.
3. **User Corrections (count-only / opt-in):**
   - Counts `USER_INPUT` (`source == "USER_EXPLICIT"`) turns occurring immediately after a failed tool call / hook denial (or matching opt-in local-only correction markers). Because broad word markers (`"don't"`, `"stop"`, `"never"`, `"wrong"`) match ordinary prompts and carry private context, public `--json` exports MUST emit **counts only** (zero prompt text or free-text fingerprints).

### 6.3 Promotion Queue Output & Allowlist-First Sanitization

- **Allowlist-first `--json` schema:** Emit only fixed-vocabulary fields per cluster: `{"signal_type": str, "tool_name": str, "exe_token": str, "exit_code": int | null, "rule_id": str | null, "count": int, "distinct_sessions": int, "suggested_tier": int}`. Drop raw `session_id`, raw `workspace` names, and automated free-text `draft_rule_skeleton` regex generation from public `--json` exports (authors draft any generalized rule manually from the aggregated counts, or inspect skeletons strictly offline/locally).
- **Mandatory sanitization contract (for local diagnostic output and any exported summary):**
  1. **Never** emit raw `USER_EXPLICIT` prompt text or raw `CommandLine` strings.
  2. Replace user home paths (`C:\Users\<name>`, forward-slash `C:/Users/<name>`, `/home/<name>`, `/Users/<name>`, `/mnt/<drive>/Users/<name>`, `~<user>`), UNC paths (`\\server\share`), and workspace folder basenames with `%USERPROFILE%`, `$HOME`, `<unc-path>`, or `<workspace>`.
  3. Strip all UUIDs (`[0-9a-f]{8}-...`) and non-allowlisted domains/URLs (preserving only known public vendor hosts such as `github.com`, `learn.microsoft.com`, `example.com`, and `contoso.com`).
  4. Redact emails, public IPv4s outside RFC 5737, token/secret-shaped literals (JWTs, `sk-...`, `ghp_...`, `AKIA...`), and any terms matched by a local `leak_words.txt`.
  5. Run `scripts/leak_check.py --words <local_leak_words>` on any exported queue summary before opening an `ai-brain` PR.

---

## 7. Pre-Implementation Validation Spikes & Companion Docs

Before writing production hook scripts, execute small read-only diagnostic spikes (logging `stdin` keys and response parsing) to close every **Unverified** item flagged in Section 2:
1. **`SessionStart` spike:** Confirm payload contents (`workspacePaths`, `cwd`, `lastUserInput`) across empty window, multi-root workspace, resumed session, and `invoke_subagent` calls.
2. **`Stop` spike:** Confirm whether `Stop` fires inside `invoke_subagent` conversations, whether `{"decision": "allow"}` passes strict protojson cleanly without warning, and how `fullyIdle == false` behaves with active background tasks.
3. **`PreToolUse` `force_ask` spike:** Confirm `force_ask` vs `ask` UX in both IDE and CLI surfaces.
4. **Shared `.agents/hooks.json` cross-OS invocation spike:** Confirm `PATH`-resolved runner/shim invocation behavior across Windows `cmd /c` and POSIX `sh -c` without `./` relative-executable failures.
5. **Reconciliation & Decisions:**
   - Failure-mode analysis and required mitigations: [Adversarial Red-Team Report](./RED-TEAM.md).
   - Architectural decision record: [ADR 0024: Zero Repeat Mistakes Enforcement Ladder](../knowledge/decisions/0024-zero-repeat-mistakes-enforcement-ladder.md).
