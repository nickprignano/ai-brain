---
title: "Agents and Claude Code"
summary: "Claude Code, cloud sessions, MCP servers, skills, sub-agents and guardrails for agents that act"
topic: agents
status: verified
last_reviewed: 2026-12-30
sources:
  - https://code.claude.com/docs/en/costs
  - https://code.claude.com/docs/en/memory
  - https://code.claude.com/docs/en/model-config
  - https://support.claude.com/en/articles/9797557-usage-limit-best-practices
  - https://www.sourcepulse.org/projects/28283027
  - https://lobehub.com/mcp/administrativetrick-obsidian-mcp
  - https://pypi.org/project/obsidian-mnemo/
  - https://www.verdent.ai/guides/obsidian-mcp-server
  - https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/automatically-merging-a-pull-request
  - https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows
  - https://claude.com/docs/connectors/building/authentication
  - https://claude.com/docs/connectors/building/lazy-authentication
  - https://github.com/cloudflare/workers-oauth-provider
  - https://github.com/victorqribeiro/invaderz
  - https://github.com/ssusnic/Machine-Learning-Flappy-Bird
  - https://abagames.itch.io/blasnake
  - https://web.mst.edu/canisr/computersandthelaw/cases/tetris.pdf
  - https://developers.cloudflare.com/cloudflare-one/access-controls/ai-controls/secure-mcp-servers/
  - https://docs.x.ai/developers/management-api-guide.md
  - https://docs.x.ai/console/billing.md
  - https://github.com/anthropics/skills
  - https://skills.sh/anthropics/skills
  - https://github.com/obra/superpowers
  - https://github.com/trailofbits/skills
  - https://github.com/forrestchang/andrej-karpathy-skills
  - https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets
  - https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/troubleshooting-rules
  - https://docs.github.com/en/rest/repos/rules
  - https://github.com/github-community-projects/safe-settings
  - https://github.com/repository-settings/app
  - https://github.com/BetaHuhn/repo-file-sync-action
  - https://cli.github.com/manual/gh_ruleset_check
  - https://github.com/timelinize/timelinize
  - https://github.com/AgriciDaniel/claude-obsidian
  - https://github.com/HKUDS/LightRAG
  - https://github.com/urchade/GLiNER
  - https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-custom-instructions
  - https://docs.github.com/en/copilot/how-tos/copilot-cli/set-up-copilot-cli/authenticate-copilot-cli
  - https://geminicli.com/docs/cli/configuration
  - https://docs.github.com/en/codespaces/reference/security-in-github-codespaces
  - https://github.com/microsoft/vscode-remote-release/issues/4426
  - https://github.com/microsoft/vscode-remote-release/issues/9897
  - https://code.visualstudio.com/docs/devcontainers/containers
  - https://github.com/NVIDIA/NOCA
  - https://research.nvidia.com/ai-security/five-controls-help-keep-computer-use-agents-within-scope
  - https://github.com/google/elephant-goldfish-model
---

# Agents and Claude Code

How we run agents: Claude Code locally and in cloud sessions, MCP servers and integrations, skills,
sub-agents, and the guardrails that keep an agent that can act from doing harm. For the foundational
architecture and security boundaries across enterprise agents, see
[Mental model and concept map for enterprise AI agents](enterprise-agent-mental-model.md).
For letting a machine checker (Lean, Dafny, Verus and lighter tools) decide whether agent-written
code is right, see [Machine-checked code](machine-checked-code.md).
For building a CPU-only hybrid RAG across curated docs and structured cloud-estate snapshots
(including `qmd`, SQLite FTS5 hardening, and redaction/eval gotchas), see
[CPU-only hybrid estate RAG](cpu-only-hybrid-rag.md).

## Working inside Claude: model, effort, context and fresh sessions

The standing convention for Claude chat, Projects and Claude Code sessions, from
[decision 0006](../decisions/0006-model-selection-convention.md) (Layer 1). The defaults are
there; this section covers how to work with them. Checked against Anthropic's Claude Code and
help-center docs on 2026-10-18.

### Start from the default

- Threads and coding sessions: Claude Opus 5.5 at `medium` effort.
- Project chat, quick questions and triage: Claude Sonnet 5.5 at `low`.
- Workers or subagents that read, search or summarize: Haiku 5.5 or Sonnet 5.5 at `low`.
  In Claude Code, set `model: haiku` in the subagent's definition, or `CLAUDE_CODE_SUBAGENT_MODEL`.
  Since v2.1.316, `CLAUDE_CODE_SUBAGENT_EFFORT` sets the effort subagents run at when nothing else
  names one, instead of inheriting the session's ([changelog](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)).
  Since v2.1.317, a subagent or teammate on a different model from the main conversation uses that
  model's saved effort level, or its default, not the session's ([changelog](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)).

### Scale up or down

Change effort first, then the model, one step at a time.

- **Up** (`high`, then `xhigh`, then Claude Fable 5.1): the same mistake comes back after a
  correction, the work spans several files or repos, it touches auth, secrets or spend, it is a
  design or decision record, or it is a long run nobody will watch. Fable 5.1 only as below.
- **Down** (`low`, or Sonnet 5.5): mechanical edits, renames, formatting, lookups, and summaries
  of text you supply.
- On Opus 5.5, Sonnet 5.5 and Haiku 5.5, thinking can't be turned off; lower the effort instead.
- `ultrathink` in a prompt is a one-turn step up: since v2.1.311 it runs that turn at `xhigh` on
  Opus 5.5, Sonnet 5.5, Haiku 5.5 and Fable 5.1 through Anthropic's API, and typed mid-turn it
  raises the rest of the turn. `CLAUDE_CODE_DISABLE_ULTRATHINK` turns the keyword off (v2.1.316)
  ([changelog](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)).
- Fast mode on Opus 4.8 is deprecated as of 2026-10-30 and removed on 2026-11-30, after which
  those requests error instead of falling back; fast mode continues on Opus 5.5 (v2.1.316).
- Switch at a task boundary, not mid-task. Prompt caches are per model, so a model switch makes
  the next request re-read the whole conversation at full input price. Changing effort keeps
  the cache on Opus 5.5, Sonnet 5.5, Haiku 5.5 and Fable 5.1 with an API key or a Claude
  subscription, but rebuilds it on other models, on Bedrock and Google Cloud, and through the
  Claude apps gateway, so effort is the cheap lever mid-session on the current models.

### When to reach for Fable

Reach for Claude Fable 5.1 as a scoped worker, with the user's yes, in three cases:

1. **An Opus pass names a question it can't settle by reading,** and the answer changes a design
   decision: quantitative or probabilistic reasoning (false-alarm rates, sample sizes),
   re-identification and privacy inference, or adversarial reasoning across several documents.
