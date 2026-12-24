# external-ai-router: multi-backend non-PAYG CLI dispatcher

A reusable skill and Python 3.11+ standard-library wrapper that routes read-only reviews, live doc
checks, prior-art surveys, public-repo consistency audits, and 2-round multi-lab panels across four
independent headless CLIs: GitHub Copilot CLI (`@github/copilot`), OpenCode v2, Claude Code CLI, and
Grok Build CLI (`grok`, rebranded Cursor headless CLI). The skill itself is [SKILL.md](SKILL.md).

## Why a thin CLI wrapper instead of an MCP wrapper

- Keeps independent subscription/OAuth quota buckets isolated from each other and off PAYG API keys
  by default.
- Applies each CLI's real containment primitives per lane (ephemeral `XDG_CONFIG_HOME` for OpenCode,
  staged-file `Read` and `stream-json` for Claude Code, `GROK_CLAUDE_*`/`GROK_CURSOR_*` compat
  disables plus `MCPTool(...)` allowlists for Grok Build, and `--available-tools` scoping for
  Copilot).
- Zero third-party Python dependencies and zero persistent PAYG credentials in shared CLI config
  files.

## Files

- [SKILL.md](SKILL.md): skill instructions, lane matrix, local override config, benchmark probes,
  panel patterns, and `--allow-payg` rules.
- [scripts/dispatch_ai.py](scripts/dispatch_ai.py): stdlib-only multi-backend dispatcher.
- [scripts/bench_router.py](scripts/bench_router.py): stdlib-only benchmark harness with 3 frozen
  public-safe probes (`containment`, `ms-docs`, `red-team-audit`) and `--dry-run` support.

## Install

1. Install and sign in to whichever CLIs you use (`copilot`, `opencode`, `claude`, and/or `grok`).
2. Copy this folder into your agent's skills directory (for example
   `~/.gemini/skills/external-ai-router/` or `~/.claude/skills/external-ai-router/`).
3. Optionally create `~/.gemini/config/external-ai-router.json` (or set
   `EXTERNAL_AI_ROUTER_CONFIG` / `GEMINI_HOME`) to override `lane_chains`, `panel_slots`, or
   `blocked_path_parts` without modifying `scripts/dispatch_ai.py` (or set
   `EXTERNAL_AI_ROUTER_BLOCKED_PARTS` for comma-separated folder names in `--lane repo-audit`).
4. Run `python3 skills/external-ai-router/scripts/bench_router.py --dry-run` and
   `python3 -m unittest discover -s scripts -p "test_*.py" -v` from the repo root to verify the
   offline unit tests.
