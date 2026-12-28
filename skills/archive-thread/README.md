# archive-thread: close out, route lessons, and optionally archive

A reusable agent skill that folds durable lesson capture and multi-repo KB routing into safe
thread closeout and optional conversation archiving, while delegating agent-behavior/setup
persistence to built-in `/learn`. The skill itself is [SKILL.md](SKILL.md).

## How it works

- **Clear `/learn` boundary:** Behavioral rules and setup fixes persist via built-in `/learn`;
  `archive-thread` handles safety preflight, durable notes, multi-repo routing, pre-push leak
  checks, and optional archiving (or capture-only mode when archiving is not requested).
- **One home per fact:** Generalizable public facts go to their owning public or project repo
  via pull request, and the default notes repo links to that PR or commit instead of duplicating
  the content.
- **Fail-closed hygiene:** Explicit-path staging, validated slugs, `--require-words` + `--stdin`
  pre-push diff/PR scanning, confirmation gates when a thread touched private notes, and
  canary-gated prose pruning aligned with
  [ADR 0024](../../docs/knowledge/decisions/0024-zero-repeat-mistakes-enforcement-ladder.md).
- **Browser & Cloud Shell safe:** Optional local index refresh (`search_refresh_cmd`) and
  runtime-specific archiving gracefully no-op where unavailable.

## Install

1. Copy [SKILL.md](SKILL.md) into your agent's skills folder.
2. Fill in the `Settings` block and `Destinations` table in your trusted user-global copy.
   (Note: enabling `auto_pr_other_repos: true` adds billable CI runner minutes on private repos.)
3. Make sure your default notes repo has its lesson template (for example
   `notes/lessons/_template.md`) and index file (`notes/index.md`).
