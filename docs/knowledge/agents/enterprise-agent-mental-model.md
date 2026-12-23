---
title: "Mental model and concept map for enterprise AI agents (API/tool agents and computer-use agents)"
summary: "Reference mental model, 11-layer concept map, computer-use differences, failure modes, and 10-question production readiness checklist for enterprise AI agents"
topic: agents
status: partial
last_reviewed: 2026-12-22
---

# Mental model and concept map for enterprise AI agents (API/tool agents and computer-use agents)

Treat an AI agent in an enterprise environment as a **contractor with a badge**, not a chat assistant. Architecturally, an agent is two ordinary components wired together: a **loop** (an ordinary process—container, serverless function or VM—that sends context to a model, validates and executes tool requests, and feeds results back) and a **model** (usually a remote API called over HTTPS that has no direct hands of its own), while **durable state** (plans, checkpoints, memory, queues and audit records) lives outside the worker in a database or queue so the loop stays stateless, restartable and governable like any production service (with stateful computer-use desktops treated as isolated, disposable execution environments rather than part of the worker).

## Concept map

### Architecture and trust boundaries

```mermaid
flowchart TD
  Trigger["7a. Triggers (Event, Schedule, On-Demand)"] --> KillSwitch["4b. Fail-Closed Kill Switch (External, Independent)"]
  Identity["1. Identity & Access (Workload ID, Least Privilege, OBO, Short-Lived Creds, Owner)"] --> Loop["5. Runtime Loop (Stateless Container / Serverless / VM)"]
  Inputs["2. Untrusted Inputs (Tickets, Email, Web, Docs, Screen, Tool & Subagent Output)"] --> Screen["2b. Input / Output Screening & Data Classification"]
  Screen --> Loop
  KillSwitch --> Loop
  Loop --> Scaffold["10. Cost & Reliability (Pre-Call Budgets, Step Caps, Timeouts, Retries)"]
  Scaffold <-->|"HTTPS (Egress Allowlist)"| Model["Remote Model API (Probabilistic Core)"]
  Scaffold --> Auth["4a. Policy, Blast-Radius Gate & Out-of-Band Approvals (Plan-Hash Pinned)"]
  KillSwitch --> Auth
  KillSwitch --> Model
  Auth -->|"Typed API / MCP / No-Net Sandbox"| ApiTools["3a. API Tools, Pinned MCP & Ephemeral Code Sandbox"]
  Auth -->|"UI Actions (Screen / Mouse / Keyboard)"| CuaEnv["3b. Computer-Use Environment (Disposable Non-Persistent VDI/Desktop)"]
  Auth -->|"Attenuated Scope"| MultiAgent["7b. Multi-Agent Orchestration (Caller Auth & Delegation Limits)"]
  Loop <-->|"ACL-Filtered & Provenance-Tagged"| State["6. State & Memory (Context, Short/Long Memory, RAG, Idempotency)"]
  ApiTools -->|"Untrusted Output"| Screen
  CuaEnv -->|"Masked Frames & Output"| Screen
  MultiAgent -->|"Structured Claims (Untrusted)"| Screen
  State -->|"Retrieved Passages (Untrusted)"| Screen
  Loop --> Obs["8. Observability & Audit (Traces, Tool Logs, Masked CUA Video, Immutable Retention)"]
  Model --> Obs
  Auth --> Obs
  ApiTools --> Obs
  CuaEnv --> Obs
  Eval["9. Eval & Change Control (Real-Task Regressions, Versioning, Canary / Rollback)"] -.-> Loop
  Gov["11. Governance (Owner, Risk Review, Compliance, IR, Vendor DPA / Residency)"] -.-> Identity
  Gov -.-> Inputs
  Gov -.-> Model
  Gov -.-> Auth
  Gov -.-> State
  Gov -.-> Obs
```

### The 11 layers

