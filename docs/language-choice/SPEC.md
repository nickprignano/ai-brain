# Measure first: benchmarking scripts and choosing a language

A workflow for deciding, with numbers, whether a script should stay as it is, get a cheap fix, get
one hot function rewritten, or get rewritten whole, and which language new work starts in. It is
written to be adopted by another project (the first is a Windows-first ops repo, called "the pilot
repo" below), so it assumes nothing about that repo beyond what section 9.1 lists.

Status: **draft spec, not built.** Tool facts checked 2026-12-15. Red-teamed with Fable on
2026-12-15; all 12 findings folded in (section 12). Numbers marked *default* have no outside
source: they are starting values the pilot confirms or changes.

## 0. The short answer

Don't rewrite working Python in Rust because it might be faster. Most scripts that feel slow are
waiting on a network, a disk or an API, and a faster language waits just as long. And at a few to
a few dozen runs a day, simple arithmetic rules out a rewrite for most scripts before anything is
measured (rung 0). Keep Python as the default, screen the scripts that hurt, fix the cheap things
first, and rewrite only a part that a profile shows is CPU-bound, when a measured prototype shows
the time it saves clearly pays for the rewrite and for owning code in a second language. Every
such call gets a short record with its numbers, so it can be checked again when the inputs change.

## 1. Goal and non-goals

**Goal.** Every "which language" and "should we rewrite this" decision in a repo that adopts this:

- rests on measurements taken the same way each time, on the machine where the script really runs;
- is written down with those numbers and the conditions that would reopen it;
- is protected by tests that pin the script's behaviour before anything is rewritten.

**Non-goals.**

- No rewrite of anything as part of adopting this. The pilot may well end with "keep it".
- No performance gate in CI. Shared CI runners are too noisy for timing gates (7.5).
- No benchmarking service, dashboard or hosted tool. Results are a text file in the repo.
- No language purity. A repo can hold Python, PowerShell and TypeScript side by side when each has
  a reason.
- The process must cost less than it saves. A script that can't repay even the measuring stops at
  rung 0 with a one-line note.

## 2. Language choice for new work

Walk the questions in order; the first one that answers wins. The reason goes in the PR that adds
the script ("Language: PowerShell, rule 2").

1. **Does it run somewhere that dictates the language?** Browser or Cloudflare Worker:
   TypeScript (or plain JavaScript in no-build repos). A platform that runs only one language (a
   hosted runbook type, a vendor's extension point): that language.
2. **Is it mostly calls to one platform whose best tooling is in one language?** Use that language.
   For Windows and Azure administration this is often PowerShell (the Az modules, Windows
   management cmdlets, scripts that run on the hosts themselves, some of which need Windows
   PowerShell 5.1 rather than PowerShell 7). For the Claude API, Python or TypeScript, which have
   official SDKs.
3. **Is it short glue (roughly under 50 lines, *default*) that strings together other commands?**
   The shell of the machine it runs on: PowerShell on Windows, Bash elsewhere. If it grows
   branches, data structures or error handling past that, move it to rule 4.
4. **Everything else: Python.** Data shaping, files, APIs, reports, automation, AI calls. It has
   the libraries, agents write it well, and the owner can read and review it.
5. **Compiled languages (Go, Rust) only through the gate in section 5,** or when the requirement
   is a single dependency-free binary for machines you don't control. For that case, try packaging
   first (a `uv` script with inline dependencies, or a frozen executable); if a compiled tool is
   still the answer, prefer Go for command-line and network tools (simpler to read and review)
   and Rust for CPU-heavy inner loops, ideally as a Python extension (5.4).

**Review is the binding constraint.** Agents write code in any of these languages; the owner has
to read it, debug it at a bad moment and trust it. A language the owner can't review well costs
more than its speed saves on most scripts, so rule 5 needs a measured reason.

**Non-speed reasons are real but separate.** Type safety, packaging, startup time, or one language
per repo can justify a change. Record them in the same decision record (section 6) with what they
would fix, so a rewrite isn't justified by speed it doesn't deliver.

## 3. The ladder: cheapest step first

When a script feels slow, climb one rung at a time and stop as soon as it's fast enough. Each rung
is recorded (section 6), including "tried, didn't help".

0. **Screen: is it worth any time?** Time one run with a plain `hyperfine --runs 3 <command>`
   (or the owner's estimate for a script that changes real systems: never run those to time them).
   Work out **seconds a day** = one-run seconds x runs a day a person waits for it.
   - **Under 90 s a day: stop.** Measuring costs about 2 hours (*default*), and with the 3x
     payback rule (5.2) over 250 workdays a fix must save at least 6 x 3600 / 250 = 86.4 s a day
     just to repay the measuring. Record one line in the inventory and move on.
   - **Under 864 s a day: no rewrite is possible** at the default costs (5.2), even if the new
     version took no time at all. Only rungs 1 to 4 apply.
   - A job nobody waits on counts zero seconds a day, unless it misses a deadline (a maintenance
     window, a platform timeout); then the deadline is the reason, recorded as such.
1. **Measure the whole script** with the harness (section 4) on realistic input: a median of 10
   runs after 3 warm-ups for local scripts, 5 runs after 1 warm-up for scripts that call a live API
   (4.1).
2. **Triage the time.** CPU ratio = CPU time (user + system, including child processes on Windows,
   per hyperfine's docs) / wall time. It is a **hint**, not a verdict:
   - at or below 0.3 (*default*), with no child processes: mostly **waiting** on network, disk, an
     API, a lock or `sleep`. A faster language will not help. Go to concurrency, batching or
     caching.
   - anything else, including any ratio above 1.0 (several cores) or any script that launches
     other processes: **profile** (rung 3). A script that launches a Python-based CLI 30 times can
     read as CPU-bound when the real cost is 30 interpreter start-ups: the fix is fewer launches,
     not a new language.
   - A run under about a second: check **start-up and imports** first (`python -X importtime`;
     for PowerShell, a baseline that imports the same modules, 4.1).
3. **Profile** to find where the time goes (4.3). A rewrite without a profile is a guess.
4. **Cheap fixes,** in rough order of payoff:
   - a better algorithm or data structure (a dictionary lookup instead of a list scan in a loop);
   - stop repeating work (cache, memoize, read a file once, launch a tool once instead of per item);
   - for waiting: batch API calls, run independent calls concurrently (threads or `asyncio` in
     Python, `ForEach-Object -Parallel` or jobs in PowerShell 7), respect the API's rate limits;
   - vectorize data work (NumPy, polars) or swap in a faster library (orjson for JSON);
   - a newer Python. 3.11 was about 1.25 times faster than 3.10 on the standard benchmark suite
     ([What's new in 3.11](https://docs.python.org/3/whatsnew/3.11.html)); check each release's
     notes before counting on it.

   A fix counts only when it beats the old version **in the same session** (old version from a
   git worktree of the earlier commit) by more than 10 per cent or 3 times the larger relative
   spread of the two, whichever is bigger, and does so again in a second session on another day
   with the order of the two swapped. API-bound scripts are noisy: a 30 per cent spread means a
   gain needs to beat 90 per cent to count live, so check them against the stub (7.2) with a fixed
   latency, and live once before and once after.
5. **Rewrite only the hot function** as a native extension (PyO3 with maturin for Rust, or
   Cython or mypyc) and keep the rest in Python. Section 5.3 caps what this can gain.
6. **Rewrite the whole script** last.

Rungs 5 and 6 go through the gate in section 5.

## 4. The harness

One folder per repo, the same shape everywhere. It is built only once a script passes the rung-0
screen (9.2): until then, plain `hyperfine` is enough.

### 4.1 Layout and cases

```text
bench/
  README.md         how to run it, the machine rules (4.4), the inventory
  cases.toml        one entry per thing measured; placeholders only, no real identifiers
  machine.toml      the owner's label for this machine, its OS family, core count, power mode
  local.toml        git-ignored: real values for placeholders, if any (never committed)
  data/             synthetic inputs, or the script that generates them
  tmp/              git-ignored scratch output
  results.jsonl     one line per case per session, committed
  profiles/         path-stripped profile summaries a decision cites, committed
  decisions/        one record per decision (section 6)
tests/
  golden/           characterization inputs, expected outputs and stubs (section 7)
```

`cases.toml` example:

```toml
[[case]]
name = "build-report-medium"
script = "scripts/build_report.py"           # the file whose changes this case measures
inputs = ["bench/data/medium.csv"]           # hashed into the result line
command = ["python", "scripts/build_report.py", "--input", "bench/data/medium.csv",
           "--out", "bench/tmp/out.csv"]
baseline = ["python", "-c", "import csv, json"]   # start-up and imports, reported separately
touches = "local"       # local | read-api | mutating (run.py refuses mutating)
runs_per_day = 20       # owner estimate
interactive = true      # does a person wait for it?

[[case]]
name = "inventory-report-pwsh"
script = "scripts/Get-InventoryReport.ps1"
inputs = []
command = ["powershell.exe", "-NoProfile", "-File", "scripts/Get-InventoryReport.ps1",
           "-Scope", "{SCOPE}"]               # {SCOPE} filled from local.toml or an env var
baseline = ["powershell.exe", "-NoProfile", "-Command", "Import-Module Az.Accounts"]
touches = "read-api"
runs_per_day = 5
interactive = true
```

Rules for cases:

- `command` is an argument list, not a string, with forward slashes in paths. hyperfine 2.x runs
  commands without a shell by default and splits a string with shell-like quoting, so Windows
  backslashes and `.cmd` or `.bat` wrappers are a trap; `run.py` passes each argument quoted, and
  calls a wrapper through `cmd /c` only when the case says `wrapper = true`. (hyperfine's `-S` on
  Windows means `cmd.exe`, not PowerShell.)
- `touches = "mutating"` is refused. Those scripts are timed against the stub (7.2) or not at all.
- `touches = "read-api"` defaults to 5 runs and 1 warm-up, and `run.py` prints the total number of
  live runs and asks before starting. The owner runs these, not an agent.
- Real identifiers (subscriptions, tenants, groups, hosts) only ever come from `local.toml` or
  environment variables.

### 4.2 What `run.py` does

Python standard library plus hyperfine. Version 1 times commands only; function-level
micro-benchmarks (pytest-benchmark 5.3 checked 2026-12-15, `timeit`) stay a by-hand tool in 4.3
until a decision needs them recorded.

1. Check hyperfine is 2.x and refuse 1.x: the 2.0 JSON export is schema version 2, with values
   nested (`results[i].summary.time_wall_clock`) and a `time_cpu` metric. The field mapping is
   tested against a real 2.0 export saved as a test fixture. Install on Windows with
   `winget install hyperfine`, `scoop install hyperfine` or `choco install hyperfine`.
2. Check `machine.toml` matches the machine (OS family, core count). A cloud sandbox can't record
   under the owner's laptop label.
3. Refuse to record when the case's `script` or `inputs` have uncommitted changes, unless
   `--allow-dirty`, which marks the line `"dirty": true`.
4. Run `hyperfine --warmup W --runs N --export-json bench/tmp/raw.json -- <command>` and the
   baseline, in one session. With `--compare <commit>`, also run the case from a git worktree of
   that commit in the same session, in alternating order across sessions (3, rung 4).
5. Compute median, spread and CPU ratio from the per-run values, append one line per case to
   `results.jsonl` (4.5), and print a table. A comparison against a line from another day is
   printed as "not comparable".
6. `run.py profile <case>` runs py-spy on a local case and writes a top-20 summary of self time
   by function, with paths made relative to the repo, to `bench/profiles/` (4.3).

It has one acceptance test besides the JSON fixture: a case that launches a busy child process
must show that child's CPU time. It never uploads anything and never installs tools.

### 4.3 Profiling

| Need | Python | PowerShell | JS / TS |
|---|---|---|---|
| Where the time goes, low overhead (the number a decision cites) | `py-spy record` (launch the script under it; check py-spy supports your Python version, it lags new releases; with a Windows venv launcher, `--subprocesses` may be needed) | timestamps around sections and each remote call; no sampling profiler assumed | `node --cpu-prof`, open in Chrome DevTools |
| Exact calls, finding the function | `python -m cProfile -o bench/tmp/out.prof script.py`, view with `snakeviz` or `pstats` | `Measure-Command` per section, in a loop | `--cpu-prof` |
| Waiting vs computing | `py-spy record --idle` | timestamps | timestamps |
| Memory | `tracemalloc`; hyperfine reads no peak memory on Windows | `Get-Process` before and after | `--heap-prof` |

**The share `p`** that gates use (section 5) is the **self time of functions in the repo's own
files**, from a sampling profiler, as a share of wall time. Not cumulative time (`main()` is
always 100 per cent), and not time inside C libraries (`json`, `re`, NumPy), which a Rust rewrite
of the Python around them won't speed up. cProfile's overhead inflates call-heavy Python, so it
finds the function but doesn't set `p`.

Python 3.15's built-in `python -m profiling.sampling` needs an elevated prompt on Windows (per its
docs); if used, the owner runs it, never an agent. Raw flame graphs and `.prof` files stay in
`bench/tmp/`: they carry user paths. Only `run.py profile` summaries are committed.

### 4.4 Machine rules (so numbers compare)

- Measure on the machine the script really runs on. A laptop number says nothing about a hosted
  runner or a VM, and the reverse.
- On a laptop: plugged in, the same Windows power mode each time (entered by the owner in
  `machine.toml`), heavy apps closed, no other benchmark running.
- Warm runs are the default. When cold start matters, name a separate case for it; on Windows
  there's no simple, safe way to drop the file cache, so cold numbers come from a reboot or a fresh
  input file.
- Don't turn off antivirus to get better numbers; warm-ups absorb the first-scan cost, and the
  real script runs with it on.

### 4.5 Result record

One JSON object per line in `results.jsonl`:

```json
{"schema": 1, "date": "2026-12-15", "case": "build-report-medium", "commit": "a1b2c3d",
 "dirty": false, "machine": "laptop-1", "os": "Windows 10.0.26100", "cores": 8,
 "power": "ac, best performance", "tool": "hyperfine 2.0.0", "runtime": "Python 3.14.2",
 "input_sha256": "9f2c...", "runs": 10, "warmup": 3, "median_s": 12.31, "min_s": 12.02,
 "max_s": 13.40, "spread_pct": 3.1, "cpu_s": 11.70, "cpu_ratio": 0.95,
 "baseline_median_s": 0.21, "compare": null, "session": "2026-12-15T14:02",
 "note": "before any fix"}
```

`machine` and `power` come from `machine.toml`; `os` is the platform version string, not the
marketing name. No hostname, user name or path is written.

### 4.6 Keeping a public repo clean

The repo may be public. Nothing in `bench/` or `tests/golden/` may hold real customer, tenant or
host data, IDs, user names, hostnames, IP or e-mail addresses, or paths with a user name.

- Inputs and stub responses are synthetic, made by a generator script. Nothing real can leak from
  a generator.
- Golden files store standard output data and written files, never standard error (tracebacks
  carry user paths, and identity errors carry tenant IDs).
- The inventory describes scripts by role and location class ("owner's laptop", "hosted runner",
  "remote host"), not by names.
- **A required test** scans `bench/` and `tests/golden/` for user-profile paths, GUIDs, e-mail and
  IP address patterns, and the current machine's host and user name (read at test time, never
  stored). It runs in CI and locally, in addition to any leak check the repo already has.

## 5. The rewrite gate

### 5.1 Before a rewrite starts

All of these, written in the decision record:

1. **Seconds a day pass the screen** (rung 0, at least 864 at default costs).
2. **Cheap fixes were tried and recorded** (rung 4), or the record says why none applies.
3. **A measured prototype** of the hot part, in the target language, called from the real
   script on the real inputs, gives the projected speedup. The cap in 5.3 can only stop work: it
   never stands in for a measurement.
4. **It pays back** (5.2) using the prototype's number, or a hard deadline is missed.
5. **For a whole-script rewrite only:** at least 70 per cent (*default*) of wall time is self time
   in code the rewrite replaces (4.3). A partial rewrite is decided by 5.2 and 5.3 alone. A
   PowerShell script has no sampling profiler here, so it can only pass on a measured prototype.
6. **Parity tests exist and pass on the old version** (section 7).
7. **The owner reran one case** on the recorded machine and got the same median within
   the spread. This is what stops an agent's numbers being taken on trust.

### 5.2 Payback

```text
hours saved a year = (old_s - new_s) x runs_per_day x 250 / 3600     (interactive runs only)
cost               = the owner's hours: review + testing + toolchain setup
                     + upkeep of a second language for a year
                     never below the floor: 12 h for a partial rewrite, 20 h for a whole one
rewrite if         hours saved in a year >= 3 x cost
```

Floors, the multiplier and upkeep are *defaults* the owner sets; an agent may not lower them, and
every estimated input is labelled "owner estimate" in the record. Toolchain setup counts: a Rust
extension on Windows needs a compiler and build tools, and wheels for every machine it runs on.

What this means: at the 20-hour floor a whole rewrite must save 60 hours a year, which is
60 x 3600 / 250 = **864 seconds a day**. That is 17.3 s saved per run at 50 runs a day, 43.2 s at
20, 173 s at 5. A 40 s script run 5 times a day is 200 s a day: even a rewrite that took no time
would save 13.9 hours a year, so it can't pass. Example that does: a report run 40 times a
workday, 40 s now, 4 s in a measured prototype, saves (36 x 40 x 250) / 3600 = 100 hours against
a bar of 60.

### 5.3 The cap on a partial rewrite

Speeding up part of a script can't speed up the whole beyond what that part takes (Amdahl's law).
If the hot part is a share `p` of wall time (4.3) and gets `s` times faster:

```text
whole-script speedup = 1 / ((1 - p) + p / s)
```

With p = 0.6, an infinitely fast rewrite gives at most 1 / 0.4 = 2.5 times; a realistic s = 3
gives 1 / (0.4 + 0.2) = 1.67 times. Work out the cap from the profile before writing a prototype;
if even the cap fails 5.2, stop.

### 5.4 Which form a rewrite takes

- Hot function only (the usual answer): a Rust extension through PyO3 and maturin, or Cython or
  mypyc, called from the existing Python. The tests and the command line stay the same.
- Whole tool: only when it passes 5.1 item 5, or the reason is distribution (rule 5 in section
  2). Go or Rust as section 2 says.

### 5.5 Acceptance after the rewrite

The rewrite merges only if the parity tests pass unchanged and its median beats the old version's
by the rung-4 rule (same session, second session on another day with order swapped). If it
doesn't, it is reverted and the record says so.

## 6. Decision records

One file per decision, in `bench/decisions/NNNN-<slug>.md` (or the repo's own decisions folder, if
it has one):

```markdown
# NNNN: <script>: <keep | fix | partial rewrite | rewrite> (<language>)

- Date, status (proposed, accepted, superseded by NNNN)
- Why we looked: what hurt, who waits, how often; seconds a day (rung 0)
- Measurements: links to results.jsonl lines (case, date, commit), CPU ratio, profile summary file
- Rungs tried: what each changed, in numbers
- Gate (5.1): each item, met or not; payback sum with its inputs; the cap from 5.3
- Owner estimates: runs per day, hours, upkeep, each labelled
- Decision and what it rules out
- Revisit when: concrete triggers, for example "input passes 1 GB", "runs a day pass 50",
  "moves to a hosted runner", or a date at most 12 months out
```

Measured numbers must come from a `results.jsonl` line or a committed profile summary; estimated
ones are labelled "owner estimate". A record with neither is a draft. Agents may draft the record;
a "rewrite" record is accepted only after gate item 7.

The language rules in section 2 become the adopting repo's own first record (9.2), so they can be
changed by a later record rather than drifting.

## 7. Tests before any change

Scripts an agent wrote often have no tests, so a fix or a rewrite has nothing to stay true to.
Tests cover the part being changed: for a rung-4 fix, the behaviour that fix touches; before a
rewrite, the whole command.

### 7.1 Characterization (golden) tests

1. Pick 5 to 20 inputs that cover the normal case, the edges (empty, one row, very large, odd
   characters, missing fields) and each error the script reports.
2. Run the current script on each and save what it does. These are the expected results, bugs
   included. Parity first; bug fixes happen before or after a rewrite in their own PRs, never
   inside it.
3. **The contract that holds across languages:** standard output data and written files, decoded
   as UTF-8 with line endings normalized, plus whether the exit code is zero. Standard error text
   and exact exit codes are not compared: they differ between languages for no real reason. Tests
   run with `PYTHONUTF8=1` so Python's output on Windows is UTF-8 and not the console code page.
4. A **normalizer** handles what legitimately varies between runs (timestamps, temp paths, order
   of unordered output, floats to a stated tolerance) and nothing else.
5. The test calls the script **as a command**, not through its functions, so the same test checks
   the old and the new version in any language.
6. Check the golden inputs reach the hot path: profile one golden run, or set up coverage.py's
   subprocess measurement, and confirm the function the profile named ran.

### 7.2 Scripts that call APIs

Golden tests never touch a real tenant, subscription or host, and never need credentials.

- **Local scripts:** as in 7.1.
- **Read-only API scripts:** the test starts a local stub HTTP server that replays synthetic
  responses, and the script takes a base-URL override pointing at it. Same contract as 7.1.
- **Scripts that change things:** the same stub records the requests the script sends; the
  expected result is that request sequence (method, path, body with IDs normalized). This tests
  the real code path, not a separate dry-run branch.
- **A script that can't be pointed at a stub** (many PowerShell cloud modules can't be, short of
  in-language mocks such as Pester's `Mock`) gets **no cross-language rewrite**. In-language fixes
  are checked with in-language mocks, and the record says so.

### 7.3 Who writes and changes the tests

- The golden tests go in their own PR, merged before any fix.
- The session that writes a rewrite does not write its parity tests: tests written alongside the
  code tend to share its mistakes. Golden outputs come from running the old script, not from an
  agent's idea of what it should print.
- After the golden PR merges, a CI check fails any PR that changes `tests/golden/` (inputs,
  expected outputs or the normalizer) unless the owner adds a label. Widening the normalizer or
  dropping an input to make a fix pass is the easiest way to fake parity.

### 7.4 Input sizes

Generated input sizes come from the owner's inventory ("about 5,000 rows", "200 hosts"), not from
the agent: the size sets the ratio and the payback.

### 7.5 CI

Golden and unit tests that need no credentials run in CI like any other tests, with the leak
test (4.6) and the golden-change check (7.3). Timings don't: a shared runner's numbers vary too
much to gate on.

## 8. A reusable prompt

The steps a coding agent runs for one script are generalized in the prompt library as
[Measure a script before rewriting it](../knowledge/prompting/library/measure-before-rewrite.md).

## 9. Adopting it in the pilot repo

### 9.1 Assumptions (not checked from here; the pilot repo's own project confirms or corrects)

- A1. The repo is public, Windows-first, and holds scripts in more than one of PowerShell, Python
  and maybe TypeScript, most written with agents.
- A2. Most scripts call cloud or platform APIs, so most are waiting-bound; a few shape data
  locally.
- A3. Scripts run on the owner's Windows machine, and some in a hosted runner or on remote hosts.
- A4. The repo has an AGENTS.md and takes changes as pull requests.
- A5. There is no benchmark or golden-test setup today.

### 9.2 Steps

1. **Inventory and screen (about an hour).** One table in `bench/README.md`: script (by role),
   language, where it runs (location class), runs a day, does a person wait, tests today, and
   **seconds a day** from one plain `hyperfine --runs 3` per local or read-only script (the owner
   runs the read-only ones; changing scripts get an estimate). Most rows stop here.
2. **Adopt the language rules** (section 2) as the repo's first decision record, adapted to its
   platforms. Add to its AGENTS.md: "New scripts state their language rule in the PR. No rewrite
   into another language without an accepted record in `bench/decisions/` and passing parity
   tests."
3. **Build the harness only if a script passes 90 s a day** (section 4): `run.py`, `cases.toml`,
   `machine.toml`, the leak test, the golden-change check. If none passes, the pilot ends here
   with the inventory, which is a useful answer.
4. **Pilot on up to two scripts:**
   - the one with the most seconds a day;
   - if there is one, an API-bound script above 90 s a day, as a control: the method should point
     at concurrency or batching, not a rewrite.
   For each: classify, profile, tests for what will change, cheap fixes, a decision record.
5. **Review after the pilot** (two weeks, or once the records are written):
   - Did the process change a decision or confirm one with numbers?
   - What did it cost per script, against the 2-hour default? Over 4 means the harness or the
     prompt needs cutting.
   - Replace the *defaults* (90 and 864 s a day, 0.3 ratio, 70 per cent, floors, 3x, upkeep) with
     what the pilot learned.
   Keep, trim or drop. If kept, the harness can join the shared repo template later as an option.

### 9.3 What "done" looks like for the pilot

An inventory with seconds a day for every script, and up to two decision records with numbers from
`results.jsonl`, golden tests green, and a note on what the process cost. None has to say
"rewrite".

## 10. Considered and not chosen

- **Rewrite all the scripts in Rust now.** No measured problem it solves, and rung 0 shows most
  scripts can't repay it; makes every future fix slower to review.
- **airspeed velocity (asv).** Built for tracking a library's speed across its commit history;
  more setup than one-off script decisions need.
- **pyperf.** Rigorous for micro-benchmarks (process isolation, system tuning). Worth it for
  function cases where 5 per cent matters; the gate here cares about much bigger gains.
- **Hosted continuous benchmarking.** Sends results to a service, and CI timings are noisy (7.5).
- **Measure-Command alone.** One run, no warm-ups, no spread. Fine for a quick look, not for a
  record. hyperfine runs PowerShell scripts too.
- **Function-level cases in `run.py` v1.** pytest-benchmark calibrates its own rounds, reports
  wall time only and would break "standard library only"; added later if a decision needs one.
- **A dry-run flag as the test seam for changing scripts.** It tests a different branch from the
  real one; the recording stub (7.2) tests the real path.
- **Scalene.** A good line-level CPU and memory profiler; worth a try when py-spy and cProfile
  don't explain the time, not required.

## 11. Open questions for the owner (defaults in bold)

1. Which languages and run locations does the pilot repo really have (A1 to A3)? **Its project
   checks in the inventory step.**
2. Which script feels slowest today? **The inventory's seconds a day pick it if you don't.**
3. Is speed the real pain, or something else (errors, packaging, hard to change)? **The decision
   record notes non-speed reasons separately (section 2).**
4. The bars: 3 times your own hours over a year, floors of 12 and 20 hours. **Keep until the pilot
   measures real costs.**
5. Commit results, profile summaries and golden files in the public repo (synthetic only, with the
   leak test), or keep them local? **Commit.**
6. Python baseline for the pilot repo, and whether to use `uv` to run scripts with inline
   dependencies? **Whatever it uses today; `uv` is a separate decision.**

## 12. Red team (Fable, 2026-12-15)

Fable attacked the decision rules, the harness on Windows, the tests for cross-language rewrites,
leaks into a public repo, and whether an agent could fake the process. 12 findings, 5 High; all
fixed in this draft.

| ID | Finding | Severity | Status |
|---|---|---|---|
| RT-1 | Golden tests had no recipe for read-only API scripts, the most common kind; the dry-run fallback tested a different branch | High | Fixed: three script classes and a stub server with a base-URL override (7.2); no cross-language rewrite for scripts that can't be stubbed |
| RT-2 | The harness ran API scripts for real, 13 times a measurement, and command lines would put real IDs in the public repo | High | Fixed: `touches` field, `mutating` refused, `read-api` 5+1 runs run by the owner, real values only in git-ignored `local.toml` (4.1) |
| RT-3 | No numeric rung 0: at 1 to 50 runs a day most scripts can't repay a rewrite, or even the measuring | High | Fixed: seconds-a-day screen with 90 and 864 s lines (rung 0, 5.2); harness built only when a script passes (9.2) |
| RT-4 | The gate contradicted itself: the 70 per cent bar blocked partial rewrites the payback supported, the cap stood in for a projection, acceptance was circular, cost inputs were open | High | Fixed: 70 per cent for whole rewrites only, measured prototype required, before and after split (5.1, 5.5), owner-set floors, estimates labelled |
| RT-5 | CPU ratio misclassified threaded, child-process and start-up-heavy scripts; PowerShell couldn't meet the CPU gate | High | Fixed: ratio is a triage hint, baselines include imports, child-CPU acceptance test, PowerShell passes only on a prototype |
| RT-6 | Harness details failed on Windows: shell-free splitting, nested JSON, pytest-benchmark fields, `-Input` name, fields needing non-stdlib calls | Medium | Fixed: argument lists, schema-2 mapping tested on a fixture, function cases cut from v1, owner-entered machine fields, `powershell.exe` example |
| RT-7 | The share `p` had no committed source and was easy to inflate | Medium | Fixed: `p` = self time in the repo's own files from a sampling profiler; path-stripped summaries committed; elevated profiling by the owner only (4.3) |
| RT-8 | An agent could pass without doing the work (normalizer widening, records under the wrong machine label, picking input sizes) | Medium | Fixed: golden-change CI check with owner label, machine check, owner reruns one case before a rewrite is accepted, sizes from the inventory |
| RT-9 | Leaks through goldens' tracebacks and the inventory | Medium | Fixed: no standard error in goldens, roles not names, a required leak test over `bench/` and `tests/golden/` (4.6) |
| RT-10 | The noise rule compared across days and ignored API variance | Medium | Fixed: old and new in the same session, order swapped on day two, gain must beat 10 per cent or 3x spread; stub for API timing |
| RT-11 | Byte parity across languages fails on encodings, line endings, error text; coverage misses subprocesses | Low | Fixed: cross-language contract, `PYTHONUTF8=1`, coverage check by profile or subprocess setting (7.1) |
| RT-12 | Tool facts: nested schema-2 JSON, `-S` means `cmd.exe`; unsourced numbers | Low | Fixed: corrected in 4.1 and 4.2; unsourced numbers marked *default* |

Settled during the fixes: hyperfine's docs say its Windows user and system times include child
processes, so the child-CPU test is a regression check, not an open question. Raw hyperfine
exports stay in `bench/tmp/` rather than being committed for re-verification: the command lines
they hold can carry real values from `local.toml`, and the owner's rerun (5.1 item 7) is the
stronger check.
