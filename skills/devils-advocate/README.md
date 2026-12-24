# devils-advocate: Socratic sparring without ghostwriting

A generalized, public-safe skill for research and technical-writing sparring. It challenges an
author's arguments, evidence boundaries, falsifiers, and reading notes before the author freezes
a human-written draft (`own-draft:`), without writing prose or summarizing unread sources. The
skill itself is [SKILL.md](SKILL.md).

## Why separate sparring from drafting

When an AI assistant helps draft early, it tends to smooth over weak logic, invent confident
transitions, and blur authorship. Keeping the assistant strictly in a Socratic, adversarial role
until an `own-draft:` commit exists gives you rigorous pushback while keeping the reading,
reasoning, and prose unmistakably yours.

## Install

1. Copy [SKILL.md](SKILL.md) into your workspace or global skills directory (for example
   `.agents/skills/devils-advocate/SKILL.md`, `~/.gemini/skills/devils-advocate/SKILL.md`, or
   `~/.claude/skills/devils-advocate/SKILL.md`).
2. Update the `Settings` block in `SKILL.md` with your project's paths for drafts, optional
   tracker/source lists, author reading notes, and pre-publication checklist.
3. Ask the assistant to run a `devils-advocate` round on a topic or draft (voice interview,
   falsifier stress-test, reading-note interrogation, or pre-freeze check).