| Layer | Core concepts | What enforces it (not the prompt) |
|---|---|---|
| **1. Identity and access** | Workload identity (managed identity / IAM role), least privilege, on-behalf-of (OBO) intersection, short-lived rotated credentials (OIDC/WIF), named human owner | IdP/IAM roles, Conditional Access, zero static API keys ([decision 0016](../decisions/0016-secrets-handling.md)), separate machine identity so audit distinguishes agent from owner ([Agents and Claude Code](README.md#swarms-and-multi-agent-patterns)), and **User ∩ Agent intersection** across APIs, RAG indexes and memory |
| **2. Inputs and trust** | Untrusted data vs. trusted instructions, direct/indirect/visual prompt injection, data classification | Treat every external ticket, email, web page, tool output, retrieved RAG chunk, subagent claim and screen pixel as untrusted data; classify before egress to remote models; use injection classifiers as a layer and decoy tools only as **alarms/tripwires, never as standalone preventive controls** ([Privacy and safety](../privacy-and-safety/README.md#agents-in-security-operations)) |
| **3. Tools and action surface** | Typed API tools, MCP servers, code execution, computer use (screen, mouse, keyboard) | Per-agent tool allowlists, strict JSON schema validation, server-side target scoping, `--read-only` MCP where writes aren't needed, **MCP server/tool-manifest pinning** (hash of `tools/list` plus tool-description injection screening to block rug pulls), and ephemeral code sandboxes with no network, no host `.git` bind mounts, and size-bounded sanitized stdout |
| **4. Autonomy and approvals** | Autonomy levels, blast-radius tiers (read-only free, rate-capped reversible writes logged, high-impact human-approved), human-in-the-loop (HITL), layered fail-closed kill switch | Out-of-band approval gate (protected environment / ITSM / change gate—never "confirm in chat") with **cryptographic plan-hash pinning and execution-time precondition re-checks** (TOCTOU defense); verify the approval platform enforces the pause on your plan tier ([decision 0016](../decisions/0016-secrets-handling.md)); independent, capability-removing **fail-closed** kill switch covering every spending/acting path (gateway, queues, subagents, CUA session/cookie revocation) |
| **5. Runtime and isolation** | Container / serverless / VM, throwaway code sandboxes (no network, no secrets), disposable desktops (non-persistent VDI/AVD), egress allowlists, secrets handling | Stateless worker compute, digest-pinned container images (no runtime `pip install` or unpinned tarball fetches), egress allowlist proxy, zero secrets in prompt or sandbox env, and ephemeral non-persistent desktops wiped after every task with IMDS (`169.254.169.254`), lateral RFC1918, local shells and RDP redirection blocked |
| **6. State and memory** | Context window, short-term vs. long-term memory, RAG and knowledge sources, idempotency, resumability | External DB/queue for plans and checkpoints, **API idempotency keys** on side effects (never blind retries on non-idempotent UI actions), User ∩ Agent ACL filtering on RAG/memory reads, and provenance/trust tags so retrieved or remembered text can never elevate to system policy |
| **7. Orchestration** | Single agent vs. multi-agent, agent-to-agent (A2A) trust, delegation limits, triggers (event, schedule, on-demand) | Default to a single agent; when delegating, authenticate every caller, enforce **per-hop scope attenuation** (a worker cannot inherit broader write rights than its slice), cap fan-out depth/breadth, and treat subagent structured claims as untrusted data subject to strict schema bounds |
| **8. Observability and audit** | Distributed traces, structured tool-call input/output logs, screenshots/video for computer use, replayability, retention | Correlation trace ID across trigger, model, tool, approval and outcome steps; write logs to append-only/immutable storage outside the agent's write/delete scope; mask secrets/keystrokes before logging or inference; keep security-observer event streams free of raw conversation text |
| **9. Evaluation and change control** | Regression suites on real tasks, model and prompt versioning, canary and rollback | Protect prompts, tool allowlists, policies and eval sets in Git via branch rulesets, `CODEOWNERS` paired with a separate machine identity for agent PRs, and explicit auto-merge deny globs covering `*.yaml`, `*.yml`, prompts, allowlists and evals; run real-task regression evals before every model, prompt or tool-schema change; canary rollout with fast rollback |
| **10. Cost and reliability** | Token and step budgets, timeouts, bounded retries, latency, failure modes | Deterministic code enforces **pre-call budget reservation** (including multimodal/CUA frame tokens and retries) against per-run/daily/monthly caps, backed by **prepaid provider balances (auto-top-up off) or inline gateway enforcement** where providers lack hard per-key caps ([decision 0016](../decisions/0016-secrets-handling.md)); enforce max loop steps, timeouts, circuit breakers, and non-retrying or idempotent mutations |
| **11. Governance** | Named ownership, risk review, compliance, incident response, vendor and data-residency considerations | Apply standard enterprise lifecycle controls: data-classification sign-off, retention schedules, vendor DPA and zero-data-retention (ZDR) terms, regional endpoint pinning, and drilled incident response including periodic kill-switch exercises |

## What changes for computer-use agents

API and MCP agents operate through narrow, typed verbs. Computer-use agents (CUAs) view rendered pixels and drive mouse and keyboard input. That shifts the control plane from tool schemas to the execution environment:

- **The screen is the tool, so the boundary moves to the environment.** You cannot enforce fine-grained JSON parameter validation when the tool is `click(x, y)` and `type(text)`. Containment must live in the OS image, disposable non-persistent VDI/AVD host pool, network egress allowlist proxy, browser policy and target application RBAC—explicitly disabling RDP drive/clipboard/printer/COM redirection, blocking local shells (`Win+R`, PowerShell), browser DevTools (`F12`), `file://` URLs, cloud IMDS (`169.254.169.254`) and RFC1918 lateral movement.
- **Real login identity applies—and needs confused-deputy protection.** A CUA signs into a desktop and target apps as a real directory/SSO identity. Use a dedicated, minimally scoped non-human account (never an administrator's daily account), enforce Conditional Access pinned to the isolated desktop subnet, and run a **per-requester entitlement check** before dispatching tasks on any shared CUA identity so User A cannot use the CUA to access User B's records.
- **Injection can come from anything on screen.** Banner ads, email previews, chat toasts, document tooltips, browser bookmarks, OS popups and untrusted PDFs all become visual prompt-injection vectors once rendered. Strip unnecessary apps, notifications, browsers and desktop chrome from the base image.
- **Approvals shift to app, URL and workflow boundaries.** Enforce hard allowlists on reachable apps and URLs, split read-only vs. write desktop pools, and require out-of-band human approval (with task-plan hash pinning) before launching a write-capable CUA task or crossing sensitive app boundaries (for example, moving from view-only screens to submit/export screens).
- **Pre-inference secret isolation and video as the audit trail.** Recording frames and input events is essential for forensics, but vaulting recordings after the fact does **not** protect secrets that already crossed `Loop <--> Model` in raw screenshots. Handle login and MFA **out-of-band** (brokered SSO or credential injection on a paused, unrecorded frame before the model sees the screen), mask password/secret fields in both screenshots and keystroke/input-event logs, enforce vendor ZDR, store audit video encrypted in an isolated vault, and pass only redacted, hashed outcome metadata back into downstream agent memory.
- **Lower reliability, higher cost and non-idempotency—prefer an API whenever one exists.** UI layouts drift, unexpected dialogs appear, visual loops burn far more tokens and latency than an API call, and clicking `Submit` has **no idempotency key**. Require deterministic pre/post-state UI verification and **zero blind retries** on CUA mutations. Treat CUA strictly as a fallback for legacy UI-only systems with no API, CLI or IaC path.
- **Contrast case — [`microsoft/UFO`](https://github.com/microsoft/UFO) (`v3.0.10`, MIT; UFO² arXiv `2504.14603`, UFO³ Galaxy arXiv `2511.11332`):** UFO illustrates both sides of enterprise CUA engineering. *Where it helps Layers 3 and 10:* pairing UI Automation with native application APIs (such as WinCOM exposed through local MCP servers) and speculative multi-action batching reduces visual-loop brittleness and cuts model calls. *Why wrapper and environment controls still decide safety (Layers 2, 3, 4, 5, 8):* UFO's own disclaimer notes that `SAFE_GUARD` relies on the model marking actions as `CONFIRM` (not an independent policy gate or sandbox), default configs attach a command-line executor alongside UI tools and send unredacted screenshots without fail-closed secret-field masking, and dynamic LLM-rewritten multi-device DAGs (`UFO³` Galaxy) conflict with out-of-band, plan-hash-pinned human approvals.

## Common failure modes and anti-patterns

1. **Over-broad credentials:** Giving an agent a human admin's token, standing Contributor rights, tenant-wide Graph access, or an unpartitioned shared service account turns a single mistake into a broad incident.
2. **Reading untrusted content while holding write or exfiltration paths:** Letting one loop ingest untrusted tickets, emails, web pages or screen content while holding direct write tools—or chaining a confidential read into an allowlisted egress URL/draft ("capability chaining")—makes indirect prompt injection immediately exploitable.
3. **No independent, fail-closed kill switch:** An in-process stop flag, a fail-open flag check, or a switch the agent can edit fails precisely during runaway loops, compromise, queued retries, or active CUA sessions with live browser cookies.
4. **Missing or self-modifiable logs:** Logging only final answers (or storing logs where the agent can edit/delete them) makes replay and incident response impossible.
5. **Persistent sessions and desktops:** Reusing long-lived containers, host `.git` bind mounts, or persistent VDI desktops lets cached cookies, tokens, downloaded files and poisoned state bleed across tasks and users.
6. **Secrets visible in screenshots, keystroke logs or tool environments:** Typing passwords into model-visible CUA frames, logging unmasked keystrokes, or exposing keys in shell-readable environment variables leaks secrets into model context, vendor retention buffers and audit video.
7. **Unpinned or unverified approval gates and MCP servers:** Assuming an approval gate pauses without testing it on the actual platform plan, failing to pin a plan hash and re-check live preconditions (TOCTOU), or trusting unpinned remote MCP servers whose tool descriptions or schemas can mutate post-approval ("rug pulls").

## 10-question readiness checklist before production

1. **Identity & User ∩ Agent ceiling (Layers 1, 6):** Does the agent run under its own least-privilege workload identity with short-lived credentials and a named human owner—and is User ∩ Agent privilege intersection enforced across APIs, RAG, memory and (for CUA) per-requester dispatch checks?
2. **Tool, MCP & runtime containment (Layers 3, 5):** Are tools, targets and parameters bounded by deterministic allowlists, JSON schemas, pinned MCP manifests and networkless ephemeral sandboxes (no host `.git` bind mounts)—or, for CUA, by a disposable non-persistent desktop with hardened OS/RDP/IMDS blocks and app/URL allowlists?
3. **Untrusted input & capability-chain isolation (Layers 2, 3, 5):** Against indirect or visual prompt injection, have you audited *multi-step capability chains* (not just single calls), blocked toxic read-plus-write/egress combinations, and routed outbound traffic through an egress allowlist proxy?
4. **Approval enforcement & TOCTOU safety (Layer 4):** Do irreversible, spend-bearing, external and cross-user actions require out-of-band human approval with cryptographic plan-hash pinning and live precondition re-checks—and have you verified the platform enforces the pause on your plan tier?
5. **Fail-closed kill switch (Layer 4):** Can an operator or external monitor fail-closed every acting and spending path (gateway, subagents, queues, fallback calls, CUA host quarantine and cookie/session revocation) without the agent's cooperation, and has that drill passed end to end?
6. **State, memory & orchestration bounds (Layers 6, 7):** Is durable state outside worker RAM, are RAG and memory entries provenance-tagged against poisoning, and do multi-agent calls enforce caller auth, per-hop scope attenuation and fan-out depth/breadth caps?
7. **Observability & pre-inference secret isolation (Layer 8):** Do runs emit correlated trace IDs and tamper-resistant logs outside agent write scope—and for CUA, is login/MFA handled out-of-band with keystroke and secret-field masking so credentials never appear on model-visible frames or logs?
8. **Deterministic cost & reliability limits (Layers 6, 10):** Are pre-call budget reservations (covering multimodal/CUA frames and retries), prepaid or gateway hard spend limits, step caps, rate limits, timeouts, and API idempotency keys (or CUA pre/post-state verification with zero blind retries) enforced in code?
9. **Change control, evals & governance (Layers 9, 11):** Are prompts, allowlists, policies and evals protected in Git with real-task regression evals before every change, and have data classification, retention, vendor DPA/ZDR, regional residency and incident-response playbooks been signed off?
10. **The day-one-hire test:** Would you give a brand-new hire on day one this exact access, this much unsupervised authority, and this little oversight? If the answer is no, narrow the blast radius before shipping.

## Open questions and what has not been verified

- **OBO vs. decoupled human approval for enterprise SaaS/cloud ops:** Whether strict Entra/OAuth on-behalf-of delegation reduces net risk more than a decoupled read-only agent plus out-of-band human-approved write execution across multi-step workflows (*unverified* in head-to-head enterprise operations).
- **Classifier + decoy tripwire detection rates:** Real-world false-negative and false-positive rates when pairing prompt-injection classifiers with decoy MCP tools across production enterprise traffic (*unverified* at production scale).
- **CUA visual-injection defense accuracy:** Reliable, low-false-positive pre-inference screening of rendered screenshots for visual prompt injection (text inside images, UI chrome or low-contrast overlays) remains an open problem (*unverified*).
- **Long-term agent memory poisoning:** Automated provenance, quarantine and decay rules that stop subtly poisoned cross-session memory from steering actions weeks later are not settled (*unverified*).
- **Automated CUA video/frame PII redaction at scale:** Real-time, zero-miss redaction of incidental PII and secrets from CUA frames before inference and archival without breaking UI comprehension or forensic value needs practical benchmarking (*unverified*).
- **Agent-to-agent (A2A) authorization standards:** Cross-boundary token exchange and per-hop scope attenuation across multi-vendor agent graphs and enterprise-managed MCP authorization are still maturing (*unverified* for multi-vendor interoperability).
