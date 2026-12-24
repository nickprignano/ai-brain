# lessons-learned: route and capture thread lessons

A reusable agent skill that captures durable lessons learned at the end of a thread (or on
request), routes each fact to its single best home across a default private notes repo and
public/project repos, enforces leak and staleness hygiene, and optionally archives the session
when asked. The skill itself is [SKILL.md](SKILL.md).

## How routing works

- **One home per fact:** generalizable public facts go to their owning public or project repo
  via pull request, and the default notes repo links to that PR or commit instead of duplicating
  the content.
- **Auto-PR where possible:** when another configured repo is reachable, unambiguous, and
  public-safe, the skill opens a PR automatically (never auto-merges). Otherwise it captures into
  the default repo and asks before opening the remaining PRs.

## Install

1. Copy [SKILL.md](SKILL.md) into your agent's skills folder.
2. Fill in the `Settings` block and `Destinations` table with your own repos, paths, and checks.
3. Make sure your default notes repo has its lesson template (for example
   `notes/lessons/_template.md`) and index file (`notes/index.md`).
