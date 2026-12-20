---
status: accepted
date: 2026-12-20
decision-makers: [maintainer]
---

# 0023. Retire the custom KB framework in favor of plain Markdown and OSS tools

## Context and Problem Statement

Maintaining a bespoke Markdown CMS, federation engine, and template distribution pipeline inside
`ai-brain` grew to roughly 3× the size of the domain knowledge it served (~10k lines of scripts,
schemas, workflows, and template skeleton vs. ~3.4k lines of lessons and prompts). After unlinking
the sibling repositories ([0022](0022-unlink-sibling-repos.md)), the multi-repo federation stack,
weekly digest workflows, generated indexes, and custom hooks added maintenance friction and session
token overhead without delivering retrieval or evaluation benefits.

How should we operate this knowledge base going forward?

## Considered Options

- **Keep maintaining the custom KB framework** — continue running `scripts/kb/`, `template/`,
  `family.yaml`, `directives.yaml`, and the `kb-*` GitHub Actions workflows.
- **Retire the custom framework and keep a lean Markdown repo** — preserve all real knowledge,
  decision records, specs, and reusable skills, pair them with off-the-shelf local tools
  (`tobi/qmd` for local hybrid search/MCP and official Obsidian Agent Skills for editing/clipping),
  and keep only `gitleaks` plus a standalone `scripts/leak_check.py` in CI.
- **Archive `ai-brain` completely** — drop the public reference repository.

## Decision Outcome

Chosen option: **"Retire the custom framework and keep a lean Markdown repo"**, because plain
Markdown keeps every lesson and prompt portable and human-readable while delegating retrieval and
vault ergonomics to mature open-source tools. Security guardrails stay enforced with zero external
Python dependencies.

### Consequences

- Good, because ~10k lines of custom scripts, schemas, template exports, hooks, and redundant
  workflows are gone; contributors edit plain Markdown directly.
- Good, because local hybrid search and MCP retrieval work across the Markdown files with zero API
  token cost via `tobi/qmd`.
- Good, because `gitleaks` and `scripts/leak_check.py` continue to guard public safety on every PR
  and push.
- Bad, because generated index tables and `llms.txt` are no longer rebuilt automatically; index
  pages are updated by hand when a new top-level topic or ADR is added.
- Neutral, because historical decisions (`0001`–`0022`) remain in place as records of how the repo
  evolved.
