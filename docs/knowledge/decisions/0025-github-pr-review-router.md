---
status: accepted
date: 2026-12-25
decision-makers: [maintainer]
---

# 0025. Local non-PAYG GitHub PR review helper over external-ai-router

## Context and Problem Statement

Maintainers want on-demand cross-family code reviews on public GitHub pull requests using existing
local CLI subscriptions without manually copying diffs into web chat, spending pay-as-you-go (PAYG)
API budget, or giving external AI CLIs access to GitHub credentials or local filesystem reads.
Bundling multi-round panel synthesis, PAYG overflow, and private-repository support into the first
version enlarges the attack and billing surface and inherits unresolved gaps inside `dispatch_ai.py`
(per-attempt `clean_env()` key scoping and static Round 2 peer headers in `build_reaction_prompt()`).

How should we ship a minimal, auditable GitHub PR review helper on top of
[`skills/external-ai-router/`](../../../skills/external-ai-router/SKILL.md) while staying aligned
with [guardrails.md](../../guardrails.md) and [decision 0017](0017-outside-review-for-high-stakes-work.md)?

## Considered Options

- **Option 1: Manual copy-paste into external web chat (decision 0017 status quo)** — zero code,
  but slow for multi-file diffs and lacks deterministic diff-hunk validation or output sanitization.
- **Option 2: Unattended GitHub Actions workflow** — runs automatically on PRs, but requires PAYG
  API keys (violating zero-new-spend preference) or self-hosted runners holding personal consumer
  OAuth credentials (unsafe on public/fork PRs and incompatible with consumer-plan terms).
- **Option 3: Local, non-PAYG, single-pass, public-repo-only CLI wrapper (`review_pr.py`)** — runs
  locally and interactively under the maintainer's own session with `gh`, dispatches strictly via
  `dispatch_ai.py --lane red-team --prompt-file` with zero `--file` arguments, an allowlisted child
  environment, explicit `cwd=<tmpdir>`, and runtime `tool_calls == 0` enforcement, validates
  findings deterministically, previews locally by default, and posts only `COMMENT` reviews after
  full-body HITL confirmation.
- **Option 4: Full-featured v1 bundling `--mode panel`, `--allow-payg`, and non-public repos** —
  adds cross-provider billing hazards, leaked PAYG keys across non-PAYG attempts, and un-delimited
  Round 2 peer prompt injection before `dispatch_ai.py` is hardened.

## Decision Outcome

Chosen option: **"Option 3: local, non-PAYG, single-pass, public-repo-only CLI wrapper (`review_pr.py`)"**,
because it delivers fast, zero-PAYG cross-family PR reviews with deterministic containment and zero
edits to `dispatch_ai.py` in Phase 1 and Phase 2.

### Explicit Guardrail & Decision Alignment / Departures

- **Guardrail 1 & Decision 0017 Step 4 (Public repositories only):** Phase 1 and Phase 2 fail
  closed on `PRIVATE`, `INTERNAL`, or unknown repository visibility. Supporting non-public repos
  requires a separate future decision record scoped strictly to verified zero-retention
  enterprise/API backends.
- **Decision 0017 Steps 5–6 (Cross-family diversity & untrusted output):** Extends Decision 0017
  from manual file-paste to an automated, tool-less local CLI wrapper for optional reviews of
  ordinary public PRs. Every output records the exact backend and model ID and treats findings as
  untrusted claims requiring human verification before acting.
- **Guardrail 5 (Free and open first):** Zero PAYG API spend in Phase 1 and Phase 2. `--allow-payg`
  is explicitly deferred until `dispatch_ai.py` scopes `clean_env()` credentials per attempt and
  defines deterministic cost caps.
- **Guardrail 6 (Works from a browser — narrow scoped departure):** `review_pr.py` is an optional
  local maintainer utility that requires a local `gh` login and subscribed CLI tools; reading,
  editing, testing, and checking this repository itself remains 100% browser and CI compatible
  with zero local installs. Unlike unattended CI runners sharing exported tokens, local
  user-attended invocation executes on the subscriber's own machine under their interactive CLI
  session.
- **Deferral of `--mode panel`:** Deferred until `dispatch_ai.py`'s `build_reaction_prompt()` wraps
  Round 2 peer positions in fresh per-run randomized boundary tags and strips/regenerates the
  Round 1 nonce.

### Consequences

- Good, because external AI CLIs stay tool-less in practice (`--prompt-file` only, zero `--file`
  args, explicit `cwd=<tmpdir>`, and runtime `tool_calls == 0` assertion) with an allowlisted child
  environment blocking proxy, cloud, and GitHub routing variables by construction.
- Good, because cutting `--mode panel` and `--allow-payg` removes multi-provider billing drift,
  Round 2 peer prompt injection, and un-scoped PAYG key exposure from v1.
- Good, because local preview (`--post none`) is the default and GitHub posting is restricted to
  HITL-confirmed, `headRefOid`-pinned, `COMMENT`-only reviews.
- Bad, because maintainers cannot use `review_pr.py` inside GitHub Actions or against private
  repositories without a separate decision record.
- Bad, because Phase 1 relies on inline stdin bundles capped at `48000` bytes until Spike 1
  validates larger payloads across tool-less backends.

## More Information

- Specification: [docs/github-pr-review-router/SPEC.md](../../github-pr-review-router/SPEC.md)
- Underlying router: [skills/external-ai-router/SKILL.md](../../../skills/external-ai-router/SKILL.md)
- Revisit triggers: (1) `dispatch_ai.py` hardens `clean_env()` per attempt and adds randomized
  boundary tags to `build_reaction_prompt()`; (2) `100 KB` cross-backend inline-stdin benchmarking
  completes with standalone `copilot` CLI; or (3) a zero-retention backend is approved for private
  repositories.
- Phase 2 & Spike 1 read-only probes (2026-12-25, `48000` B cap, `--post none`): `claude/sonnet`
  (`15.74s`, `tool_calls == 0`, `5/5` anchored findings) and `opencode/github-copilot/gpt-6.3-astra`
  (`16.42s`, `tool_calls == 0`, `4/4` anchored findings) both returned valid `schema_version: 2`
  JSON with `content_sha256`; default cap stays `48000` B pending `100 KB` benchmarking.
- Outside review 2026-12-25 (claude/sonnet): 24 points (0 CRITICAL, 6 HIGH, 11 MEDIUM, 7 LOW), 22
  taken (M1 & M10 refuted/narrowed against `dispatch_ai.py`).
