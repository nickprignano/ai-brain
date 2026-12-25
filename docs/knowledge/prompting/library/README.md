---
title: "Prompt library"
summary: "Reusable, generalized prompts for the work and research we do: paste one, fill its placeholders, run it"
topic: prompting
status: verified
last_reviewed: 2026-10-19
---

# Prompt library

Prompts that Claude wrote for real work in this family and that are worth using again, each
generalized: the specifics are replaced by `{{PLACEHOLDERS}}`. Copy the fenced block from a page,
fill in the placeholders and paste it where the page says. The rest of the
[prompting](../README.md) page holds the lessons; this folder holds the prompts themselves.

Unlike topic pages, each prompt has its own file, so a prompt can be linked, copied and revised on
its own. Each page's **Run so far** line says whether the prompt has been used in a real run as written,
only as a close earlier version, or not yet. `status` keeps its usual meaning: the page's facts
(the decisions and rules it cites) have been checked.

## Prompts

| Page | What's in it | Status |
|---|---|---|
| [Prompt: Add an AGENTS.md to a repo](add-agents-md.md) | Has Claude give a repo an AGENTS.md with its guardrails and the four change rules, and make CLAUDE.md import it (decision 0020) | verified |
| [Prompt: Adopt a hub decision in a sibling project](adopt-family-decision.md) | Asks a sibling project to record a hub decision as its own copy, install the machinery from the hub's export and pilot it | verified |
| [Prompt: Apply red-team findings in another project](apply-red-team-fixes.md) | Hands a red-team findings file to the project that owns the design, to fix, accept or dispute each finding through pull requests | verified |
| [Prompt: Back up a Claude project's setup as a note](back-up-project-setup.md) | Has a Claude project describe its own setup (instructions, repos, model, scheduled tasks, connectors) as one linked note, with secrets, IDs and private data left out | verified |
| [Prompt: Summarize the weekly KB digest](digest-summary.md) | Has a scheduled Claude routine turn the raw kb-digest issue into the handful of changes that matter, read from the sources, and open one PR of KB adds | verified |
| [Prompt: Draft and audit an enterprise AI agent mental model](enterprise-agent-mental-model.md) | Maps a project's real agent setup across 11 layers into a private audit note, drafts a public-safe KB concept map, red-teams it, and runs closeout | verified |
| [Prompt: Finisher loop](finisher-loop.md) | Has Claude sweep open PRs, handoffs and threads across the owner's repos and post one numbered list of what waits on them, answerable from chat | verified |
| [Prompt: Structured GitHub PR code review](github-pr-review.md) | Runs a read-only, line-number-annotated review of a public PR diff with strict untrusted-data framing and fenced JSON findings | verified |
| [Prompt: Draft a handoff issue for another project](handoff-issue.md) | Has the sending project turn an ask into a decision-0012 handoff issue in the receiving repo, waiting for the owner's label | verified |
| [Prompt: Make a static web game installable](installable-web-app.md) | Has Claude turn a no-build static web app or canvas game into an installable app that plays offline on iPhone, iPad and Android, with tests and a manual device checklist | verified |
| [Prompt: Survey a tool landscape for the KB](landscape-survey.md) | Has Claude survey open-source and vendor tools in an area, check licences and dates, red team the result and add it to the KB | verified |
| [Prompt: Measure a script before rewriting it](measure-before-rewrite.md) | Has a coding agent pin a script with golden tests, benchmark and profile it, try cheap fixes and write a decision record before any language rewrite | verified |
| [Prompt: Fold in work done while Claude was away](offline-plan.md) | Has Claude read the findings notes the owner wrote while off Claude, propose where each belongs, and fold them in after one yes | verified |
| [Prompt: Move sensitive OneNote notebooks to markdown safely](onenote-to-markdown.md) | Has an organization-approved Claude walk you through backing up, converting with onenote-md-exporter and verifying OneNote notebooks, with no data lost or leaked | verified |
| [Prompt: Outside review request](outside-review.md) | Has a thread write one self-contained file for another company's assistant to review a high-stakes design, then triage the reply | verified |
| [Prompt: Park an idea for later](park-an-idea.md) | Has Claude file a researched side idea as one note in the owner's private parked-ideas folder, with findings, why it's parked and when to revisit | verified |
| [Prompt: Standing instructions for a Claude project](project-instructions.md) | Project-instruction lines the owner pastes into a new Claude project: model, red team, closeout, handoffs and guardrails | verified |
| [Prompt: Red team a design or decision](red-team.md) | Has a second model attack a design, spec or decision record, returning numbered findings with severity, a fix and what's acceptable as is | verified |
| [Prompt: Act on a repo conventions audit](repo-audit.md) | Has Claude turn the owner's pasted repo-audit summary into a numbered fix list: settings fixes the owner runs, handoff issues for file drift | verified |
| [Prompt: Research how a project could use a set of tools](research-proposal.md) | Research-and-proposal only: evaluates candidate tools against a project's real architecture and threat model and returns a ranked recommendation | verified |
| [Prompt: Start an outside agent on a sandbox task](sandbox-task.md) | Starts another vendor's coding agent on one task in a 2ndbrain sandbox repo: rules first, public inputs only, one finding file and a pull request | verified |
| [Prompt: Near-zero-cost controls for AI use on managed desktops](secure-ai-use-on-managed-desktops.md) | Has Claude design the cheapest controls for staff AI use on a managed virtual desktop fleet, from tools already licensed, with a pilot plan and a red team | verified |
| [Prompt: Set up a brand profile in a repo](set-up-brand-profile.md) | Has a project write brand/profile.json from the brand files its repo already has, with a test that keeps it equal to the stylesheet | verified |
| [Prompt: Thread closeout](thread-closeout.md) | The closeout a thread runs before its final reply: lessons to the project KB, and to shared or private layers only after the owner's yes | verified |
| [Prompt: Work the handoffs](work-the-handoffs.md) | Has a receiving project check its repos' handoff issues and pick up the live ones, following decision 0012's pickup rules | verified |

## Using a prompt

- **Fill every placeholder.** A `{{NAME}}` left in a pasted prompt is a bug. Optional lines are
  marked `[optional: ...]`; delete them or fill them in.
- **Across projects, send it as a handoff issue.** When the prompt is for another Claude project,
  put it in the "The ask" section of a `handoff` issue in that project's repo
  ([decision 0012](../../decisions/0012-family-format-handoff-issues.md)) instead of pasting it
  into its chat. [Draft a handoff issue](handoff-issue.md) does the wrapping.
- **The output is public when the repo is.** The [guardrails](../../../guardrails.md) apply to
  what goes in a placeholder: no employer, customer or private-project names, and nothing from a
  private app or a real user.

## Adding a prompt

When a thread writes a prompt that will be useful again, add a generalized copy here in the same
pull request as the work, or the next one:

1. Make it stand alone: the reader has only this prompt, not the conversation that produced it.
2. Replace every specific with a `{{PLACEHOLDER}}` in capitals, and keep the shape of the ask:
   the goal, the hard rules, what to deliver and where it goes. Drop dates and numbers that only
   mattered once.
3. Copy the layout of an existing page: front matter (`topic: prompting`), **Use when**,
   **Paste into**, **Run so far**, a placeholder table with a made-up example per row, the prompt
   in a ` ```text ` block, and notes on what made it work.
4. Check it against the [guardrails](../../../guardrails.md): no employer, customer or
   private-project names, no account IDs, domains or emails, no secrets, and nothing from a
   private app, a real user or a private layer.
5. Add a row to the table above and run `python3 scripts/leak_check.py`.

If a prompt already here covers the job, improve that page instead of adding a near copy.
