---
title: "Prompt: Measure a script before rewriting it"
summary: "Has a coding agent pin a script with golden tests, benchmark and profile it, try cheap fixes and write a decision record before any language rewrite"
topic: prompting
status: verified
last_reviewed: 2026-12-15
---

# Prompt: Measure a script before rewriting it

**Use when** someone asks whether a script should be rewritten in a faster language, or a script
feels slow and nobody knows why. It follows the workflow in
[Measure first](../../../language-choice/SPEC.md) and assumes the repo has its `bench/` harness;
if not, the first run builds it.

**Paste into** a coding session in the repo that owns the script, on the machine where the script
really runs, so the numbers are real.

**Run so far:** not yet; written with the spec on 2026-12-15, first use is the spec's pilot.

## Placeholders

| Placeholder | What goes in | Example |
|---|---|---|
| `{{SCRIPT}}` | The script and how it's run | `scripts/build_report.py --input data.csv` |
| `{{PAIN}}` | What hurts, in the owner's words | "takes a minute and I run it all day" |
| `{{RUNS_PER_DAY}}` | The owner's estimate, and whether a person waits | 20, interactive |
| `{{MACHINE}}` | The label for the machine it's measured on | laptop-1 |

## The prompt

```text
Decide with numbers whether {{SCRIPT}} needs a fix or a rewrite. The owner says: {{PAIN}}. It
runs about {{RUNS_PER_DAY}} times a day. Follow the "Measure first" workflow (bench/README.md
or the spec it links) and stop at the first rung that makes it fast enough.

0. Check where you are. The numbers must come from {{MACHINE}}. If this session runs anywhere
   else, do only the steps that need no timing (tests, reading the code) and say so. If the
   script changes real systems, never run it: use the owner's time estimate. If it calls a live
   API, ask the owner to run the timing.
1. Screen: time one run (hyperfine --runs 3), work out seconds a day = seconds x runs a day a
   person waits. Under 90: stop, add one line to the inventory, done. Under 864: no rewrite is
   possible at the default costs; only fixes.
2. Measure with bench/run.py: report the median, the spread and the CPU ratio. Treat the ratio
   as a hint: low with no child processes means waiting (look at batching, concurrency,
   caching, not a new language); anything else, profile. Under a second a run: check start-up
   and imports first.
3. Profile and name where the time goes, as self time in the repo's own files, with its share
   of wall time. Commit only the path-stripped summary from run.py profile.
4. Pin behaviour before changing anything: characterization tests that call the script as a
   command on 5 to 20 inputs from the owner's sizes, with expected stdout data and files
   captured by running the current version, UTF-8 and line endings normalized, no stderr. API
   scripts run against a local stub server with synthetic responses; if the script can't be
   pointed at a stub, say so. No real customer, tenant or host data, IDs, names or user paths.
   Open the tests as their own pull request first.
5. Try the cheap fixes the profile points to, one per commit, comparing old and new in the
   same session (run.py --compare). Never change anything under tests/golden/, including the
   normalizer and the list of inputs, to make a fix pass.
6. Only if it is still too slow and passed the screen: work out the cap (1 / ((1 - p) + p / s))
   and the payback sum from the spec. Use the owner's floors and label every estimate "owner
   estimate".
7. Write bench/decisions/NNNN-<slug>.md from the template: every measured number from a
   results.jsonl line or a committed profile summary. Say keep, fix, partial rewrite or
   rewrite, and when to look again.

Don't start a rewrite in this session. If the record says rewrite, stop and give me the
record: a rewrite needs a measured prototype and my own rerun of one case, and a different
session writes its parity tests.
```

## Notes

- **Real machine only.** A cloud sandbox's numbers don't transfer to a Windows laptop or a hosted
  runner; step 0 stops the agent measuring somewhere convenient, and `run.py` refuses a machine
  that doesn't match its label.
- **Screen before tests.** Most scripts stop at step 1, so writing golden tests first would be
  the most expensive step for scripts that never needed it (red team finding, 2026-12-15).
- **Golden outputs come from running the old script,** not from the agent's idea of correct
  output: that's what makes the tests usable against a rewrite in another language.
- **Most answers will be "keep" or "fix".** That is the workflow working, not failing.
