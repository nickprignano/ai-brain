---
title: "Knowledge base"
summary: "What this knowledge base is, how it's organised, and how to add to it safely"
topic: overview
status: verified
last_reviewed: 2026-12-20
---

# Knowledge base

What we've learned building with AI APIs, agents and tooling: findings, gotchas, fixes with
versions, and the decisions behind them. Everything here is plain Markdown so people, editors and
AI agents (for example via [`tobi/qmd`](https://github.com/tobi/qmd) or Obsidian) can read and
search it directly.

This is a living document set. When something new is learned, add it to the topic page it
belongs to instead of starting a new file.

## Index

| Page | What's in it | Status |
|---|---|---|
| [claude-api/](claude-api/README.md) | Models and model choice, prompt caching, rate limits, spend and keys per app, refusals and fallbacks | verified |
| [agents/](agents/README.md) | Claude Code, cloud sessions, MCP servers, skills, sub-agents and guardrails for agents that act | verified |
| [agents/enterprise-agent-mental-model.md](agents/enterprise-agent-mental-model.md) | Reference mental model, 11-layer concept map, computer-use differences, failure modes, and 10-question production readiness checklist for enterprise AI agents | partial |
| [agents/machine-checked-code.md](agents/machine-checked-code.md) | Proof assistants and verification-aware languages (Lean, Rocq, Dafny, Verus, F*), lighter checkers, how a checker makes AI output trustworthy, and Lean for science | partial |
| [agents/cpu-only-hybrid-rag.md](agents/cpu-only-hybrid-rag.md) | What qmd is, the CPU-only OSS RAG stack, the three-layer hybrid pattern for docs plus structured cloud-estate snapshots, and security, integrity, and eval gotchas | partial |
| [prompting/](prompting/README.md) | System prompts, audience-specific prompts and structured output that held up in real apps | verified |
| [prompting/library/](prompting/library/README.md) | Reusable, generalized prompts for the work and research we do: paste one, fill its placeholders, run it | verified |
| [evals/](evals/README.md) | Testing features built on LLMs: unit tests for guardrails, LLM-as-judge and regression checks | plan |
| [privacy-and-safety/](privacy-and-safety/README.md) | Keys and secrets, prompt injection, local-only designs, building AI features for kids, teen games (gambling, brain-training claims), and AI safety tools | verified |
| [privacy-and-safety/ai-gateway-walkthrough.md](privacy-and-safety/ai-gateway-walkthrough.md) | Build a toy AI gateway (mitmproxy, LiteLLM) to see TLS inspection, recognition, redaction and logging; its limits; and the Dec 2026 market | partial |
| [platforms/](platforms/README.md) | Hosting AI apps: Workers (Access, key-holding deploys), Alexa skills, game rooms, installable web apps, app-wrapper sign-in, GitHub API, media GPUs and costs, ambient sound, posting to X | verified |
| [platforms/local-ai-hardware.md](platforms/local-ai-hardware.md) | What GPU, RAM and disk to buy for local LLM inference and fine-tuning on Windows, what runs on 8 GB today, and when renting beats buying (prices checked December 2026) | partial |
| [learning/](learning/README.md) | Courses, docs, cookbooks and people worth following to learn how to build with AI | verified |
| [troubleshooting/](troubleshooting/README.md) | Errors hit with the Claude API, SDKs, agents and AI tooling: symptom, cause, fix and source | verified |
| [decisions/](decisions/README.md) | Decision records (MADR): what was decided and why |  |

## How to add to it

Every change follows the [guardrails](../guardrails.md) and lands through a pull request:

- **A fact or gotcha:** add a bullet to the matching topic page. Say what happened, the fix, and
  the versions it applies to. Mark anything you haven't confirmed as *unverified*.
- **A known error:** add a row to [troubleshooting/README.md](troubleshooting/README.md).
- **A decision:** copy [decisions/template.md](decisions/template.md) to the next number. A
  decision stays `proposed` until the maintainer says yes. If a decision is reversed, write a new
  record and set the old one's status to `superseded by NNNN`.
- **A new topic:** only when it doesn't fit an existing page. Add a link to the index above.
- **Check before pushing:** run `python3 scripts/leak_check.py`. CI runs the leak check and
  `gitleaks` on every PR.

## Keep it public-safe

This repo is public, so nothing here may identify a real account or project. Before committing,
check that your change has none of the following:

- API keys, tokens, or account, org, workspace or project IDs
- Domain names, email addresses, internal hostnames or URLs
- IP ranges from a real network (use RFC 5737 documentation ranges or `10.x` examples)
- Prompts, transcripts or data from a private app or a real user
- Employer, customer or private-project names

Use placeholders such as `<api-key>`, `<workspace-id>` and `example.com`. Write lessons as general
advice, not as a story about a specific app or account. Published identifiers that are the same for
everyone, such as model IDs and API versions, are fine.
