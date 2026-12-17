---
title: "Prompt: Draft and audit an enterprise AI agent mental model"
summary: "Maps a project's real agent setup across 11 layers into a private audit note, drafts a public-safe KB concept map, red-teams it, and runs closeout"
topic: prompting
status: verified
last_reviewed: 2026-12-17
---

# Prompt: Draft and audit an enterprise AI agent mental model

**Use when** you want to build or refresh a public-safe reference mental model for enterprise AI agents (covering both API/tool agents and computer-use agents), audit what a project runs today against all 11 layers, red-team the draft, and capture the public and private halves cleanly.

**Paste into** a session working in the target project repo.

**Run so far:** once, on an infrastructure-operations project (2026-12-17), using a stronger distinct model for the independent red team. The red team caught 7 concrete gaps including pre-inference CUA screenshot secret leakage, diagram control-plane bypasses, User ∩ Agent ACL intersection, RDP/IMDS desktop escapes, MCP tool-manifest rug pulls, and non-idempotent CUA retries.

## Placeholders

| Placeholder | What goes in | Example |
|---|---|---|
| `{{PROJECT}}` | The project or agent stack to audit privately | example/tool-repo |
| `{{SHARED_KB}}` | The public shared AI KB | example/hub (`docs/knowledge/agents/`) |
| `{{PRIVATE_LAYER}}` | The owner's private notes repo (uncommitted until approved) | the private notes repo |
| `{{RED_TEAM_MODEL}}` | Stronger/different model to run the independent red team | a stronger model different from the author's |
| `{{EXTRA_CONTEXT}}` | Optional domain focus or constraints | Focus on disposable virtual desktops for CUA and protected environments for approvals |

## The prompt

```text
Draft one comprehensive KB entry: "Mental model and concept map for enterprise AI agents (API/tool
agents and computer-use agents)" in {{SHARED_KB}}'s family format. Keep the KB entry public-safe:
general AI research only, no employer, customer, tenant or private-project specifics. Put anything
specific to {{PROJECT}}'s setup in a separate private note for {{PRIVATE_LAYER}}, uncommitted.

First, inspect what {{PROJECT}} runs today and classify each of the 11 layers below as in place,
partial, missing, or unknown (never guess when live cloud or directory state cannot be verified
directly). Put that mapping in the private {{PRIVATE_LAYER}} note only, never in the public KB.

Structure the public KB entry as:
1. One-paragraph core model: an agent is a contractor with a badge—a loop (ordinary process) plus
   a model (usually a remote API), with durable state kept outside the worker.
2. Concept map as a Mermaid diagram and an 11-layer table covering: identity and access, inputs and
   trust, tools and action surface, autonomy and approvals, runtime and isolation, state and
   memory, orchestration, observability and audit, evaluation and change control, cost and
   reliability, and governance.
3. Section on what changes for computer-use agents (environment boundary, login identity and
   per-requester checks, visual injection, app/URL approvals, pre-inference secret isolation, video
   audit trail, and preferring APIs over UI actions).
4. Common failure modes and anti-patterns.
5. A 10-question readiness checklist before production covering all 11 layers, ending with the
   day-one-hire test.
6. Open questions and what has not been verified.

[optional: {{EXTRA_CONTEXT}}]

Then run an independent review with {{RED_TEAM_MODEL}}, apply the findings, and run closeout:
propose one batch table (project KB, {{SHARED_KB}}, and {{PRIVATE_LAYER}}) and wait for approval
before any files are changed. Tell me what was recorded where.
```

## Notes

- **Split public and private outputs up front.** Auditing the current setup privately first keeps the general mental model grounded while ensuring zero internal details reach the public KB.
- **Record the actual reviewer model.** If the named red-team model is unavailable in the runtime, state which model ran instead so review provenance stays clear.
- **Tie readiness checks to all 11 layers.** Calling out memory, orchestration, and governance explicitly keeps checklists from focusing only on identity and tools.
