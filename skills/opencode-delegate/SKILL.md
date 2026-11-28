---
name: opencode-delegate
description: Use when the user asks to get a second opinion, red-team review, ship-check, or offload mechanical/high-token work via OpenCode (`opencode run`). Delegates scoped tasks from the current agent to OpenCode while preserving OpenCode's local project configs, model routing, and custom agents.
---

# opencode-delegate: delegate high-value tasks to OpenCode

Delegate scoped work from a primary coding agent (such as Antigravity or Claude Code) to the OpenCode CLI (`opencode run`). Running `opencode run` directly in the target working directory preserves OpenCode's local `opencode.json`, `AGENTS.md`, skills, custom agents, and model-routing configuration without requiring an MCP wrapper.

## Settings

Adjust these defaults when installing the skill (leave blank to rely on OpenCode's own directory and router defaults):

```yaml
default_review_agent: red-team   # read-only review agent configured in OpenCode (optional)
review_model: ""                 # e.g. <provider/model> (optional; omit to use OpenCode's default/router)
fast_model: ""                   # e.g. <provider/model> for cheap/bulk offload (optional)
projects_root: ""                # optional path if OpenCode project configs live in a separate tree
```

## When to use

1. **Cross-model review / red-team:** Before opening a PR, merging, or running a costly deployment/batch, ask OpenCode's read-only review agent (or a different model family) to audit the diff, plan, or config.
2. **Low-cost / high-token offload:** Delegate mechanical passes—log triage, first-pass summaries, boilerplate drafts, or bulk markdown/YAML checks—to a fast/free model tier.
3. **Context-local execution:** When the task touches a directory that already has tailored `opencode.json`, `AGENTS.md`, or OpenCode skills, run OpenCode in that directory so its local rules load automatically.
4. **Adversarial design check:** Stress-test a plan or architecture spec before committing to a multi-step build.

## How to run

Verify `opencode` is available (`opencode --version`), then invoke `opencode run` in the target project directory:

```bash
# 1. Cross-model / read-only review (uses OpenCode's configured agent & default/routed model)
opencode run --agent <review-agent> --title "<short-title>" "<review prompt>"

# 2. Fast/cheap offload with an explicit model
opencode run --model <provider/model> "<task prompt>"

# 3. Attach a specific file (diff, plan, or log) and request structured JSON output
opencode run --file <path/to/file> --format json "<prompt>"

# 4. Continue or branch an existing OpenCode session
opencode run --session <session-id> "<follow-up>"
opencode run --continue "<follow-up>"
```

### Useful flags (`opencode run`)

| Flag | Purpose |
| --- | --- |
| `--agent <name>` | Target a specific OpenCode agent (e.g. a read-only `red-team` agent) |
| `--model, -m <provider/model>` | Override the model for this run; omit to use OpenCode's configured router/default |
| `--file, -f <path>` | Attach a file (diff, log, spec) to the message |
| `--session, -s <id>` / `--continue, -c` | Resume an existing OpenCode session |
| `--fork` | Fork the session before continuing |
| `--format <default\|json>` | Use `json` when parsing output programmatically |
| `--title <text>` | Set a short session title |
| `--standalone` | Run with a private server instead of the background service |

## Workflow

1. **Scope the handoff.** State the exact goal, target files/diff, and whether the run should be read-only (review) or allowed to edit.
2. **Pick the working directory.** Run from the repo or `projects_root` subdirectory whose `opencode.json` / `AGENTS.md` should apply.
3. **Execute `opencode run`.** Omit `--model` unless you intentionally want to override OpenCode's own routing.
4. **Synthesize the result.** Summarize OpenCode's findings, dispositions, or changes concisely for the user instead of pasting raw terminal logs.

## Guardrails

- **Never pass secrets.** Do not include API keys, tokens, credentials, or private URLs in CLI arguments, `--file` attachments, or prompts.
- **Default to read-only for reviews.** Use a read-only agent (`--agent`) or explicitly instruct OpenCode not to modify files when asking for a review or second opinion.
- **Do not pass `--auto` unasked.** Never add `--auto` (auto-approve permissions) unless the user explicitly asks for unattended permission approval.
- **Keep project boundaries intact.** Verify you are in the intended directory before invoking `opencode run` so the right `opencode.json` and `AGENTS.md` are loaded.
