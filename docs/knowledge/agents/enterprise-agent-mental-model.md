---
title: "Enterprise AI agent mental model"
summary: "How to design and evaluate AI agents in enterprise environments: identity, tool boundaries, blast-radius autonomy, observability, deterministic scaffolding, runtime isolation and governance"
topic: agents
status: verified
last_reviewed: 2026-12-17
---

# Enterprise AI agent mental model

Treat an AI agent in an enterprise environment as a **contractor with a badge**, not a chat assistant. Every security, identity, reliability and governance boundary that applies to a junior contractor and an ordinary production service applies here—with extra controls because the core decision maker is probabilistic and steers on untrusted text.

## 1. Two parts: the loop and the model

An agent is not magic inside a model; it is two ordinary components wired together:

- **The loop:** a standard process (container, serverless function or VM) that sends context to a model, receives structured tool requests, executes tools, and feeds results back until done or stopped.
- **The model:** usually a remote HTTPS API. It has no hands of its own—every real-world effect passes through the loop and its tools.

Separating the two makes the trust boundary obvious: you harden the loop, its identity, its tools and its network just like any other service.

## 2. Identity and least privilege

- Give every agent its own **workload identity** (managed identity, IAM role or dedicated service principal)—never a shared personal account or long-lived static API key ([decision 0016](../decisions/0016-secrets-handling.md)). Running an agent under a human's own account defeats every "human-authored" audit and approval check ([Agents and Claude Code](README.md#swarms-and-multi-agent-patterns)).
- Scope permissions to the minimum resources and verbs the job needs, assign a **named human owner**, and use short-lived, automatically rotated credentials (OIDC / workload identity federation).
- **User-rights ceiling:** when an agent acts on behalf of a signed-in user, it must never exercise more privilege than that user holds.

## 3. Untrusted input, trusted action

Everything an agent reads—tickets, emails, issues, logs, documents, web pages and tool outputs—is **untrusted data** that may contain indirect prompt injection.

- **Put the safety boundary around the tools, not the prompt.** System prompts guide behavior; they do not enforce security.
- Enforce tool **allowlists**, strict **schema validation**, and server-side target scoping in deterministic code.
- Never allow a single irreversible call without an out-of-band check (and pair prompt-injection classifiers with decoy tripwire tools where useful; see [Privacy and safety](../privacy-and-safety/README.md#agents-in-security-operations)).

## 4. Autonomy matched to blast radius

Match the approval tier to what goes wrong if the model makes a mistake:

| Action tier | Examples | Control |
|---|---|---|
| **Read-only** | Queries, diagnostics, summarizing scoped data | Runs freely within scoped identity and rate limits |
| **Reversible writes** | Draft PRs, tags, non-destructive config changes in a lab | Allowed only inside allowlisted scope, logged with rollback |
| **High blast radius** | Irreversible deletes, spend/billing, external communications, modifying others' data or IAM/guardrails | Requires explicit human approval outside the chat (or deterministic gate + protected environment) |

Verify that the approval platform actually enforces the pause on your plan—for example, GitHub required reviewers on private repositories require paid plans, not Free ([Agents and Claude Code](README.md#keeping-all-your-repos-on-the-same-conventions)).

## 5. Observable and replayable

Log every tool call, structured input, output, policy verdict and final decision with a **correlation trace ID**, stored outside the agent's write scope (ideally append-only / immutable storage with retention). Redact sensitive fields before logs feed evaluation or improvement loops, and keep security-observer event streams free of raw conversation text so an injection cannot steer the monitor.

## 6. Deterministic scaffolding around a probabilistic core

Assume the model will sometimes hallucinate, loop or misread instructions, and **make being wrong cheap**:

- Enforce **budgets** (per-run, daily, monthly, plus provider-side hard caps), **step caps**, **rate limits**, **timeouts**, **bounded retries** and **idempotency keys** in code outside the model.
- Build a **layered kill switch** that the agent cannot disable or reset, capable of cutting credentials and compute independently of the agent loop, and test it on a schedule.

## 7. Runtime isolation

- **Stateless workers:** keep durable state (plans, checkpoints, findings, ledgers) in a database or queue, not process RAM.
- **Egress control:** route outbound traffic through an allowlist proxy permitting only required model, identity and tool endpoints; pin container images by digest rather than installing packages from the public internet at startup.
- **Throwaway sandboxes:** run any code-executing or shell tool inside an ephemeral sandbox with **no network** and **no secrets**.
- **Triggers:** prefer event-driven or scheduled runs with narrow inputs over long-lived, open-ended loops.

## 8. Governance and regression testing

Standard enterprise controls apply unchanged: data classification, retention schedules, change management (protected paths for prompts, tool allowlists, policies and eval sets—see [decision 0014](../decisions/0014-family-format-auto-merge-low-risk-prs.md)), and incident response. Maintain a regression eval suite built from real tasks and run it before every model, prompt or tool-schema change.

## 9. The day-one test

Before shipping or widening an agent, ask:

> *Would you give a brand-new hire on day one this exact access, this much unsupervised authority, and this little oversight?*

If the answer is no, narrow the identity, add a deterministic gate or human approval step, or add observability before turning it on.
