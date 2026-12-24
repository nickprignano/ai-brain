---
name: lessons-learned
description: Use when wrapping up a session, when the user says "capture lessons learned", "lessons learned", or "capture lessons learned and archive this thread/session", or when a thread produced reusable decisions, gotchas, or findings that belong in the default notes repo and/or public/project repos.
---

# lessons-learned: route and capture thread lessons

Captures durable takeaways from a thread without duplicating facts across repositories. Each
lesson goes to its single best home, with pull requests opened automatically for public or
project repos when safe and reachable (never auto-merged).

## Settings

Fill these in when you install the skill:

```yaml
default_repo: <owner>/<private-notes-repo>   # private default destination
lessons_path: notes/lessons                  # contains _template.md
index_path: notes/index.md                   # add each new lesson under its section
sessions_path: sessions                      # optional session handoff folder (_template.md)
capture_rules: notes/kb-capture-rules.md     # repo rules win over this file
auto_pr_other_repos: true                    # auto-open PRs when safe; never auto-merge
search_refresh_cmd: ""                       # optional local index refresh, e.g. qmd update && qmd embed
archive_when_requested: true                 # archive only when the user explicitly asks
```

## Destinations

Replace these placeholders with your real repositories and check commands:

| Repo / Destination | What belongs there | Format | Checks |
| --- | --- | --- | --- |
| `<owner>/<private-notes-repo>` (default) | Session narrative, cross-repo synthesis, personal/ops context, follow-ups | `<lessons_path>/YYYY-MM-DD-short-slug.md` + `<index_path>` + optional `<sessions_path>` handoff | `stale_check.py`, `leak_check.py` |
| `<owner>/<public-kb-repo>` (public) | Generalizable, public-safe technical lessons, troubleshooting rows, reusable prompts | Edit the existing topic page or troubleshooting table via PR (no dated lesson files) | `leak_check.py`, unit tests |
| `<owner>/<domain-kb-repo>` (public) | Domain-specific patterns, known errors, or ADRs | Follow the repo's topic format and decision numbering via PR | Repo build/validate scripts |
| `<owner>/<standards-repo>` (public) | Verified empirical observations or reference pin updates | Follow the repo's observation/reference schema via PR | Repo schema/index checks |
| Current working / project repo | Project-scoped ADRs or repo-specific docs | `docs/decisions/` or repo docs via PR | Repo tests and checks |

## Routing & Auto-PR Policy

1. **One home per fact.** Put generalizable public facts in their owning public or project repo
   and link to the PR or commit from the default repo's lesson note instead of duplicating content.
2. **Auto-open PRs when possible.** When `auto_pr_other_repos` is `true`, open a PR to another
   configured repo automatically if all four hold:
   - the destination is clear and unambiguous,
   - the repo is locally cloned/writable or cleanly reachable on a fresh branch/worktree off
     `origin/<default>`,
   - the content is strictly public-safe (no private notes, personal context, or local paths), and
   - that repo's checks pass locally.
   Never auto-merge PRs; leave merging to the owner.
3. **Fallback (default repo auto, ask for others).** If another repo is not cloned/reachable,
   has conflicting local state, has ambiguous ownership, or carries privacy/scope uncertainty,
   capture into `default_repo` automatically and present a short routing table
   (`Lesson | Proposed destination | Reason / blocker`) asking the user before opening the
   remaining PRs.
4. **Skip empty threads.** If the thread produced nothing durable, say so in one line and why
   instead of writing filler.

## Workflow

1. **Triage and route.**
   - Extract only what actually happened in the thread: decisions made, what worked, dead ends or
     surprises (with exact commands, versions, and error symptoms), reusable takeaways, and open
     follow-ups.
   - Follow `capture_rules` to pick the right note type (lesson learned vs. RCA vs. procedure vs.
     parked idea; keep advice/decision notes offer-only and disagreements only-when-asked).
   - Map each durable item to one destination from the table above.

2. **Write and scrub.**
   - **Default repo:** copy `<lessons_path>/_template.md` to
     `<lessons_path>/YYYY-MM-DD-short-slug.md`, fill all frontmatter and staleness fields, and
     add a bullet to `index_path`. When closing out a session, write or update a handoff in
     `<sessions_path>/YYYY-MM-DD-short-slug.md`.
   - **Other repos:** work on a fresh branch or isolated git worktree off `origin/<default>`.
     Follow that repo's `AGENTS.md`, templates, and formatting conventions. Strip all private,
     personal, employer/customer, and local-path references.
   - **Hygiene rules:**
     - Shorten commit SHAs to 7-8 characters in prose so they do not trip long-hex leak rules.
     - Never write secrets, tokens, UUIDs, conversation IDs, real emails, or non-loopback IPv4s.
     - Write LF line endings (`\n`) to avoid cross-platform whitespace failures.

3. **Validate and ship.**
   - **Default repo:** inspect `git status --short` first so you do not stage unrelated dirty
     files from concurrent sessions. Run staleness and leak checks:
     - `leak_check.py` must pass (`exit 0`). Never bypass it. If a local denyword triggers,
       rewrite neutrally without echoing or probing the matched term in chat.
     - If `stale_check.py` fails *only* on unrelated pre-existing overdue notes, verify your new
       note's review fields are valid, report the overdue notes without silently editing them, and
       commit/rebase/push only this thread's touched files.
     - Handle concurrent push races with `git pull --rebase --autostash origin <default>` before
       retrying the push once.
     - Run `search_refresh_cmd` (if configured) after pushing.
   - **Other repos:** run each repo's own leak checks, unit tests, and generators/validators.
     Push the branch and open a PR (on Windows PowerShell, pass an ASCII-only `--body-file` to
     avoid quoting/encoding bugs, then delete the temp file). Link the PR/commit from the default
     repo's lesson note. Never auto-merge.

4. **Optional archive (only if requested).**
   - Only when `archive_when_requested` is `true` and the user explicitly asked to archive the
     thread or session, archive it *after* all writes, pushes, and PRs succeed.

5. **Report.**
   - Print a compact summary table: `Artifact | Repo / Path | Commit or PR | Status`.
   - Below the table, list any unrelated overdue notes noticed, any deferred PRs awaiting user
     confirmation, and archive status (if requested).

## Guardrails

- Never leak private notes, personal context, local user paths (`%USERPROFILE%`, `$HOME`
  placeholders only), secrets, or employer/customer details into public repos, commits, or PR
  descriptions.
- Never echo or probe matched local denywords in chat.
- Never invent steps, results, commands, or sources that were not observed in the thread.
- Never auto-merge PRs or archive a conversation unless the user asked.
