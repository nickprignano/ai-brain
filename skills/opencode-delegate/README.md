# opencode-delegate: delegate high-value tasks to OpenCode

A generalized skill that lets a primary coding agent (such as Antigravity or Claude Code) delegate scoped work to the OpenCode CLI (`opencode run`)—for cross-model red-team reviews, low-cost/high-token triage, and context-local execution—while preserving OpenCode's own `opencode.json`, `AGENTS.md`, custom agents, and model routing. The skill itself is [SKILL.md](SKILL.md).

## Why `opencode run` instead of an MCP wrapper

Running `opencode run` directly in the target project directory lets OpenCode load its own per-directory configuration, custom agents, skills, and model-routing rules without flattening model selection or adding MCP server overhead.

## Install

1. Ensure `opencode` is installed and available on your `PATH` (`opencode --version`).
2. Copy [SKILL.md](SKILL.md) into your agent's skills directory (for example `~/.gemini/skills/opencode-delegate/SKILL.md` or `~/.claude/skills/opencode-delegate/SKILL.md`).
3. Optionally update the `Settings` block in `SKILL.md` to match your preferred OpenCode review agent or model IDs.

## See also

For multi-backend failover across GitHub Copilot CLI, OpenCode v2, Claude Code CLI, and Grok Build
(rebranded Cursor headless CLI) — with strict per-lane containment and 2-round multi-lab panels —
see [external-ai-router](../external-ai-router/README.md).