2. **Opus 5.5 at `high` has failed the same task twice.**
3. **The user asks for it by name** for long multi-step research, a large refactor across several
   repos, or dense PDF and spreadsheet analysis. These are the areas Anthropic names for it:
   start on Opus 5.5 and use Fable 5.1 "for demanding reasoning and long-horizon agentic work, or
   when your evals on Claude Opus 5.5 at higher effort still fall short"
   ([what's new in Fable 5.1](https://platform.claude.com/docs/en/models/fable-5-1/whats-new-fable-5-1),
   checked 2026-10-19).

It costs 2.5 times Opus 5.5 per token, always thinks and defaults to `high` effort. On a Max plan
Fable can use up to half of the weekly limit; on Pro it's paid from usage credits
([Fable on your plan](https://support.claude.com/en/articles/15424964-claude-fable-models-on-your-plan),
checked 2026-10-19).

Not for unknowns that only a test can answer (what an API actually does when the docs are
silent: run a spike), not for breadth review (Opus finds more issues per token), and not for
mechanical work. Run the first pass at `high`, as design reviews already call for above, so
Fable only gets what `high` can't settle. Brief the worker with the named questions and the
files, ask for a verdict, the reasoning with numbers and the concrete changes, and have the Opus
thread recompute a sample of the numbers, boundary cases included, before recording them.

**Field note (2026-10-19).** Two design-stage red teams ran on Opus 5.5. The first (a family
assistant's retrieval design, 12 findings) needed no Fable: its open unknown was an API
behavior the docs don't state, sent to a spike. The second (two unbuilt agent-operations
designs, 15 findings) ended by naming two questions it couldn't settle: whether two
pseudonymized data feeds together re-identify people, and whether a judge-drift auditor's
thresholds can tell drift from noise at a one-operator volume. A Fable worker answered both in
about four minutes. What it added beyond the first pass:

- **A reframe.** The feeds don't expose the customer, but small groups expose a team, and a
  95th percentile over five users is one person's numbers.
- **A finding nobody asked for.** One key served both user and resource pseudonyms, so the
  yearly rotation meant to forget users also broke every resource trend line.
- **Numbers.** With 40 seeded faults, a healthy 97% judge trips the alarm 12% of the time and a
  drifted 90% judge is caught only 78% of the time; checked nightly on an overlapping window, a
  false alarm is near certain within weeks.
- **A logic flaw.** The rule for promoting a second judge counted only its wins, so it promotes
  an equally good judge about 99.8% of the time.

Cost: the Fable worker was about 30% of the thread's list-price cost, and the escalation as a
whole (Fable plus the Opus turns that briefed it and checked the answer) about two-thirds of the
cost of the 15-finding Opus pass, so roughly five times as much per finding. Worth it here,
because both answers changed the design.

What the run showed about the rule:

- **"Failed twice" never fires on design work.** A review has no failing test, so its failure is
  "can't settle this", which the Opus pass reported itself. The escalation that happened (Opus
  names the questions, the user says go, a Fable worker answers, Opus checks) is case 1 above.
- **The `high` step was skipped.** Both red teams ran at the thread default, `medium`, because
  the convention isn't in the project instructions yet. No run has tried Opus at `high` on either
  question, so whether it would have settled them is an open question, not a finding.
- **The spot check missed a boundary.** Recomputing the figures confirmed them, except "a judge
  at exactly 95% trips about half the time": that is 32 to 38% if the alarm fires below 95%, and
  56 to 60% at or below, so the threshold's comparison needs stating.

### Start a fresh session

Long context costs on every message: each request re-sends the whole conversation, so a one-line
question late in an all-day session pays for all of it. Start fresh when:

- **The next task is unrelated.** `/clear` costs nothing. `/compact` reads the whole
  conversation to summarize it, so it's a large request; use it only to carry on the same task,
  and say what to keep (`/compact Keep the failing test output and the files changed`).
- **Most of the context is dead weight:** long tool output, abandoned approaches, or a big
  course correction where the wrong attempts outweigh the right one.
- **Quality slips:** it repeats a fixed mistake, forgets a stated constraint, or contradicts an
  earlier decision.
- **You're back after a break** longer than the cache lifetime (an hour on a subscription, five
  minutes on an API key or once drawing on usage credits). The next message re-reads everything
  at full price anyway, so a fresh session with a short handoff is cheaper when the history is
  long. Since Claude Code v2.1.304, Pro and Max plans warn when resuming an inactive conversation
  would use a noticeable share of the 5-hour limit, and offer a new conversation that can look up
  the old one instead ([changelog](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)).

Before starting fresh, write the handoff where the next session will find it: the state, the
decisions and the next step, in the repo, the KB or project memory. In Claude Code, `/rename`
the session first so `/resume` can find it. In a Project, a long thread hands off to a new
thread with that summary instead of carrying on.

### Keep the context small

- Keep `CLAUDE.md` and `AGENTS.md` under 200 lines. Move workflow detail into skills, which load
  only when used.
- Run `/context` to see what fills the window. Turn off MCP servers you aren't using (`/mcp`), and
  prefer a CLI (`gh`, `az`) to an MCP server when both exist.
- Send noisy work (test runs, logs, doc fetches, wide searches) to a subagent so only its summary
  comes back. A hook can filter test or log output to the failures before Claude reads it.
  Since v2.1.314, in long headless and SDK turns, the parent no longer holds each subagent's tool
  results until the turn ends, and
  since v2.1.312 a subagent's `autoCompactWindow` can lower (never raise) the window set by
  `CLAUDE_CODE_AUTO_COMPACT_WINDOW`. Prompt and agent hooks run at most 24 at a time per session,
  subagents included, and a `timeout` under 1 second counts as 1 second (v2.1.312) ([changelog](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)).
- Ask specific questions that name the file and function, and give a check to pass (a test, an
  expected output). Vague asks make Claude scan widely.
- Use plan mode for anything complex, and stop early (Escape, then `/rewind`) when it heads the
  wrong way.
- In Claude chat: put related questions in one message, refer back instead of restating, and put
  documents you reuse in project knowledge, where they're cached.

### Tools considered

- **Headroom** ([repo](https://github.com/chopratejas/headroom), Apache-2.0, free; a paid
  offering exists for organizations). A local proxy, library or MCP server that compresses tool
  output, logs, files and history before they reach the model, and claims 15 to 20% fewer tokens
  for coding agents. It runs locally, but fetches a model from Hugging Face and checks PyPI for
  updates (`HEADROOM_UPDATE_CHECK=off`). Not part of the convention (checked 2026-10-18, release
  0.41.0): it can't sit in front of Claude chat or cloud sessions, which is where most of the
  family's work runs; Claude Code already defers MCP tools and supports subagents, hooks and
  compaction for the same job; and a proxy sees every request and credential and rewrites
  prompts, so a quality drop would be hard to see. A project may trial it in local Claude Code or
  in its own app as a fit-for-purpose choice: pin the version, turn the update check off, and
  compare tokens per task and the `/usage` cache share with and without it. Claude Code supports a
  proxy set by `ANTHROPIC_BASE_URL` alone: the claude.ai login stays the credential, so the
  plan's limits still apply, as long as the proxy forwards the OAuth capability in the
  `anthropic-beta` header. A proxy that strips the cache markers bills the whole history as
  uncached input on every turn, so check the `/usage` cache line first. Headroom's docs (checked
  2026-10-20) say it merges the client's `anthropic-beta` tokens with its own, client tokens
  first, and by default re-adds any token the client drops later in a session
  (`HEADROOM_BETA_HEADER_STICKY`), and that it reads Claude Code's `cache_control` TTL. Its
  Unix-socket mode makes Claude Code treat the session as API-key auth, which fails a
  subscription login, so use `ANTHROPIC_BASE_URL`. Anthropic's gateway docs confirm the
  subscription side (checked 2026-10-29): `ANTHROPIC_BASE_URL` without a gateway credential
  "doesn't replace the subscription", its limits and billing still apply, and a gateway passing the
  traffic to Anthropic "must forward the OAuth capability in `anthropic-beta`"
  ([LLM gateways](https://code.claude.com/docs/en/llm-gateway#subscriptions-and-gateways)). Not
  yet run end to end with Headroom on a claude.ai login here; on a first run, check the `/usage`
  cache line before trusting it. Claude Code itself now copes with gateways that reject newer
  request fields: it resends without `context_management` (v2.1.304), without tool search
  (v2.1.305) and without the `effort-2025-11-24` beta (v2.1.310), and stopped sending the
  `prompt-caching-scope` beta behind a custom `ANTHROPIC_BASE_URL`, where it has no effect
  (v2.1.307) ([changelog](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)).

### Check it's working

- Claude Code `/usage`: session tokens and cost, a prompt-cache line (share of input served from
  cache, misses and their likely cause), and on a plan, what share went to subagents, skills or
  MCP servers, with flags for long context or cache misses. Since v2.1.305 each warning is a
  one-line fix naming its source, and `f` applies the fixes ([changelog](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)).
- `/insights`: a report on friction such as misunderstood requests.
- Claude chat: Settings > Usage shows the session and weekly limits.
- For the pilot, count per project: threads that needed a bump, sessions restarted because
  quality slipped, and the cache share from `/usage`.

## Swarms and multi-agent patterns

What we learned specifying a personal swarm ([0015](../decisions/0015-personal-swarm-on-the-2ndbrain.md);
the spec lives in the swarm's own private repo). Checked 2026-10-19.

**Claude Code's own multi-agent pieces.** Subagents report a result back to one session. Agent
teams are a lead plus teammates that share a task list and message each other; they're
experimental, off unless `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`, one team per session, no nested
teams, and in-process teammates don't come back after `/resume`. Teammates' permission prompts
surface in the lead, and a teammate can't approve a prompt for you
([agent teams](https://code.claude.com/docs/en/agent-teams)). Anthropic suggests three to five
teammates and says to try subagents or cross-session messaging first. None of these outlives a
session, so a swarm that runs for weeks is built from projects, routines and GitHub, with these
only inside one piece of work.

**For one owner, the bottleneck is review, not agents.**

- A cap on the owner's queue doesn't raise merges per owner minute; how fast the owner reviews
  sets that. With about 4 items a day needing the owner and one 30-minute sitting that clears
  about 6, the queue averages 2 (M/M/1, ρ = 4/6) and a cap never binds. At 8 a day the queue grows
  without bound and throughput is still 6. What a cap buys is age (Little's law: wait = queue /
  rate), which saves rebases and re-skims. *Inferred* from one day's numbers.
- Count the cap in owner-minutes, not items: eight skims and eight full reads differ fourfold.
- Count it from a live query (open, green, non-draft, needs the owner), not a morning list that also
  holds answers and stale items, or builders wait forever on items that will never clear.

**Agents acting as your own GitHub account defeat every "the owner opened it" check.** Author
filters on handoff issues, auto-merge and directives all pass for anything a session opens, so
one session that read a stranger's issue can relaunder it as yours. Provenance lines (what owner
message or whose issue an agent's issue or PR answers) make it visible; only a separate machine
identity makes it checkable.

**A stop switch needs a fast, take-away-only trip any agent can throw.** A pause that needs a PR
the owner merges takes hours. An open issue with a reserved label, which only the owner closes
and no issue template can apply, takes seconds and needs no credential. Also disarm auto-merge
that was armed before the stop, or green checks merge it anyway. In this hub, directives' `pause`
enum accepts only `all` and four `kb-*` names today, so a new pause target is a schema change.

**Red-team patterns for agents that act** (from a design-stage red team, 2026-10-19):

- **Guardrails move with the executor.** When the component that acts moves (from a playbook to a
  separate swarm, say), its safety rules ("never undo another operator's change", "unknown
  sessions count as busy") have to move with it, or the new executor runs without them.
- **Public repos show the plan.** Actions logs and job summaries in a public repo are readable by
  anyone, so a write path that logs its targets publishes them. Run it from a private fork.
- **Default-token PRs don't trigger checks.** A PR opened with `GITHUB_TOKEN` starts no other
  workflow, so an agent's PR can skip the guard check meant for it.
- **One maintainer can't review themselves.** CODEOWNERS and watchdog rules do nothing with a solo
  owner; a time-lock (a delay before a change takes effect) works instead.
- **A kill switch must stop every path that spends.** One that halts the main loop but not a
  fallback API call keeps spending, and a daily cost cap sees spend only hours later.

**Hard limits for agents that spend money.** A draft trading bot's guardrails had five bugs that
make a test checklist for any agent with a budget: the daily cap counted only open orders, the
loss breaker always returned 0, sells counted against the capital cap, negative amounts got past
the per-trade cap, and the trading day ran on UTC instead of market time. Each bot also gets its
own key variable and fails hard when it's missing, instead of falling back to a shared key.

**Field note: the second Fable red team (2026-10-19).** A scoped Fable worker took four questions
the Opus pass named (throughput, bypass, the stop switch, scope) and returned eight findings in
about four minutes, one Critical and three High; the two checked against the code held. As in the
first field note above, the gain was reframes with numbers (the cap buys age, not throughput) and
code-level checks the Opus pass hadn't run (the schema enum, the author filter).

## Cloud sessions can commit to your GitHub repos

A Claude session with GitHub tools can list your repos, attach one with push access, clone it,
write files, commit and push. That's enough to keep a notes repo or a knowledge base up to date
from a phone or a browser, with no desktop app. Observed working on 2026-10-17.

1. List the repos the session can reach and check `can_push`.
2. Attach the repo with push access (a confirm prompt may appear).
3. Clone, write files, commit, push.
4. Pull on your computer, or use a Git plugin in your notes app, to see the changes.

Trade-offs:

- Sync is pull-based, not real time.
- Merge conflicts are possible if you and the agent edit the same file. Keeping the agent's files
  in their own folder avoids most of them.
- A public repo exposes everything committed. Keep personal notes in a private repo.
- Pushes that add or change `.github/workflows/` files work from a cloud session, and commit
  trailers (co-author and session lines) come through as written (checked in a real run on
  2026-10-18).

What a cloud session can't do on GitHub (seen in real runs, 2026-10-19):

- **Create repos or delete remote branches.** Repo creation returns 403 and the git proxy refuses
  branch deletes, so merged branches stay until the owner deletes them.
- **Create a label on its own.** The tools apply labels to issues but have no "create label" call;
  applying a new label to an issue once creates it.
- **See repos added after it started.** Repos added in the project's settings reach new sessions
  only. A running session attaches them itself (`add_repo`), and only to that session.
- **Read PR state with read access.** Read access is a clone; mergeable state and check runs need
  the repo attached with push access.
- **Use connectors in a scheduled task** when the organization doesn't allow it. The task then
  relies on the environment's own GitHub access.
- **Search GitHub or call the API on a repo outside the session (checked 2026-10-20).** The
  session is bound to its configured repos, and the 403 says so: `/search/...` is refused
  ("sessions are bound to their configured repositories") and `/repos/<other>/...` is refused
  until the repo is attached. This holds with the environment's network access on Full, so
  don't blame or change the network setting. Raw files on `raw.githubusercontent.com` and web
  search still work, so for prior-art research check candidates one repo at a time.
- **Request the owner's review on its own PR.** The session's PRs are opened as the owner, so
  asking the owner to review fails ("Review cannot be requested from pull request author");
  assign the PR instead. The PR itself is still created (checked 2026-10-20).

What changed for cloud sessions in Claude Code v2.1.311 to v2.1.316 (2026-10-26 to 10-31)
([changelog](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)):

- **Scheduled tasks** that run in Anthropic's cloud load the plugins enabled on the claude.ai
  account (v2.1.314), and a routine's model picker now takes an effort level (v2.1.312).
- **A failing setup script no longer blocks the session:** sessions from the web, desktop and
  mobile apps start even when it exits with an error (v2.1.314), so check its output rather than
  assuming a started session has its tools.
- **MCP forms:** when an MCP server asks for a form, the session shows a card to fill in or
  decline, where the request used to be canceled unseen (v2.1.316).
- **Writes outside the repo:** `permissions.blockWritesOutsideWorkingDirectories` makes Write,
  Edit and NotebookEdit refuse paths outside the working directories in every permission mode
  (v2.1.314).

What changed for unattended and cloud sessions in Claude Code v2.1.317 to v2.1.319 (2026-11-03 to
11-06) ([changelog](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)):

- **Deny instead of waiting:** `permissions.denyInsteadOfPrompting` denies a tool call that would
  wait on a permission prompt and lets the turn continue, in terminal sessions, subagents and
  teammates (v2.1.319). Useful where no one is there to answer a prompt.
- **Allow rules can reset:** a cloud session that moves to a new worker drops its session-scoped
  allow rules when their deny and ask rules can't all be kept, so a prompt may come back
  (v2.1.319).
- **`/loop` in a cloud session** now says its timer stops with the container and offers a loop
  that survives (v2.1.319); use a scheduled task for anything that must outlive the session.
- **`/schedule` warns** when a new cloud scheduled task gets connectors you didn't ask for, and
  says how to remove them (v2.1.317).
- **Your email stays local:** Claude Code asks before a web or shell tool call sends the account
  email address to the network (v2.1.317).
- **Skills and hooks:** with the Bash sandbox on, skills in `.claude/skills` folders below the
  starting folder load only when you start or `/cd` there (v2.1.319). PostToolUse hooks now run,
  with up to 10 seconds, on tool calls that finish after a new message interrupts the turn
  (v2.1.319). Agent SDK hook callbacks take `onFailure: "block"` so a failing callback blocks the
  action instead of letting it run (v2.1.317).

What changed for unattended and cloud sessions in Claude Code v2.1.321 to v2.1.325 (2026-11-09 to
11-13) ([changelog](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)):

- **Scheduled tasks and `/loop` ask before running a skill** that declares `allowed-tools` or
  hooks (v2.1.325). To keep such a skill running unattended, add `Skill(name)` to
  `permissions.allow`. "Always allow" in Desktop, IDE and SDK hosts now offers a rule only when
  saving it would allow that command again, so a scheduled task that relied on one can now wait
  for an answer (v2.1.325).
- **Sandboxed Bash no longer skips prompts by default** (v2.1.325): sandboxed commands follow the
  normal permission flow. Set `sandbox.autoAllowBashIfSandboxed: true` to keep running them
  without prompts. Cloud sessions and cloud scheduled tasks start despite
  `sandbox.failIfUnavailable`, because the hosted container has no command sandbox.
- **Read-only git commands ask first** in a repository that isn't the project's or one you
  trusted; name it with `--add-dir` to run them without prompts (v2.1.325).
- **MCP tool descriptions in new cloud sessions** loaded through tool search were cut at 4,096
  characters; the limit is now 16,384, as elsewhere (v2.1.325). MCP OAuth requests no longer send
  refresh tokens to another host when a server redirects them (v2.1.321).
- **Subagents:** one cut off at the output token limit is asked for the whole answer again, more
  briefly, instead of returning only its end; a subagent on its own model keeps it under
  `opusplan` or `haiku` model settings (v2.1.325). A restarted cloud session no longer leaves a
  subagent's message unanswered, and background agents are no longer reported as stopped by the
  user when the service interrupted the session (v2.1.321).
- **Plugins:** `plugin.json` takes `engines["claude-code"]`, a version range outside which the
  plugin isn't installed, updated or loaded (v2.1.323). Code Mode, an experimental opt-in where
  Claude writes JavaScript to call its tools, arrived in v2.1.323.
- **Fable 5.2** (`claude-fable-5-2`) is the default Fable model since v2.1.321, and saved Fable 5.1
  picks move to `fable`; `/model claude-fable-5-1` switches back. Prices are on the
  [Claude API page](../claude-api/README.md#choosing-a-model).

What changed for unattended and cloud sessions in Claude Code v2.1.326 to v2.1.330 (2026-11-16 to
11-20) ([changelog](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)):

- **Scheduled tasks last longer, but old ones may need redoing.** Recurring scheduled tasks and
  `/loop` run up to 30 days instead of 7 while their session keeps running, and say when they end;
  tasks made before v2.1.330 still end at 7 days (v2.1.330). In new signed-in sessions, most
  scheduled tasks saved by earlier versions need scheduling again, though `--resume` of their own
  session still runs them. "Exit and stop tasks" now ends the session's scheduled tasks so they
  don't run again on resume, and `/tasks` lists scheduled tasks, `/loop` wakeups and forks
  (v2.1.329).
- **Hooks:** `mcp_tool` hooks take `"onFailure": "block"`, as command and HTTP hooks do, so a hook
  whose call fails blocks the action (v2.1.328). Managed `PostToolUse` hooks no longer fire for
  calls refused before they ran (v2.1.328). A hook's `"decision": "block"` holds in more cases, so
  a hook that always prints one may start blocking calls (v2.1.326). Prompt hooks accept model
  aliases such as `haiku` in their `model` field (v2.1.330). `/status` lists broken agent, skill
  and command files and hook matchers that never match (v2.1.327).
- **Skills and subagents keep the session's model.** A skill with a `model` setting, other than a
  `context: fork` skill, no longer moves subagents, forks, compaction or `/recap` off the
  session's model, and a subagent's model fallback carries over to the agents and forks it starts
  (v2.1.330). A subagent started without a model stays on the model it started on when resumed,
  even after `/model` (v2.1.327).
- **Cloud sessions:** Anthropic-hosted cloud sessions ignore more of a repository's flag and
  plugin delivery settings, and a repo's `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` acts at most
  as `DISABLE_TELEMETRY` (v2.1.327). A `deniedMcpServers` entry `claude.ai <name>` now applies to
  that connector in cloud sessions too (v2.1.328), and hides only the named connector, not others
  at its URL (v2.1.330). A cloud session says so when a plugin marketplace can't be fetched
  because its repository isn't one of the session's (v2.1.330).
- **MCP and plugin setup:** `claude mcp add-json <name> -` reads the server's JSON from stdin so
  tokens stay off the command line; it isn't available inside a session (v2.1.327). Plugins
  refused for a malformed `plugin.json` display field now load, with their hooks and MCP servers
  (v2.1.326).
- **`/code-review`** reports only bugs and CLAUDE.md violations on most models; `/simplify` does
  the reuse and simplification cleanups (v2.1.328).

What changed for unattended and cloud sessions in Claude Code v2.1.331 and v2.1.332 (2026-11-23
and 11-25) ([changelog](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)):

- **Skills from MCP servers (beta).** An MCP server can ship skills; they show as `server:skill`
  in the `/` menu, and other skills keep their names (v2.1.332). This is the MCP Skills extension
  (`io.modelcontextprotocol/skills`), now marked supported for Claude (web) and Claude Code in the
  MCP client matrix; the matrix commit says Claude Code needs v2.1.331 or later, while the
  changelog lists it under v2.1.332 ([#3588](https://github.com/modelcontextprotocol/modelcontextprotocol/commit/3c8eb0c4e70b0b3af6471fc0cf3419c7098fdf39)).
  Claude Desktop is left unmarked.
- **Hooks:** a new `PreSkillShellCommand` event can refuse a skill or command's inline shell
  commands as it loads; v2.1.331 and older open a dialog at start when a settings file names it,
  so pin the version before adding it to shared settings (v2.1.332). A `PermissionDenied` hook's
  `retry: true` now tells Claude to make the refused call again only if you asked for that call
  (v2.1.331).
- **Models in headless runs.** `--model default` and a Default pick step down to an older model
  when that one isn't available, instead of stopping with an error; in auto mode only to a model
  auto mode accepts (v2.1.332). In the SDK and `claude -p`, mid-turn messages count as the user's
  where feature flags aren't fetched (clouds, telemetry off), from Opus 4.8 on; mark relayed text
  `isSynthetic: true` so it doesn't (v2.1.332).
- **Plugins:** manifests take `optionalDependencies`, plugins that install with the one listing
  them and can be disabled or removed on their own (v2.1.331). On or after 2026-11-30, plugin
  marketplaces in managed `extraKnownMarketplaces` auto-update by default; set
  `"autoUpdate": false` on an entry to opt out (announced in v2.1.331). `computer-use` is now a
  reserved skill name on Macs with computer use on (v2.1.332).
- **Behind proxies:** `CLAUDE_CODE_DISABLE_RESPONSE_COMPRESSION` asks for uncompressed responses
  when a proxy cuts compressed ones off (not yet advised for self-hosted runners or Remote
  Control), and `claude doctor` reports whether the API can be reached (v2.1.331). A cut or
  damaged compressed response now ends the turn in plain words, and long conversations behind a
  gateway with a request size limit recover from 413s (v2.1.332).
- **Tokens and telemetry:** a self-hosted runner's `CLAUDE_CODE_OAUTH_TOKEN` can start `oat02-`
  as well as `oat01-`; update proxy rules and log scrubbers that match only `oat01-` (v2.1.332).
  `claude_code.llm_request` spans carry `gen_ai.usage.*` (input tokens include cache tokens)
  (v2.1.331), and desktop Code tab sessions report OpenTelemetry `service.name`
  `claude-code-desktop` (v2.1.332).

**Check merge state before pushing more to a PR.** Three times in one day a PR merged a moment
before the next push, and the new commit was stranded on a merged branch and needed its own PR.
Related traps:

- GitHub runs no CI on a PR with a merge conflict, so a conflicted PR shows fewer checks, not red
  ones.
- Archiving a repo leaves comparison checks that read it silently green. Repoint anything that
  depends on it first.

## Keeping up with the MCP specification

What changed in the spec's process and extensions in late October 2026, read from the spec repo's
commits:

- **Release cycle** ([SEP-3398](https://modelcontextprotocol.io/seps/3398-release-cycle-updates),
  accepted 2026-10-14): spec releases come every six months, generally on the last Tuesday of
  March and September, each with an eight-month cycle and a soft freeze 2.5 months before
  release. The December 2026 target moves to late March 2027.
- **Extension lifecycle** ([SEP-3392](https://modelcontextprotocol.io/seps/3392-extension-lifecycle),
  Final 2026-10-27): an extension goes Experimental, Beta, then Stable or into the core spec, and
  the folder in its `ext-<area>` repo (`specification/experimental/`, `beta/`, `stable/`) shows the
  stage. Experimental and Beta may break; a Stable extension changes only with a new core protocol
  revision.
- **Tasks extension:** the spec's client matrix lists Claude Code and Claude on the web as
  supporting [Tasks](https://modelcontextprotocol.io/extensions/tasks/overview) (2026-10-28,
  [commit](https://github.com/modelcontextprotocol/modelcontextprotocol/commit/f44325dc6718e974b90159df84996f03bf26a3d8)).
- **Enterprise-managed authorization** (the company's identity provider issues an ID-JAG that the
  MCP server's authorization server swaps for an access token): the
  [docs](https://modelcontextprotocol.io/extensions/auth/enterprise-managed-authorization) now list
  vendor support (2026-10-30). Okta, Ping Identity and Descope list both roles as available;
  Auth0 and WorkOS accept only in early access; Keycloak only experimentally. Cloudflare's
  `workers-oauth-provider` has an experimental `enterpriseManagedAuthorization` option since
  0.7.0. Vendors track different drafts of the IETF ID-JAG spec, so check the revision.

In early November 2026:

- **Client registration:** the authorization guide was rewritten for the 2026-07-28 spec
  (2026-11-08, [commit](https://github.com/modelcontextprotocol/modelcontextprotocol/commit/fd502785f2732ae0028de7e9fa34d6ebcd950c65)).
  Client ID Metadata Documents are the main way a client registers; Dynamic Client Registration
  is deprecated in that spec and kept only for authorization servers without CIMD support. The
  draft spec now cites version 03 of the IETF CIMD draft
  ([commit](https://github.com/modelcontextprotocol/modelcontextprotocol/commit/222640c8e771dd57f41e655d3c3eef6e5dec8b34)).
- **Skills over MCP is Beta** under SEP-3392, so it may still break (2026-11-08,
  [commit](https://github.com/modelcontextprotocol/modelcontextprotocol/commit/94f4ebc8ecb3764584bc30d5139d57c03692b734)).
- **Tasks in Claude Code:** since v2.1.319, when an MCP server runs a tool call as a task, the
  terminal moves it to the background at once and reports the result when it finishes.
  `CLAUDE_CODE_DISABLE_MCP_TASK_BACKGROUND` makes it wait inside the tool call instead, and
  `CLAUDE_CODE_DISABLE_MCP_TASKS=1` turns tasks off ([changelog](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)).

In mid November 2026:

- **Next spec release:** the release-cycle announcement (2026-11-11,
  [commit](https://github.com/modelcontextprotocol/modelcontextprotocol/commit/9a67316897f90f97bcd2ee939ca8e7e1532a27d3))
  sets the next specification target for 2027-03-30, under the six-month cadence of SEP-3398.
- **File uploads and downloads** is a work-in-progress extension, not yet approved; the
  announcement post asks for early prototypes (2026-11-11,
  [commit](https://github.com/modelcontextprotocol/modelcontextprotocol/commit/5324218639be4a6c696902d70f98f225326bbe4b)).
- **Claude Code waits for MCP task questions:** Esc on a background MCP task's question means
  "answer later" (nothing goes to the server, the question stays in `/tasks`), and Claude is told
  when a task is waiting on you (v2.1.325, [changelog](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)).

In late November 2026:

- **Events extension** ([SEP-3415](https://modelcontextprotocol.io/seps/3415-events-extension),
  Final, merged 2026-11-19,
  [commit](https://github.com/modelcontextprotocol/modelcontextprotocol/commit/8a18b4b3292b9f9b3aee73f6325f9f62f19a89f9);
  identifier `io.modelcontextprotocol/events`): a client subscribes to things that happen
  upstream, such as a chat message, a repository push or an incident, so an agent can act with
  nobody asking. A server lists event types with `events/list`, each with an `inputSchema` for
  subscription arguments and a `payloadSchema`. Delivery is poll (`events/poll`), push
  (`events/stream`) or webhook (`events/subscribe`: signed POSTs to an `https` callback under a
  TTL the client refreshes), advertised per event type, none mandatory. A server-defined cursor
  resumes after a disconnect, and `truncated: true` says events were skipped. Payloads are
  untrusted data, like tool results. It needs protocol revision 2026-07-28 or later, and the
  Triggers & Events Working Group owns it.
- **Release cycle** ([release cycle page](https://modelcontextprotocol.io/community/release-cycle),
  SEP-3398, [commit](https://github.com/modelcontextprotocol/modelcontextprotocol/commit/024d5255eb4466ba4fab21e044b5ba84d6a79327),
  2026-11-26): spec releases come every six months, generally on the last Tuesday of March and
  September, each from an eight-month cycle that overlaps the next by two months. Before release:
  soft freeze at 2.5 months (scope fixed, included SEPs Final and merged), Tier 1 SDK betas at
  1.5 months, hard freeze at 1 month (critical fixes only, by Core Maintainer vote). The first
  release under it is 2027-03-30. So a client can plan on SDK betas about six weeks before each
  spec version.

## Outside review from another company's model

A second Claude model as red team still shares a company's training and habits with the author,
so a mistake both miss gets no flag. For the few items where a miss is expensive (secrets and
access, money, going public, things that can't be undone), the family adds one pass from another
company's assistant through a single file the owner pastes: [decision 0017](../decisions/0017-outside-review-for-high-stakes-work.md),
[prompt](../prompting/library/outside-review.md). What made it workable:

- **A file, not access.** The reviewer reads one self-contained file and never the repos, so the
  file must be safe to publish: free consumer assistants may keep what they're given.
- **Leave out your own red team's findings,** or the second pass anchors on the first.
- **Paste by hand before building a tool.** xAI's text API costs about two cents a review, but a
  tool means a new connector to red team, and Claude would then choose what the owner sees.

### Fresh-context ("Goldfish") review rubrics vs. multi-round loops

The [Elephant-Goldfish Model](https://github.com/google/elephant-goldfish-model) (Apache-2.0)
splits spec work into a persistent authoring thread ("Elephant") and fresh-context read-only
review subagents ("Goldfish") to counter confirmation bias. Lessons from pairing that pattern
with cross-vendor outside reviews (checked 2026-12-30):

- **Host instructions still leak into harness subagents.** Fresh subagents in some harnesses drop
  prior conversation turns but still inherit workspace instruction files (`AGENTS.md`/`GEMINI.md`),
  and they still share the same model family. A stateless external CLI/file review that strips
  custom instructions and MCP servers achieves stricter fresh-context isolation plus cross-lab
  independence.
- **Port stateless rubrics, not multi-round loops.** Three fresh-eyes prompts transfer cleanly
  into single-pass outside reviews with zero extra orchestration or state:
  1. *Paraphrase-first comprehension:* require the reviewer to restate what the spec proposes and
     how the current system works (from the document alone) before critiquing, exposing missing
     context immediately.
  2. *Contradiction elimination (TRIZ):* identify false either/or trade-offs, test separation
     patterns with explicit secondary operational trade-offs, and include a `"No false compromise
     detected"` early exit.
  3. *Implementation readiness & claim calibration:* apply a Zero-Decision Rule (flag every
     choice or scope boundary left to the implementer) and tag unverified claims (`DROP`,
     `CALIBRATE`, `RELOCATE`, `KEEP`).
- **Keep fast interviews separate from heavy brainstorm swarms.** A lightweight dependency-tree
  Q&A with recommended defaults is faster for well-scoped changes; multi-lens brainstorm/draft
  pipelines pay off mainly on greenfield or long-lived design docs, and uncapped multi-round
  review loops should be avoided in favor of a single capped pass.

## A sandbox repo for other vendors' agents

To try a coding agent from another vendor on real work without letting it near a private layer,
the 2ndbrain template has a third setup mode, `setup.py --sandbox`
([decision 0021](../decisions/0021-sandbox-for-outside-agents.md), [prompt](../prompting/library/sandbox-task.md)):
a fresh private repo, seeded only with public-safe material, with findings coming back by hand.
What it rests on (checked 2026-10-22):

- **The agents read the same instruction file.** GitHub Copilot CLI reads `AGENTS.md` (repo root,
  the working directory and folders on the path), and also `CLAUDE.md`, `GEMINI.md` and
  `.github/copilot-instructions.md`. Gemini CLI reads `GEMINI.md` by default, and its `contextFileName`
  setting can name other files; a one-line `GEMINI.md` that imports `AGENTS.md` avoids depending on
  the setting's exact key.
- **Gemini CLI is now Antigravity for personal plans** (checked 2026-10-29 against Google's own
  pages). Google's developer blog (2026-05-19) says Gemini CLI and the Code Assist IDE extensions
  "will stop serving requests for Google AI Pro and Ultra" on 2026-06-18, and for the free Code
  Assist for individuals too; paid Gemini API keys and Enterprise licenses keep access
  ([Google](https://developers.googleblog.com/an-important-update-transitioning-gemini-cli-to-antigravity-cli/)).
  The successor is the Antigravity CLI, run as `agy`, next to the Antigravity desktop IDE; Google's
  Flutter docs say it reads rules files such as `AGENTS.md` in the project, still supports a legacy
  `GEMINI.md`, and recommend renaming that to `AGENTS.md`
  ([Flutter docs](https://docs.flutter.cn/ai/antigravity-cli.md)). Third-party guides add rule
  files in `.agents/rules/` (limit 12,000 characters each); no published order says which wins on a
  conflict, and whether `@` imports work inside `GEMINI.md` is still open until the sandbox
  evaluation in `sandbox/ANTIGRAVITY.md` runs ([guide](https://thepromptshelf.dev/blog/google-antigravity-agents-md-rules-guide-2026),
  [troubleshooting](https://agentpedia.codes/blog/antigravity-agents-md-not-working-fix)). So the
  sandbox writes its rules in full to `GEMINI.md` and `.agents/rules/sandbox.md`, then imports
  `AGENTS.md`; canary lines in each file show which ones a given version loads.
- **Antigravity's guard rails are settings, not instructions** ([settings](https://antigravity.google/docs/settings?tab=ide)):
  Strict mode (review before terminal commands, browser JavaScript and artifacts, workspace only,
  terminal sandbox without network), Terminal command auto execution (*Request Review* or *Always
  Proceed*, with allow and deny lists), Agent non-workspace file access (off by default), and on the
  CLI `toolPermission` (`request-review` by default). As a desktop app it runs with the computer's
  files and logins, and its browser can open `file://` addresses, so the sandbox runs it in a
  separate local computer account with a second Google account, a browser profile signed in to
  nothing, and no GitHub token: the agent commits and the owner pushes.
- **Instructions don't stop a token.** A CLI signed in with your GitHub login can read every repo
  you can. Copilot CLI takes a token from `COPILOT_GITHUB_TOKEN`, then `GH_TOKEN`, then
  `GITHUB_TOKEN`, then its stored login, then `gh`, and an environment variable silently wins. It
  accepts a fine-grained personal token with the "Copilot Requests" account permission, so the
  token can be limited to the sandbox repo.
- **A Codespace's own token reaches only the repo it was opened on,** unless you authorize more.
  Running the agents there, with no `gh auth login` inside, is the cheapest real boundary. On your
  own computer a local agent can read any folder you can.
- **Treat the sandbox as shared with the vendor.** Keep the repo private so it isn't public on the
  web, but put nothing in it that you wouldn't hand that vendor.
- **VS Code attached to a local dev container is not a boundary.** Even with
  `dev.containers.gitCredentialHelperConfigLocation` set to `none`, it creates a credential-helper
  socket a process in the container can ask for the host's GitHub credentials, and SSH agent and
  `BROWSER` forwarding have no off switch; its maintainers say not to rely on it for untrusted code.
  Run untrusted agents in a plain `docker run` terminal with the repo in a Docker volume, not a
  bind-mounted folder, whose `.git` hooks and config would run on the host. Docker Desktop before
  4.44.3 also exposed the engine API to every container (CVE-2025-9074).
- **Converting a private repo leaks its history.** Deleting notes leaves them in git history, which
  any agent with a repo token can read, so setup refuses a repo whose history ever held a note.

## Controls for computer-use agents (NVIDIA's NOCA)

NVIDIA's [NOCA](https://github.com/NVIDIA/NOCA) (Open Computer Agent, Apache-2.0, published
2026-12-18, marked experimental) is a research toolkit for running agents that drive a desktop,
browser and terminal on a separate target machine. It is the closest public match so far to the
question behind our sandbox and secrets rules: what stops an agent that can act, when instructions
alone don't. Read on 2026-12-19 from the repo's docs and NVIDIA's
[five-controls post](https://research.nvidia.com/ai-security/five-controls-help-keep-computer-use-agents-within-scope);
we haven't run it.

**How it's built.** A Go CLI provisions the target (a Multipass VM cloned from a base image with
fresh credentials, or an existing machine over SSH) and starts HTTPS controller services on it. The
agent is a Python package on Pydantic AI, shipped as a Cosign-signed image and run inside an
[NVIDIA OpenShell](https://github.com/NVIDIA/OpenShell) sandbox, separate from the target. A
planner proposes steps, executors act through computer, browser, terminal and MCP tools, and an
assessor with no tools judges the recorded evidence. Models are any OpenAI-compatible endpoint,
reached only through a loopback router on the host. On Windows the CLI runs in WSL2 against a
separate Ubuntu desktop over SSH.

**The five controls, and where we already have the same idea:**

- **Separation of authority.** The sandbox's network policy allows only the router and its own
  target's ports; the router holds the provider keys and adds them per request, so the agent never
  sees one. This is [decision 0016](../decisions/0016-secrets-handling.md)'s "names, not values"
  and our pattern of keeping model keys in a Worker secret that the app calls, done locally. It
  also backs [decision 0021](../decisions/0021-sandbox-for-outside-agents.md)'s point that
  instructions don't stop a token: NOCA's boundary is a policy the agent can't edit.
- **Exact-call approvals.** Anything that could change the target waits for a person, and an
  approval covers only the exact call and arguments shown; a pre-approval for the whole task is
  dropped after a crash or a target change. Same rule as [what counts as the owner's yes](#what-counts-as-the-owners-yes):
  approving the work isn't approving everything inside it.
- **Observation-bound actions.** An approved action runs only if the screen still matches what the
  agent or approver saw.
- **Reconciliation instead of replay.** After an interruption, an action that may have run is
  checked against a fresh look rather than retried, so it doesn't happen twice.
- **Evidence-gated completion.** A task counts as done only when each requirement cites an
  observation recorded during the run, which is the "name the check, see it pass" rule in every
  repo's `AGENTS.md`, enforced by a separate assessor.

**Also worth copying:** the optional NeMo Guardrails input check fails closed (a stopped check
service blocks inference until someone turns checks off on purpose), like the spend caps in our app
specs; and saved credentials live in the operating system's store, referenced by an opaque ID, with
no plaintext fallback.

**Limits as documented:** the guardrail checks user text only, not model output, tool arguments,
tool results or images; brokering MCP credentials from host to sandbox is not implemented;
`--approve-tools` pre-approves a whole task. It is a research harness for desktop tasks, not a way
to run coding agents on repos, so it doesn't replace the sandbox repo above; its controls are the
checklist to hold any computer-use setup to, including Claude's own.

## Antigravity 6-tier enforcement ladder and lifecycle hooks (proposed)

Prose rules in `AGENTS.md` or global instructions still allow repeated mistakes once context grows
or a session starts unprimed. The proposed architecture in
[decision 0024](../decisions/0024-zero-repeat-mistakes-enforcement-ladder.md)
([specification](../../zero-repeat-mistakes/SPEC.md),
[red-team report](../../zero-repeat-mistakes/RED-TEAM.md); not yet built) routes each durable
lesson to the highest deterministic tier that prevents recurrence cheaply:

- **Tier 1 (`PreToolUse`):** Consolidates hardcoded leak/security/protected-path gates (`force_ask`
  on hook configs/scripts/registries, fail-closed, `os._exit(0)` on `deny`) and a declarative stdlib
  `antipatterns.json` registry (pinned under `<gemini_home>`, `utf-8-sig`, isolated `try/except`,
  fail-open with visible warning, `deny > force_ask > ask`, never `allow`, ReDoS-bounded)
  **in-process** inside one Python runner (`< 50 ms` incremental budget, explicit `timeout: 5`,
  avoiding an extra Windows ~181 ms `py -3` / ~57–71 ms `python.exe` subprocess spawn).
- **Tier 2 (`PostToolUse`):** Runs fast, in-process checks (`ast.parse`, `json.loads`, pinned
  `<gemini_home>` leak scan — never executing workspace code; `<= 512 KB`; JSONC/templates/fixtures
  excluded; `uvx`/`npx`/network banned) on `write_file|edit_file`, failing open on timeouts/encoding
  errors and using `overwriteResult` only on deterministic errors (`EDIT APPLIED ON DISK`, strict
  no-echo `rule <id>, line <N>` for leak hits).
- **Tier 3 (CI & repo checks):** `leak_check.py`, `gitleaks`, and `unittest` catch edits made
  outside hooked sessions.
- **Tier 4 (`SessionStart` & `PreInvocation`):** `SessionStart` skips UNC/cloud placeholders and
  injects a compact (`<= 400` token) runtime brief backed by pinned anchored
  `verification_commands.json`; `PreInvocation` exits `{}` before disk I/O unless
  `invocationNum == 0`, defaults strictly to public-only gotchas, and injects at most two
  debounced tips.
- **Tier 5 (`Stop`):** Blocks turn completion at most once (`NO_TOOL_CALL`,
  `not payload.get("continuationActive")`, `payload.get("executionNum", 0) == 0`, `fullyIdle`) when
  completed (`status == "DONE"`) code/config edits lack a subsequent anchored verification run in
  `transcript.jsonl`; kept disabled globally until subagent exclusion is verified by spike.
- **Tier 6 (`archive-thread` & friction miner):** Promotes repeated friction mined from
  `transcript.jsonl` (allowlist-first `--json` export, expanded path/secret scrubbing, no free-text
  prompt/regex dumps) up Tiers 1–5 and prunes global-rule prose only after a canary-deny/canary-fire
  liveness test proves the enforcing hook is active.

**Antigravity hook runtime constraints (verified before implementation):**

- Only `"command"` hooks are supported, running synchronously via `cmd /c` (Windows) or `sh -c`
  (POSIX) with CWD set to the `hooks.json` directory (not the agent's `cwd`); ban `~` in trailing
  script arguments, `./` relative executable prefixes, unescaped `%` in `cmd /c`, and untrusted
  repo-committed `.agents/hooks.json`; enforce Python `>= 3.11`, `utf-8-sig` config loads, and
  resolve relative `toolCall.args.Path` values against `payload["cwd"]`.
- `stdout` uses strict camelCase protojson (`PreInvocation` requires `PreInvocationHookResult`,
  never `additionalContext`; `Stop` should emit `{"decision": "allow"}` or `"continue"`).
- User and workspace hooks fail open on non-zero exit or malformed JSON; to block in `PreToolUse`,
  exit `0` and emit `{"decision": "deny", "reason": "..."}` without echoing matched secrets or
  denywords.
- Of `36` red-team scenarios (Rounds 1–2 + independent Round 3 cross-family review), `31` are
  mitigated in the spec and `5` remain residual/spike-gated (`RT-01` Windows subprocess floor,
  `RT-06`/`RT-07` `Stop` protojson/subagent/idle spikes, `RT-16` shared `.agents/hooks.json`
  `PATH`-resolved runner spike, and `RT-22` local `leak_words.txt` pre-PR hygiene), alongside
  `SessionStart` empty/multi-root/resumed/subagent `workspacePaths`, `PostToolUse`
  `overwriteResult`, `PreInvocation` `invocationNum == 0`, and `PreToolUse` `force_ask` UX spikes.

### Pre-tool guard pattern (in-process rules, quoting, and scoped instructions)

When preventing recurring CLI and file-edit mistakes across agent sessions, split `PreToolUse`
checks in-process rather than layering separate hook subprocesses or bloating global instructions:

- **In-process Tier 1A/1B split (`< 50 ms` budget):** Run both tiers inside one Python hook runner
  to avoid an extra Windows process-spawn hit (~57–71 ms for `python.exe` or ~181 ms for `py -3`).
  Execute Tier 1A hardcoded fail-closed security, secret, leak, and protected-path gates first
  (`force_ask` on hook configs, scripts, and rule registries; `flush()` + `os._exit(0)` on
  `deny`). Run the declarative Tier 1B antipattern registry next inside an isolated `try/except`
  so registry parse or lint errors fail open with a visible diagnostic rather than disabling Tier
  1A. Enforce strict precedence (`deny > force_ask > ask`, never `allow`), static ReDoS lint
  bounds on regex rules, payload length caps for Tier 1B scans, and no-echo diagnostics
  (`rule <id>, line <N>`) so matched secrets or denywords never reach logs or model context.
- **Shell quoting and PR-text guardrails:** On Windows PowerShell 5.1, double-quoted here-strings
  (`@"..."@`) and double-quoted strings evaluate backticks as escape sequences (`` `n ``, `` `t ``,
  `` `` ``) before CLI tools such as `gh pr create` run, mangling Markdown code fences and
  emitting stray control characters. Guard shell invocations to require single-quoted here-strings
  (`@' ... '@`) or `--body-file <path>`, and pair the pre-tool check with a CI PR-text hygiene
  scanner so edits or human-submitted PRs are checked before merge.
- **Concise root `AGENTS.md` plus path-scoped instructions:** Keep the root `AGENTS.md` compact
  (under `200` lines) with universal rules only, and push path-specific invariants (workflows,
  tests, docs, site assets) into glob-scoped `.github/instructions/*.instructions.md` files so
  agents load detailed constraints only when touching matching files.

## What counts as the owner's yes

A decision, a merge or a write to a private layer waits for the owner's own words in chat, such
as "accept 0016" or "merge 1, 3". These don't count (field notes, 2026-10-18 and 2026-10-19):

- **A bare "go"** after a report approves the work, not the decisions inside it. Decision records
  stay `proposed` until the owner names them.
- **A relay.** A card tap or a message another session passes on is that session's account of
  what the owner said, not the owner's words. Ask, or read the owner's message yourself.
- **A widened decision.** When a red team adds rules the owner didn't agree to, the record stays
  `proposed` until the owner accepts the new version.

Handoff issues follow the same rule ([decision 0012](../decisions/0012-family-format-handoff-issues.md)).

## Letting agent PRs merge themselves

When agents open most of the PRs, the owner's merge click becomes the bottleneck. GitHub's
auto-merge can take the low-risk ones, if the class is decided by a workflow, not by the agent that
wrote the change. The family's version is [decision 0014](../decisions/0014-family-format-auto-merge-low-risk-prs.md).
What matters when building one (from GitHub's docs, 2026-10-19):

- **Judge from the base branch.** A `pull_request` workflow runs the PR's own copy of the workflow,
  so a PR could rewrite its own gate. `pull_request_target` runs the base branch's copy with a
  write token; that's safe only if it never checks out or runs the PR's code. Read the changed
  files from the API instead (`pulls/{n}/files`, up to 3,000 files; fail closed above that, by the
  PR's `changed_files` count, since renames listed under both names can hide a cut-off list).
- **Turn auto-merge off when turning it on fails.** An earlier head may have armed it; a failed or
  canceled enable step must fall through to the disable step, not leave the old arming in place.
- **Count renames twice.** The files API gives `previous_filename` for a rename; moving a file out
  of a denied path must count as touching it.
- **Auto-merge survives pushes** from anyone with write access. A later push that adds a risky file
  doesn't turn it off by itself, so the gate must re-run on every push and be a required check, or
  the PR can merge on the new head before the gate turns auto-merge off.
- **A required check that never reports blocks the PR forever.** Workflows with a `paths` filter
  can't be required checks unless every PR matches the filter.
- **Merges made with `GITHUB_TOKEN` don't trigger other workflows,** including `push` workflows on
  the default branch.
- **The agent is often the owner's account.** GitHub can't tell them apart, so "agents never arm
  auto-merge by hand" is a rule the agent keeps, not something GitHub enforces.

## Tuning an agent-built game by simulation

When an agent designs a game's rules, playing it by hand doesn't show whether the rules teach
what the design says. Learned on a turn-based standoff game whose point is that escalating never
pays (2026-11-09):

- **Script the obvious strategies and play thousands of seeded games.** Random, always attack,
  always cooperate, and "check, then answer in kind", 10,000 games each, run in under a second
  because the engine is pure functions over a seeded random number generator.
- **The first draft's numbers were wrong in a way nobody would have noticed by playing.** Always
  cooperating won almost every game, so the "check the facts first" mechanic was pointless.
  Six small rule changes (a cost for ignoring a real threat, a fair response that doesn't raise
  tension, no quick win before round 4, an opponent that pushes a weak player) made checking
  the best strategy on average.
- **Turn the design's claim into a test.** "Every escalation ending scores below every peaceful
  ending" and "the careful player averages above both extremes" are assertions over the
  simulated games, so a later rule change that breaks the lesson fails CI.
- **A game's reflex half can be checked the same way.** A pure step function at a fixed time
  step lets tests drive waves, hits and limits directly; only drawing and input need a browser.

The same approach keeps an enemy that learns from the player fair. Learned on an arcade shooter
whose swarm picks up the player's habits between waves (2026-11-09; the adapting idea is credited
to [invaderz](https://github.com/victorqribeiro/invaderz), MIT, which breeds invaders instead):

- **Fix the difficulty budget and let learning change only the mix.** Each wave gets a set number
  of trait points. What the swarm learns only changes the weights that spread those points, so
  learning can make the enemy different but never stronger. A unit test checks that the total is
  the same with and without lessons.
- **Test learning on against learning off.** Scripted players with distinct habits (camp in one
  lane, spray shots, hide under cover, keep to the edges) each play 50 seeded runs twice. The test
  fails if any player's median wave moves by more than 2. That gave a number for "adapts but
  doesn't punish" instead of a feel.
- **Cap what it remembers.** At most two lessons at a time, each fading after two waves unless
  repeated, and nothing kept between runs. Without the cap, players who repeat a habit get
  punished more and more.
- **Bots need tuning before they're useful testers.** The first scripted players lost to the swarm
  landing, whatever it learned. Their results only meant something after the bots aimed at
  invaders they could actually hit and the swarm came down more slowly. A habit threshold set too
  low ("sprays shots" at half misses) fired on ordinary play, so it was raised to three quarters.

Adding a second, physics-based mode to the same game (ship that turns, thrusts and wraps; pieces
that split when hit; 2026-11-09) showed the same tests need more when the player is a pilot:

- **A red-teamed number can still be physically impossible.** The spec had a dodging piece slide
  14 units over 0.75 s. A shot crosses the 70-unit warning range in about 0.2 s, so the piece moved
  under 4 units and was hit anyway: the trait cost budget and did nothing. Only the first seeded
  test caught it. For every "react to a threat" number, check that the reaction finishes before the
  threat arrives (here: slide its own radius plus 4 units in 0.15 s).
- **A fairness test needs a pilot that can actually play.** A bot that dies on wave 1 or 2 with
  learning on and off alike passes the on/off test while proving nothing. The first pilots that
  thrusted or picked targets at random did exactly that, and the one that never moved but aimed
  perfectly beat every wave. One shared pilot (lead the target, fire when lined up, flee a piece due
  within 0.7 s, some aim wobble) with habits as parameters, moving pilots capped at a third of top
  speed, and a band floor of wave 3 put every habit between waves 3 and 6. Tune the pilot with
  learning off first, then add lessons.
- **Learning on can come out slightly easier.** Lessons concentrate trait points (all Aim at one
  zone), which a pilot dodges more easily than spread-out threats. The test bounds the shift both
  ways, so "never harder" alone is the wrong check.

Win-rate targets need chance to move them. From a design-stage red team of a racing game against
bots (2026-11-10, not yet built):

- **With nothing random, a win-rate band is a step function.** The draft promised "a competent
  driver wins 10 to 50% on Hard" against rivals with no mistakes, so 100 seeded races were 100
  copies of one race, won 0% or 100% depending on a small tuning change. Give each rival a small
  per-race form from the seed (±2% on speed and cornering), never read from the player, and the
  rate moves smoothly as the numbers are tuned. Aim at the middle of the band: with 100 races the
  sampling error near 50% is 5 points.
- **Pin the scripted drivers outside the tuning file.** If the test's "kid" or "competent"
  driver lives with the game's numbers, whoever tunes can make the band pass by making the tester
  better. Fix their numbers in the test (reaction delay, steering error, corner factor), and add
  a floor: an expert at the physics limit must win Hard at least 90%, so Hard is always winnable.
- **Test "no rubber-banding" exactly, not by distance.** "Rival lap times match while the player
  stays 20 segments away" never holds: the grid and every lap put the player near them. Check
  instead that the rival's speed function ignores the player's position, and that rivals' paths
  match frame for frame when the player's collisions are off or the player is swapped for a
  scripted car.

Simulate a new mechanic while it is still a spec, before its numbers are written down. Learned on
a falling-block puzzle game whose twist turns the box (2026-11-10):

- **The first twist looked good on paper and didn't work.** A quarter turn of the box, with every
  cell then falling to the new floor, was meant to be both a rescue and a planned big clear. A
  red team's 40-line placement-bot model showed it cleared a row in 8 of 3,574 tips, made tidy
  stacks taller, and ended the game outright in up to a third of tips taken late. A half turn
  keeps every column's cell count, so it never makes a column taller and clears whenever every
  column holds a cell: in the same model it cleared rows in about 98% of uses.
- **Use a mid-skill bot to tune a helping mechanic.** A sloppy bot dies before it earns any
  reward, and a careful bot plays forever with or without help, so neither moves when the numbers
  change. A careful bot with a seeded 30% chance of a sloppy move is where the earn rate and cap
  show up, and the balance test's band goes on that bot.
- **Write the bots and the pure game module first in the first build PR,** and write the tuned
  numbers back into the spec before any drawing code.

When the genre has an owner who enforces it, read the ruling and the takedown notices
themselves, not summaries of them. The same game's draft paraphrased a summary of *Tetris
Holding v. Xio Interactive* (D.N.J. 2012) and said the court treated the pieces as rules. The
opinion says the opposite ("the style, design, shape, and movement of the pieces are
expression"), and the plaintiff's protected list included the seven four-cell pieces and their
starting orientation. The fix was a different shape set, a square box, and no ghost piece,
next-piece display or per-piece colors. Two more things carried over to any game in such a genre:

- **Keep the original's name out of the public repo, docs included.** The legal notes that name
  it stay in private files, and the banned-words test runs over every tracked file, not only the
  shipped ones.
- **Write the takedown plan as steps the owner runs.** A letter reaches the owner, not an agent,
  and a strike lands on the accounts that host the owner's other sites too.

Model a computer opponent's levels before writing their test thresholds. Learned on a
four-in-a-row game spec (2026-11-10; a red team's throwaway engine, not the game's):

- **An "easy" level that always takes its own win is not easy.** It beat a randomly playing
  child about 9 games in 10, and a child who always spots their own four but never blocks won a
  third of the time. Taking a win and blocking only a quarter of the time each let that child
  win about half. The testable form is a scripted beginner's score over 2,000 seeded games.
- **Deeper isn't reliably stronger.** A search capped at 20,000 positions scored 32% to 44%
  against a fixed 4-move search; at 100,000 about 81%. So the hard level's cap is measured on a
  real phone and tested at the cap that ships, not at a bigger one CI can afford.
- **Two deterministic engines play only two distinct games** with the first player
  alternating, so "wins 75% of 200 games" can only come out as 0, 25, 50, 75 or 100%. Break
  ties between equal moves with a seeded random source.

Touch games need their input rules written as numbers, because a red team can only check
numbers. Learned on a swipe-to-slice game spec (2026-11-10; red-teamed twice, not yet built):

- **Gate a repeatable scoring action on the object's state.** Tapping a juggled item raised a
  multiplier, so five quick taps at the top of its arc gave the maximum at once and the
  "juggle or slice?" choice vanished. Counting a toss only while the item falls makes the maximum
  take about 4 seconds, and the choice comes back every couple of seconds.
- **Hit-test a moving tap target where it was, not where it is.** An item falling at about 760
  units a second moves about 53 units during 70 ms of touch and display lag, its whole tap radius.
  Checking the touch against the item's positions over the last 100 ms fixes it without making
  the target bigger.
- **Measure swipe speed over a window, not per pointer event.** Coalesced events a few
  milliseconds apart make a 2-unit jitter look like 500 units a second, so a resting finger
  "slices". Speed over the last 50 ms plus a minimum travel since pointer-down (12 units) fixes it.
- **Check spacing over the whole flight, not at the top.** Keeping a hazard's highest point 80
  units across from each target's still let their arcs cross mid-flight, leaving no safe swipe.
  The thrower steps both arcs and needs a clearance at every step, tries a few seeded launches,
  and skips the hazard if none passes, which the fair-throws test checks.
- **Make a hit circle smaller than the drawing for things the player must avoid,** and larger
  than it (or the drawing inside it) for things they must hit, so a near miss is safe and any
  visible part counts.

An opponent that learns while you play needs its training kept apart from how well you play.
Learned on a one-button flyer spec whose rival swarm of tiny neural networks (43 weights each) is
evolved by a genetic algorithm, one generation per player run (2026-11-10; simulated and
red-teamed twice, not yet built; the learning-swarm idea is credited to
[ssusnic's machine-learning flyer](https://github.com/ssusnic/Machine-Learning-Flappy-Bird), MIT):

- **Never let the player's run length cut a generation short.** Ending the swarm's generation
  when the player crashed (plus a short "flies on" wait) starved it for weak players: for a
  player who lasts 3 seconds, the median went from 21 to 46 generations to reach 20 gaps, and 5
  of 20 swarms never got there. Finishing every generation headless to a fixed horizon (in
  milliseconds) kept the median at 21 with none stuck, and made "the swarm beat you" mean
  something, since its distance no longer depended on yours.
- **Expect a step, not a curve.** The swarm went from useless to flying 100 gaps or more within
  a few generations, then often slipped back for a while. So the design treats it as a clock
  (the record is the generation it first beat you), pre-trains a few generations so the first run
  isn't 48 drones falling, and charts a 3-generation rolling best.
- **Population size beat clever fixes.** With 24 networks, 1 swarm in 10 to 20 was still stuck
  past generation 60, and adding fresh random networks when progress stalled didn't help. With 48,
  every one of 40 seeded swarms got there within 50 generations.
- **Tally what kills a random tapper.** In 4,000 random tappers, 44% died on a 4-unit cable
  above the gap, the hardest thing on screen to see, because button-mashers ride the ceiling. The
  fix was a minimum width for every colliding shape, drawn exactly as it collides, and the tally
  became a test so later shape changes stay honest.
- **A fast-forward mode shouldn't draw the world.** At 16× speed, obstacles crossed the screen
  about 10 times a second, a strobe. The fast mode shows only the counter, the chart and the best
  network.

A red team should also simulate the laziest way to win, not only the strategy the design
intends. Learned on a snake-style game spec whose twist is catching fleeing targets by looping
the snake's body around them (2026-11-10; red-teamed, not yet built; the loop-capture idea is
credited to [Blasnake](https://abagames.itch.io/blasnake) by abagames, MIT):

- **The design's own simulation only tested the intended play.** A ring-tracing bot caught a
  fleeing target in 20 to 30 moves, which looked balanced. The red team's bot simply chased
  head-on and caught every target, median 14 moves, safer and faster than looping, so the twist
  was optional. Head-on contact now scores nothing and the target jumps away.
- **Run the escape rule against the scoring rule.** "Flee to the cell farthest from the head"
  pushed targets to the wall, and "the wall doesn't count as part of a loop" made those cells
  uncatchable. Keeping targets off the edge ring removes the clash.
- **Write the capture rule as one algorithm.** "The smallest loop is 7 cells" holds only for a
  4-connected flood fill, and a test line about diagonal gaps implied an 8-connected one, so two
  builders would have built different games. The spec now names the fill, says corner-touching
  cells seal, and moves targets in 4 directions only.
- **Put both bots in the balance test.** The test asserts that the looping bot earns more points
  per 100 moves than a bot that ignores the twist, and the catch rate has an upper bound (85%)
  as well as a lower one, so "trivially catchable" fails too.

A red team should also simulate adaptive difficulty and puzzle generators, not just read
them. Learned on a puzzle-game spec with three adaptive drills and a daily logic-grid puzzle
(2026-11-11; red-teamed twice, not yet built):

- **A 3-down/1-up staircase settles near 79% right, but short sessions bias the chart.** With
  20 trials a session, 72% to 90% of sessions never reached six turning points, so the fallback
  average became the normal case. Starting each session one level down then charted players
  0.5 to 1 level below their real level, and day 1 looked like the best day. The spec now starts
  at the last level, needs at least four turning points before it charts a day, and shows a
  rolling median.
- **Simulate the player who ignores the rule.** In a sort-by-the-cued-rule drill with random
  cards, half the cards give the same answer under both rules, so a player who never switches
  scores 75%, close to the staircase's target. At least 75% of cards must give different answers
  (cue-ignoring then scores 62.5%), and a test asserts it.
- **Count the puzzle pool.** "Mirror or turned?" needs shapes whose mirror image can't be
  reached by turning: only 2 of the 5 four-block shapes and 6 of the 12 five-block shapes
  qualify, too few to stop players learning them by sight. The drill starts at six blocks (25
  shapes).
- **Logic grids generated by filter are cheap and sound.** Random nonogram grids kept only when
  a line-by-line solver finishes them passed 53% to 87% of the time from 15x15 down to 5x5, in
  about 1 ms or less each, and an independent backtracking counter found exactly one solution in
  every kept grid. Test the solver against that independent counter; "the solver solves every
  kept grid" only tests the filter with itself.
- **A date-seeded daily puzzle needs a version in its seed and a saved copy.** Any generator
  change silently changes every future daily puzzle, so the seed includes a generator version,
  a golden test pins three dates per size, and the day's puzzle is saved when first opened so an
  app update can't swap it under a half-done grid.

### Levels an agent can't see

An agent writing 3D levels types coordinates it can't look at. Learned while specifying a 3D
obstacle-course game for phones, before any build (2026-11-10; red-teamed, not yet built):

- **Write each level as a short script, not as coordinates.** A list of moves along a path
  ("platform 4; gap 3; up 1; mover across 6, period 4; checkpoint") goes through one tool that
  expands it into the level's parts **and** the test bot's route. One source means the route
  and the parts can't drift apart. The same tool draws each level top-down and side-on as an
  SVG, so the agent and the reviewer can look at it in the pull request.
- **Give each level a fixed frame.** Every level enters at its origin and leaves straight ahead
  inside a box of set width and height. Levels chained in any order then can't overlap or turn
  toward the camera, and the checker proves it per level instead of sampling chains.
- **Put timed hazards on one repeating period, and test every phase.** Moving parts that run on
  the run clock behave differently depending on when the player arrives, so one bot run per
  level proves little once levels are chained. With every timetable repeating on 4 or 8 seconds,
  the bot plays each level from every entry phase in 0.25 s steps, and route waits are
  conditions on a part ("until mover 2 is within 0.5 m"), never fixed durations.
- **A perfect bot proves possible, not fair.** A second, sloppy bot (jump timing off by up to
  ±80 ms, 90% speed, 50 seeds) has to clear the easiest levels without falling 90% of the time.
  That is the testable form of "a young child can finish it".
- **One reach rule, not two.** Separate limits on gap width and step height each looked safe
  and together allowed a jump that can't be made (a 4.2 m gap up 1.6 m, when the real reach at
  that rise is 4.0 m). The checker uses one function of the height change instead.
- **Name the integrator in the spec.** The usual one-line physics steps miss a 2.0 m jump peak
  by 2.3% at 120 steps a second, which fails a 2% test; adding the half-acceleration term hits
  it exactly. Without the formula written down, a build would loosen the test or fudge gravity,
  and the level checker's numbers would stop matching the game.

## Keeping all your repos on the same conventions

Once conventions like [decision 0014](../decisions/0014-family-format-auto-merge-low-risk-prs.md)
apply to every repo, they drift: a label never created, a ruleset missing a check, a workflow copy
left behind. `scripts/kb/repo_audit.py` (retired in [decision 0023](../decisions/0023-retire-custom-kb-framework.md)) lists the owner's
repos from the API, reports drift per repo with a stable id (`repo/check`), and with
`--fix repo/check,...` applies only the ids the owner names, using the owner's own `gh` login. It
never runs from a cloud session (the session proxy refuses the API outside attached repos), and
its full report names private repos, so only the `--summary` output goes into a chat.

Prior art (checked 2026-10-21; maintenance dates not compared):

- **[Safe Settings](https://github.com/github-community-projects/safe-settings)** (GitHub, ISC)
  is the full version: policy as code, rulesets, labels, reverting manual changes. It's built
  around an organization's `admin` repo, so it doesn't fit a personal account.
- **The [Repository Settings app](https://github.com/repository-settings/app)** works per repo
  on a personal account, but its README warns it gives anyone with push the admin role, and its
  ruleset support is "still under development".
- **The Terraform or OpenTofu GitHub provider** does real drift detection (`plan`) and supports
  user-owned repos, at the cost of a state backend, a stored admin token and importing every
  repo.
- **[repo-file-sync-action](https://github.com/BetaHuhn/repo-file-sync-action)** (MIT) and the
  label-sync tools fix one kind of drift each, and file sync needs a full `repo`-scope token.
- **OpenSSF Allstar and Scorecard** check security hygiene, not your own conventions.
- **[`gh ruleset check --default`](https://cli.github.com/manual/gh_ruleset_check)** shows one
  repo's effective rules with no code; fine for a single repo.

What the audit had to get right (red teamed with a second model, 2026-10-21):

- **On GitHub Free, private repos have no rulesets and no auto-merge.** Both are public-only on
  Free (and on Free for organizations); private repos need Pro, Team or Enterprise. So 0014's
  auto-merge and required checks only hold in public repos on Free, a free org changes nothing for
  private ones, and Pro on the personal account is the smallest step that makes them hold. The
  audit reads the plan and doesn't report or "fix" what GitHub won't enforce.
- **Require only checks that report on every PR.** A ruleset matches the check's job name (the
  job's `name:` if set), and a path-filtered or schedule-only workflow never reports on some PRs,
  which then wait forever. The audit takes the expected checks from what ran on recent merged PRs,
  not from workflow YAML.
- **Extend a ruleset by read, append, write back.** The update call replaces the whole ruleset, so
  anything not sent back (a rule added by hand) is lost. Keep `strict_required_status_checks_policy`
  off, or every merge makes the other armed PRs stale.
- **Classic branch protection still applies alongside rulesets.** A leftover "1 approving review"
  blocks a solo owner whatever the ruleset says.
- **In a Codespace, `GITHUB_TOKEN` is the Codespace's own token,** scoped to one repo. An audit run
  with it sees a fraction of the repos and looks clean; unset it and `gh auth login -w`.
- **Compare file copies by committed blob SHA** (`git rev-parse HEAD:<path>`), not by hashing the
  working tree, or Windows line endings show every file as changed.

### A hub page that lists work from other repos

A personal site's games page lists games that each live in their own repo and subdomain, from
one hand-edited list where each entry is `live` or `hidden`. Within two weeks, two of three
launched games were still `hidden`, and one was still under its working name. Agent threads had
launched each game. None of them flipped the entry, because the step lived in the site repo and
not in the game repo where the launch happened (2026-11-09). What fixed it:

- **Put the step where the launch happens.** The last step of each game's deploy checklist is
  now a one-line PR to the site's list. New game repos copy the checklist, so the step travels
  with them.
- **Add a cheap check for misses.** The site's weekly link check probes `<id>.<domain>/manifest.webmanifest`
  for each hidden entry and fails, naming the game, if one answers. This only works because a
  game's id is its subdomain.
- **Keep unlaunched entries without a URL.** A planned address that doesn't resolve yet fails the
  PR link check.

The first design had the site fetch each game's web app manifest at render time, so names and
descriptions would update themselves. A Fable red team judged it overbuilt: it would fix the rare
drift (wording) and not the common one (a status never flipped), and it would add network calls
to a static page. It also caught that the first data fix would have failed the PR link check.
Both were dropped or fixed before building.

### Per-job workflow-hygiene guard across an org

Checking workflow files across a multi-repo org by hand misses drift quickly, and importing
third-party YAML parsers inside a reusable CI action breaks zero-install portability when a shared
tool check runs from a pinned ref. A stdlib-only per-job workflow-hygiene guard solves both:

- **Custom stdlib fail-closed YAML profile parser (Profile v1):** Parse `.github/workflows/*.yml`
  using Python's standard library alone under strict caps (file byte size, nesting depth, expression
  length) and reject unsupported or ambiguous YAML constructs fail-closed — tabs on structure
  lines, anchors (`&`), aliases (`*`), merge keys (`<<:`), and multi-document streams (`---`).
- **Five enforced per-job rules:**
  1. **Cost-gated `macos-*` runners:** On cost-gated triggers (`pull_request`,
     `pull_request_target`, `workflow_call`, `schedule`, `merge_group`, and non-tag `push`),
     require a job-level `if:` validated by a linear recursive-descent boolean AST parser: `Or`
     requires both branches gated, `And` passes if either is gated, `!` negation and non-gate
     atoms fail closed, and only explicit predicates (`github.event_name == 'workflow_dispatch'`,
     `startsWith(github.ref, 'refs/tags/')`, `github.ref_type == 'tag'`) satisfy the gate.
  2. **Ban larger-runner labels:** Reject `-(4|8|16|32|64)-cores` and `-(large|xlarge|2xlarge)`
     runner labels across all triggers.
  3. **Pin third-party `uses:` to 40-char commit SHAs:** Require full 40-character hex commit SHAs
     (or `docker://...@sha256:...`, or local `./` actions) on every `uses:` reference.
  4. **Explicit least-privilege `permissions:`:** Reject `write-all` and `read-all`, and require
     explicit per-job `permissions:` on every job in multi-job workflows whenever top-level
     `permissions:` grants `: write`.
  5. **Disable checkout credential persistence by default:** Require `persist-credentials: false`
     on `actions/checkout`, permitting opt-out only on non-PR push jobs via an explicit inline
     comment (`persist-credentials: true  # hygiene: allow-persist-credentials`) or an explicit
     `<workflow_filename>:<job_id>` allowlist entry.
- **Centralized org rollout:** Call a single reusable `workflow_call` workflow pinned to a 40-char
  commit SHA with a matching `tools-ref` input (guarding against untrusted PR forks overriding
  `use-local-tools`), gate the workflow-hygiene check behind an opt-in boolean input so sibling
  repos can remediate and opt in one PR at a time, and regenerate each repo's SPDX SBOM when
  workflow action pins change.

## A capture skill for a two-layer second brain

`2ndbrain` (retired in [decision 0023](../decisions/0023-retire-custom-kb-framework.md)) was a Claude skill that closes out a thread: it
reviews what the thread produced, proposes captures in one batch, and writes the approved ones to
the project's own KB or this KB (by PR, after a public-safety check) or to a private notes repo. It
refuses secrets and customer or tenant specifics. Its sync mode reads this KB's directives and
decisions at the start of work in a family project, and can write a handoff block to paste into
another project, since projects can't read each other's chats. One skill, not one per repo: two skills with
overlapping triggers both fire on "lessons learned", so the older one gets turned off when this
one is installed. A setting, `private_layer`, decides whether public text may say the private
layer exists; its contents stay private either way.

## A brand skill that reads one file per project

[brand-profile](../../../skills/brand-profile/README.md) makes pages, artifacts and images in a
project's look by reading the project's `brand/profile.json` (format in the skill's
`profile.schema.json`). A per-brand theme skill isn't needed on top of it: a profile's `starters`,
`required` lines and `rules` carry what such a skill would say, so one skill serves every brand and
none is the default. A profile is kept honest by a test in its own repo that checks it against
the schema and the brand's token stylesheet (checked 2026-10-21).

A skill the 2ndbrain template ships lives in this repo's `skills/` and is listed in
`template/manifest.toml`; the template's weekly `template-sync` exports it. Adding one straight to
the template repo doesn't last: the export replaces everything but `.git`, so the next sync deletes it.

## A plan for the days Claude is out

[offline-plan](../../../skills/offline-plan/README.md) turns "I'm offline until Sunday" into a private phone
sheet and, optionally, a public live checklist. Three facts it relies on:
- **`mergeable_state` is lazy.** GitHub's pull request API says `unknown` on the first read after a push, so
  read it twice before calling a pull request ready or conflicted.
- **Anonymous reads are capped.** Unauthenticated calls get 60 requests an hour per network, and a network
  shared by several sessions runs out fast. A page that checks for itself has to cache its answers, skip
  merged pull requests and read `x-ratelimit-remaining` before each batch.
- **Two settings are readable without signing in on a public repo:** the rules in force on a branch
  (`/rules/branches/{branch}`) and private vulnerability reporting (`/private-vulnerability-reporting`).
  Secret scanning status is not. Checked 2026-10-21.

## Skills that learn from use

A skill can't rewrite its own files. In a claude.ai Project or cloud session, the synced skill
files on disk are a read-only cache, and a saved skill proposal replaces the whole `SKILL.md`
(checked 2026-10-18). So a skill that is meant to improve over time, such as one holding a
writing-style profile, keeps its learned state inside `SKILL.md` and ends its learning step by
proposing the complete updated file for the user to save. Two things make that work:

- Gate every change on the user's yes, item by item, with the evidence for each, so a bad
  inference never lands silently.
- Bump a revision number and keep sample counts in the file, so the next session can tell how
  much the learned state rests on.

## Third-party skills worth adding

A survey of well-known Claude Code skills, checked 2026-10-20 against each repo's LICENSE files,
the [skills.sh](https://skills.sh/anthropics/skills) install counts and Anthropic's plugin
directory. Anthropic's
own set ([anthropics/skills](https://github.com/anthropics/skills), Apache-2.0 for most skills; the
document skills are proprietary) is
mostly built into claude.ai already: the document skills, skill-creator, mcp-builder,
theme-factory, canvas-design and web-artifacts-builder. Worth adding on top:

| Skill or plugin | Source and license | Why |
| --- | --- | --- |
| verification-before-completion | [obra/superpowers](https://github.com/obra/superpowers), MIT | Run the proving command and read its output before any "done" claim. |
| systematic-debugging | obra/superpowers, MIT | Reproduce and find the root cause before fixing; a failing test first. |
| frontend-design | anthropics/skills, Apache-2.0; also a one-skill plugin in Anthropic's plugin directory | The most-installed skill on skills.sh at the time of writing; steers UI work away from a generic look. |
| webapp-testing | anthropics/skills, Apache-2.0 | Drives a local web app with Python Playwright, with a helper that starts and stops the dev servers. |
| differential-review, supply-chain-risk-auditor, static-analysis (plugins; static-analysis bundles codeql, semgrep and sarif-parsing) | [trailofbits/skills](https://github.com/trailofbits/skills), CC-BY-SA-4.0 | Security review of a diff, a dependency tree, and CodeQL or Semgrep scans. |

Left for the next pass: [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills)
(MIT, about 106k stars, 25 engineering-lifecycle skills, installs as a Claude Code plugin
marketplace; checked 2026-10-20).

What we learned getting them in:

- **A saved skill is one `SKILL.md`.** A claude.ai skill proposal carries no `scripts/` or
  reference files, and many popular skills lean on them (webapp-testing's server helper,
  systematic-debugging's three technique files, the three Trail of Bits plugins here). For a small skill,
  inline the extra files into `SKILL.md` and say where the rest lives upstream. A skill built
  around scripts belongs in a plugin instead: Trail of Bits publishes its repo as a Claude Code
  plugin marketplace (`/plugin marketplace add trailofbits/skills`, then install from the
  `/plugin` menu or with `/plugin install <name>@trailofbits`).
- **Take single skills, not whole methodology bundles.** Superpowers ships 15 skills and a
  SessionStart hook that steer every session through brainstorm, plan and subagent steps. That
  clashes with a setup that already has its own PR and closeout workflow, so we took the two
  skills that stand alone. Its plugin in Anthropic's directory installs all of them.
- **Adapting is allowed, so say so.** MIT and Apache-2.0 allow modified copies; keep the
  copyright line and a "changes" note at the top of the adapted `SKILL.md`. CC-BY-SA requires
  the same license on adaptations, so Trail of Bits skills are installed as published, not copied.
- **Skip:** the aggregator lists of 1,000 or more skills (unvetted, and a skill is text Claude
  follows), token-cutting style skills such as Caveman (they trade readable replies for tokens),
  and interview-style planning skills where a design red-team step already covers it
  ([When to reach for Fable](#when-to-reach-for-fable)).

### The "Karpathy guidelines"

[forrestchang/andrej-karpathy-skills](https://github.com/forrestchang/andrej-karpathy-skills)
(MIT per its README; no LICENSE file) is a community distillation of
[Andrej Karpathy's post of 2026-01-26](https://x.com/karpathy/status/2015883857489522876) on LLM
coding mistakes, not something he wrote. It is one CLAUDE.md with four rules:
think before coding, simplicity first, surgical changes, and goal-driven execution. Its own
caveat is that the rules trade speed for caution.

Three of the four hold as written. The first doesn't fit agents that work while the owner is
away: "if uncertain, ask" and "present interpretations, don't pick silently" park an
asynchronous thread until someone answers. We kept the half that matters, saying the assumption
out loud, and paired it with the rule threads already follow: pick the reasonable default, say
which, and ask only when the answer changes the goal, a visible result or an irreversible step.
The template's `AGENTS.md` now carries the four rules in that form, in our own words, under "How
to make a change"; siblings pick it up on their next template sync.

Since [0020](../decisions/0020-agents-md-in-every-repo.md) the rules are a floor for every repo
the owner works on with Claude, not only the knowledge bases: each repo's `AGENTS.md` carries the
section and its `CLAUDE.md` imports it (Claude Code reads `AGENTS.md` itself only when there's
no `CLAUDE.md`, and not in every session: [docs](https://code.claude.com/docs/en/memory#agents-md)),
and the repo audit flags a repo that lacks either. Repos outside the template start from the
[Add an AGENTS.md prompt](../prompting/library/add-agents-md.md).

Much of this already lives in Claude Code's own instructions (match the surrounding style, act
when you have enough to act). Writing it into `AGENTS.md` still pays: other agents that read
`AGENTS.md` get it, and the rule is visible and editable in the repo instead of implied.

## Connecting an Obsidian vault

An Obsidian vault is just a folder of Markdown on your disk, so the web chat has no path to it.
Claude needs the desktop app, Claude Code, or a Git repo as the vault. There was no official
one-click Obsidian connector as of 2026-10-17; everything below is community tooling or plain
folder access. Simplest first:

1. **Connect the vault folder** through the desktop app. File access is enough.
2. **A community MCP server** in Claude Desktop, configured by editing its config with the vault
   path. These are third-party projects, so check maintenance and permissions first.
3. **An Obsidian plugin acting as an MCP server** (obsidian-claude-code-mcp): WebSocket for Claude
   Code, HTTP/SSE for Claude Desktop. Desktop needs Node.js and the `mcp-remote` bridge.
4. **Claude Code run inside the vault folder.** No plugin needed.
5. **A Git repo as the vault,** committed to from a cloud session (see the section above).

Constraints:

- A local MCP server must run on the same machine as the vault, so it doesn't work from a
  browser-only session or a phone.
- Anything connected gets read and write access to the vault. Keep history (Git, or Obsidian Sync)
  before letting an agent edit notes.
- obsidian-claude-code-mcp still needs `mcp-remote` for Claude Desktop, because it serves the
  older HTTP-with-SSE transport, and its last commit was on 2025-06-23 (checked 2026-10-18). Treat
  it as unmaintained and check for a fork before relying on it.
- No official connector as of 2026-10-20: Anthropic's connectors help page doesn't list one, and
  says custom connectors reach your MCP server from Anthropic's cloud, not your device, so the web
  chat still can't open a local vault. Third-party Obsidian MCP plugins exist; they aren't official.

### Building a graph of personal data

A prior-art survey on 2026-10-20 looked for tools that turn scattered personal data (cloud drives,
social exports, chat exports, notes) into one store with an Obsidian-style graph of files and of
people, places and topics. Stars and licences were read from GitHub that day.

- **No single tool does it.** Copying and dedupe are solved (rclone, czkawka, dupeGuru), a local
  timeline of people and places is close to solved
  ([timelinize/timelinize](https://github.com/timelinize/timelinize), AGPL-3.0, imports Takeout,
  Facebook, Instagram, messages and GPS, merges contacts across sources, but has no graph view and
  says upgrades can mean rebuilding), and the Obsidian graph over the data is the gap.
- **The popular "LLM wiki" vault tools send your content to a cloud model.**
  [AgriciDaniel/claude-obsidian](https://github.com/AgriciDaniel/claude-obsidian) (MIT, about 15.7k
  stars), SamurAIGPT/llm-wiki-agent and Ar9av/obsidian-wiki file sources into linked pages through
  Claude or another hosted model. Fine for your own notes; wrong for other people's messages or
  children's data.
- **Fully local entity graphs need a strong GPU.**
  [HKUDS/LightRAG](https://github.com/HKUDS/LightRAG) (MIT, has a graph web UI) gives
  Qwen3-30B-A3B as its minimum for local extraction and warns slow models time out. A small
  named-entity model like [GLiNER](https://github.com/urchade/GLiNER) (Apache-2.0) runs on CPU but
  finds mentions only, with no merging of "Mom" and a full name, so over chat logs it makes a
  hairball. For chats, take people from sender and participant fields instead.
- **A vault of cards beats a card per item.** One Markdown note per folder or notable document, with
  front matter that Dataview and [ExcaliBrain](https://github.com/zsviczian/excalibrain) read, keeps
  Obsidian's graph usable; the global graph slows past roughly 10,000 to 20,000 notes (community
  reports, not measured here).
- **Keep a private vault off every sync path.** On Windows, Windows Backup can sync Desktop,
  Documents and Pictures to OneDrive, so a private vault belongs outside those folders. Allow only
  the plugins you need: [Smart Connections](https://github.com/brianpetro/obsidian-smart-connections)
  is source-available under its own licence, not open source, and bundles cloud chat features.
- **File names leak.** When an agent writes the indexing script, test it on a made-up folder and
  have the owner share counts, not logs, because paths carry family members' names.

## Giving Claude a paid media API through an MCP server

What we learned designing a server that lets Claude call another provider's image, video and
speech APIs (2026-10-19 and 20, checked against the docs in the front matter). The provider choice
itself is [decision 0009](../decisions/0009-second-model-family.md); key storage is
[decision 0016](../decisions/0016-secrets-handling.md).

**Check what exists first.** Community MCP servers for a big provider's media API are common and
MIT-licensed, but the ones we found had no spend cap, no limit on which files they send out, and
extra tools (code execution, file upload, chat) the job didn't need. A small server of your own is
often a few hundred lines; use theirs as a reference.

**Local server or connector decides everything else.**

- A local stdio server is set up per repo in `.mcp.json`, so *where it is installed* can be a
  guardrail (for example, never in a kids' app repo).
- A remote server added as a claude.ai custom connector belongs to the account and shows up in
  every project, chat and phone. Any rule that relied on where it's installed has to move into
  the server. Prompt injection can now reach it from any chat, and a per-call approval is one tap,
  or none once someone picks "always allow".
- For a paid tool on a connector, keep the paid tools switched off by default. The owner turns
  them on for a short window from a page only they can log into, and while off they refuse calls.
  Read-only tools can stay on.

**Spend: put the hard cap in the provider account, not the code.** Use a separate team or
project, prepaid credit with auto top-up off, and a key restricted to the media models. With xAI,
keys take `acls` such as `api-key:endpoint:image` and per-key `qps`/`qpm`, and a $0 invoiced limit
rejects requests once credit runs out. Caps in the server (per call, session, day, month) are a
brake on mistakes, and the prepaid balance is the cap no bug can pass. Never retry a request the
API has already accepted: async video jobs are billed even when cancelled.

**Claude's connector OAuth, in practice:**

- Sign-in starts only on an HTTP `401` with `WWW-Authenticate: Bearer resource_metadata="…"`. A `200`
  carrying a tool error never prompts.
- Claude uses a Client ID Metadata Document (CIMD) only when the authorization server metadata
  advertises `client_id_metadata_document_supported: true` and `none` in
  `token_endpoint_auth_methods_supported`; otherwise it falls back to dynamic client registration.
  Leaving registration off and allowing only CIMD clients from Claude's own origin closes the
  "anyone can register a client" hole.
- The hosted apps' redirect URI is `https://claude.ai/api/mcp/auth_callback`. Claude Code uses a
  loopback redirect on any port. Discovery and token endpoints get 10 seconds, and `/token` must accept
  form-encoded bodies. Connector traffic comes from Anthropic's published egress range, which a
  WAF rule can allowlist.
- The confused-deputy risk stays even then: someone can start a connect from their own Claude
  account and send you the consent link. Show the consent page every time, and only approve
  one you just started.

**Cloudflare Workers specifics.** Cloudflare's Access-plus-OAuth MCP template pins
`workers-oauth-provider` 0.8 and has open registration turned on. Version 1.2 (2026-10) ships
browser-bound consent and upstream sign-in helpers that replace the template's hand-written
cookie and CSRF code. It also requires the exact resource URL, which is every token's audience, and
CIMD needs the `global_fetch_strictly_public` compatibility flag. To keep a hostname out of an
open-source repo, build the provider from an environment variable on the first request. Turning
off `workers.dev` doesn't turn off preview URLs; both need to be off (see
[Cloudflare Access in front of a Worker](../platforms/README.md#cloudflare-access-in-front-of-a-worker)).

**Files.** The provider's result URLs expire, so store results yourself. Accept inputs only as ids
of files the server made or the owner uploaded on purpose, never as paths, URLs or base64, so a
chat can't push someone's photo or a document out. Serve downloads through short-lived signed links
of allowlisted media types (never SVG or HTML), with `attachment`, `nosniff` and a sandbox CSP. Links
pasted into a shared chat travel with it.

## Multi-backend headless CLI routing and containment

When routing outside reviews, live doc verification, or read-only repository audits across multiple
independent headless CLIs (see [decision 0017](../decisions/0017-outside-review-for-high-stakes-work.md)
and the reusable [external-ai-router skill](../../../skills/external-ai-router/SKILL.md)), a thin
stdlib-only wrapper keeps subscription/OAuth quota buckets separated, avoids persistent PAYG keys
in shared CLI config files, and applies each harness's real containment primitives per lane.

Empirical containment and latency gotchas verified in December 2026:

- **GitHub Copilot CLI (`@github/copilot`):** `--disable-builtin-mcps --no-custom-instructions
  --disallow-temp-dir --no-ask-user --available-tools none` isolates single-turn reviews cleanly,
  and remote HTTP MCP servers connect on Turn 1 without a startup race.
- **OpenCode v2:** Always run with an ephemeral `XDG_CONFIG_HOME` and `--standalone` so global
  MCPs and plugins do not leak into the run. Never store PAYG API keys in
  `~/.local/share/opencode/auth.json`; inject opt-in PAYG credentials per run into the ephemeral
  config only. Remote MCP servers can hit a short (~300 ms) Turn-1 startup race and appear on
  Turn 2+.
- **Claude Code CLI:** `--bare` disables OAuth subscription auth and forces API-key mode. Piping
  large (~48 KB) review bundles over stdin can time out, whereas staging the bundle into an isolated
  temp directory with `--tools Read --allowedTools Read --effort medium` finishes cleanly. On
  read-only repo audits, a target repo's `.claude/settings.json` `Stop` hook can push findings out
  of `--output-format json`'s final `result` field; pass `--output-format stream-json --verbose`.
- **Grok Build CLI (`grok`, rebranded Cursor headless CLI, verified on `1.0.116 [stable]`):**
  - `--tools ""` alone did not disable tools in earlier builds; pair explicit
    `--tools`/`--disallowed-tools` **tool IDs** (`read_file`, `grep`, `list_dir`, `run_terminal_cmd`,
    `search_replace`, `write`, `web_search`, `web_fetch`, `task`) with recognized `--allow`/`--deny`
    **permission tool names** (`Bash`, `Read`, `Edit`, `Write`, `Grep`, `Glob`, `MCPTool(...)`,
    `WebFetch`, `WebSearch`, `Task`, or bare `*` — globs are invalid in the tool-name position).
  - Project-scoped `.grok/config.toml` only reads `[mcp_servers]`, `[plugins]`, `[permission]`,
    `[env]`, and `[mcp] max_output_bytes`, so `disabled_mcp_servers` there is silently ignored and
    inherited MCP servers from `~/.claude.json` still try to start. Setting all 10
    `GROK_CLAUDE_*_ENABLED=false` and `GROK_CURSOR_*_ENABLED=false` env vars marks inherited MCPs
    `[disabled]` and avoids writing `.grok/` files into audited repositories.
  - On doc/web lookup lanes, do **not** pass `--deny Read`: it blocks `search_tool` and triggers
    `stopReason=cancelled`. Rely on `--disallowed-tools run_terminal_cmd,search_replace,write,read_file,grep,list_dir,task`
    with `--allow "MCPTool(<server>__*)"`, `--allow WebSearch`, and `--allow WebFetch`. In ephemeral
    untrusted temp directories, project `.grok/config.toml` MCP servers do not auto-connect, so
    headless runs fall back to `WebSearch`/`WebFetch` against official docs.
  - With `--reasoning-effort medium`, `grok-4.7` passed read-only cross-document repo auditing in
    ~106s (grounded citations, zero writes), while ~48 KB single-spec reviews still timed out at
    150s across inline `medium`, inline `low`, and staged-file `read_file` modes.

**Prior art worth knowing:** [`hex/claude-council`](https://github.com/hex/claude-council) documents
seat-home and git-ancestor isolation across subscription-auth CLIs;
[`chaseai-yt/council`](https://github.com/chaseai-yt/council) codifies "whoever built it never
grades it" and tiered Ask/Back-and-forth/Hand-off/Loop workflows;
[`SinanTufekci/agent-intern`](https://github.com/SinanTufekci/agent-intern) wraps multiple CLI
logins as an MCP server backed by fake-CLI unit tests;
[`antonbabenko/deliberation`](https://github.com/antonbabenko/deliberation) emphasizes recording the
host's own verdict before seeing the panel and keeping dissent reasons visible; and
[`zhjai/agent-arena`](https://github.com/zhjai/agent-arena) provides an evidence-first debate
protocol with dissent preservation.

## Parallel Antigravity sessions with Git worktrees

When running multiple concurrent sessions inside one Antigravity project against a Git repository
([Projects docs](https://antigravity.google/docs/projects)), default to **`main` + New worktree**
for independent tasks. Each session gets an isolated worktree directory and branch so parallel
agents cannot overwrite each other's files, staging area, or checked-out branch, and each PR starts
from a clean baseline instead of dragging in commits from whatever branch the primary checkout has
open.

**When to choose something else:**

- **Stacked change depending on an open branch:** `<feature-branch>` + **New worktree**.
- **Continuing work on an existing branch/PR:** resume that session (Git does not allow two
  worktrees to check out the same branch simultaneously).
- **Read-only Q&A, research, or a single solo edit:** **Local** mode avoids unnecessary worktree
  clutter.
- **Two tasks editing the same files:** run sequentially or coordinate in one session (parallel
  worktrees only move the conflict to merge time).

**Gotchas:**

- **Stale local `main`:** Picking `main` forks from the local `main` ref, not `origin/main`.
  Refresh local `main` before spinning up a batch of parallel worktrees without switching the
  primary checkout's branch via `git fetch origin main:main` (or `git pull --ff-only` inside the
  worktree where `main` is checked out), or select `origin/main` after fetching.
- **Gitignored files do not carry over:** Untracked or ignored artifacts (`.env`, `node_modules`,
  `.venv`, local caches) are absent in a fresh worktree and must be installed or recreated per
  worktree when needed.
- **Worktree cleanup:** Finished sessions leave worktrees and branches behind after PRs merge.
  Clean them up periodically with `git worktree remove <path>`, `git branch -d <branch>`, and
  `git worktree prune`.

