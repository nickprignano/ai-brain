# Guardrails

The rules every change to this knowledge base follows, whoever makes it: a person, a workflow or an
AI assistant. CI enforces the ones it can (marked **CI**). Reviewers check the rest.

## 1. Nothing public identifies a real account or project (**CI**: gitleaks, leak_check.py)

The repo is public. Never commit:

- API keys, tokens, account, org, workspace or project IDs
- domains, emails, hostnames, real IP ranges
- local user home paths (use `%USERPROFILE%`, `$HOME`, or a placeholder)
- prompts, transcripts or data from a private app or a real user
- employer, customer or private-project names

Write lessons as general advice ("in a personal app with per-user budgets"), not as a story about
a specific one. Use placeholders such as `<api-key>`, `<workspace-id>`, `example.com` and `10.x`.
Published identifiers that are the same for everyone, such as model IDs and API versions, are fine.

## 2. Secrets never pass through chat, the repo or the KB

Keys live in the platform's secret store or environment variables. Scripts never print them. A chat
assistant never asks for, shows or stores a secret; the user runs the step that handles it.

## 3. Every change through a PR; nothing touches a real account without a yes

Changes land through pull requests with green CI. Nothing changes a real account, deployment,
spend limit or key without the owner's explicit yes.

## 4. Respect licenses: unlicensed code is reference only

Code from repos with no license is reference only. Use facts from it, cite the source, and never
copy, adapt, fork or redistribute it. Check the license of every vendor repo or sample before using
it. This repo is Apache-2.0 ([LICENSE](../LICENSE)); see [NOTICE](../NOTICE) for what it adapts.

## 5. Free and open first; paid services need a decision

Prefer GitHub, platform-native and open-source tooling. A paid third-party service needs a decision
record saying why the free options fell short. The Claude API is the one paid service the KB's
topic depends on ([decision 0003](knowledge/decisions/0003-claude-api-as-model-provider.md)), and the
repo's own CI doesn't call it.

## 6. Works from a browser

Every step works from a browser: GitHub's web UI and Actions, or a cloud shell. No local installs
required to read, edit, or check this repo.

## 7. Every decision and lesson goes into the KB

Decisions get a record in [decisions/](knowledge/decisions/README.md) and lessons go on the topic
page they belong to.

## When a guardrail gets in the way

Don't work around it quietly. Open an issue or a decision record that says which guardrail, why,
and what the safer alternative is. A guardrail changes only by a new decision record.
