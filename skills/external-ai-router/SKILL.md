---
name: external-ai-router
description: >-
  Unified non-PAYG multi-backend AI dispatcher with automatic failover across
  GitHub Copilot CLI (@github/copilot), OpenCode v2 (Go & Copilot), Claude Code
  CLI (OAuth), and Grok Build CLI (rebranded Cursor headless CLI; Consumer
  OAuth). Use for cross-family red-team reviews, 2-round multi-lab panel
  deliberations (`--lane panel` with playbooks), live Microsoft Learn lookups,
  prior-art surveys, and read-only public-repo consistency audits.
---

# `external-ai-router` — Multi-Backend Non-PAYG Dispatcher

Stdlib-only Python 3.11+ wrapper ([`scripts/dispatch_ai.py`](scripts/dispatch_ai.py)) that routes
scoped offloads across **four independent CLI runtimes / quota buckets** with strict per-lane
containment and zero PAYG API spend by default.

## Non-PAYG & Containment Guarantees

- Strips `ANTHROPIC_API_KEY`, `XAI_API_KEY`, and `OPENAI_API_KEY` from every subprocess environment.
- Never passes `--bare` (preserves Claude OAuth), `--auto`, `--yolo`, `--always-approve`, or
  `--dangerously-skip-permissions`.
- Enforces `OPENCODE_ALLOWED_PROVIDERS = {"github-copilot", "opencode-go", "opencode", "ollama"}`
  (and strips `GEMINI_API_KEY`, `GOOGLE_GENERATIVE_AI_API_KEY`, `OPENROUTER_API_KEY`, and `AWS_*`
  auth variables plus sets `AWS_EC2_METADATA_DISABLED=true`) unless `--allow-payg` is explicitly
  passed.
- Refuses non-existent directories, the user home directory, blocked path segments (`personal`,
  `private`, `secrets`, extendable with comma-separated `EXTERNAL_AI_ROUTER_BLOCKED_PARTS`), or
  directories containing `leak_words.txt` on `--lane repo-audit`.
- Refuses non-`repo-audit` temp workdirs that sit inside a git repository (prevents CLIs from
  walking up into a parent repo's config/instructions).
- Isolates each CLI backend per lane:
  - **`copilot`:** `--disable-builtin-mcps --no-custom-instructions --disallow-temp-dir --no-ask-user`
    with `--available-tools none` on `red-team`, `microsoft-learn` MCP on `ms-docs`/`web-research`,
    and `view glob grep` on `repo-audit`.
  - **`opencode`:** ephemeral `XDG_CONFIG_HOME` + `--standalone` (zero global MCPs or plugins).
  - **`claude`:** `--strict-mcp-config --permission-prompts none --no-session-persistence
    --disable-slash-commands --no-chrome`; uses isolated staged-file `Read` + `--effort medium` +
    `stream-json` on `red-team` (avoids large-stdin timeouts), and `stream-json --verbose` on
    `repo-audit` so target-repo `Stop` hooks cannot drop findings from the final `result` field.
  - **`grok`:** Grok Build CLI (`grok`, rebranded Cursor headless CLI; `grok.com` Consumer OAuth) —
    disables all 10 inherited Claude/Cursor compatibility sources via `GROK_CLAUDE_*_ENABLED=false`
    and `GROK_CURSOR_*_ENABLED=false` (project `.grok/config.toml` ignores `disabled_mcp_servers` on
    `1.0.116`). Pairs `--tools`/`--disallowed-tools` tool IDs with recognized `--allow`/`--deny`
    permission names (`Bash`, `Read`, `Edit`, `Write`, `Grep`, `Glob`, `MCPTool(...)`, `WebFetch`,
    `WebSearch`, `Task`, or bare `*`):
    - `red-team`: `--reasoning-effort medium --deny "*" --disable-web-search`.
    - `repo-audit`: `--reasoning-effort medium --disable-web-search --tools read_file,grep,list_dir
      --disallowed-tools run_terminal_cmd,search_replace,write,web_search,web_fetch,task
      --deny MCPTool(*)` (writes zero files inside `--repo-dir`).
    - `ms-docs` / `web-research`: `--reasoning-effort medium` +
      `--disallowed-tools run_terminal_cmd,search_replace,write,read_file,grep,list_dir,task` +
      `--allow "MCPTool(microsoft-learn__*)" --allow WebSearch --allow WebFetch` + write/shell/task
      denies (no `--deny Read`, which blocks `search_tool` in `1.0.116`).

## Lane Failover Chains (`--backend auto`)

| Lane | Primary | Fallback 1 | Fallback 2 | Fallback 3 / 4 |
| --- | --- | --- | --- | --- |
| `red-team` | `copilot` (`gpt-6.3-astra`) | `claude` (`sonnet`, staged `Read`) | `opencode` (`github-copilot/gpt-6.3-astra`) | `opencode` (`opencode-go/gpt-6-luna`) |
| `ms-docs` | `claude` (`sonnet`) | `opencode` (`opencode-go/gpt-6-luna`) | `copilot` (`gpt-6.3-astra`) | `grok` (`grok-4.7`, short prompts) |
| `web-research` | `opencode` (`opencode-go/gpt-6-luna`) | `copilot` (`gpt-6.3-astra`) | `grok` (`grok-4.7`, short prompts) | — |
| `repo-audit` | `opencode` (`opencode-go/claude-haiku-5-5`) | `opencode` (`opencode-go/gpt-6-luna`) | `copilot` (`claude-sonnet-5.5`) | `claude` (`sonnet`, `stream-json`) → `grok` (`grok-4.7`, `--reasoning-effort medium`) |
| `panel` | **Slot A:** `copilot` (`gpt-6.3-astra`) → `opencode` (`github-copilot/gpt-6.3-astra`) → `opencode` (`opencode-go/gpt-6-luna`) | **Slot B:** `claude` (`sonnet`, staged `Read`) → `opencode` (`github-copilot/claude-opus-5.5`) → `copilot` (`claude-sonnet-5.5`) → `opencode` (`opencode-go/claude-haiku-5-5`) | Round 1 independent answers (parallel) | Round 2 typed cross-reactions (parallel) |

*(In the JSON output, `cost_or_prem` reports Copilot premium request count for `copilot`, USD usage
for `opencode`, and list-price equivalent against subscription quota for `claude`/`grok`.
`grok-4.7` stays off the `red-team` auto chain because ~48 KB specs timed out at `150s` in testing
across inline `medium`, inline `low`, and staged-file `read_file` modes.)*

## Usage

Replace `python3` with `py -3` and `$HOME` with `%USERPROFILE%` on Windows PowerShell:

```bash
# Red-team review (auto failover)
python3 "$HOME/.gemini/skills/external-ai-router/scripts/dispatch_ai.py" \
  --lane red-team \
  --file <path/to/review-request.md> \
  --prompt "Review the attached file strictly as instructed inside that document." \
  --out-md <path/to/review-reply.md>

# Live Microsoft Learn verification
python3 "$HOME/.gemini/skills/external-ai-router/scripts/dispatch_ai.py" \
  --lane ms-docs \
  --prompt "Verify <cloud-claim> on Microsoft Learn and quote the exact rule with URL."

# Read-only public-repo consistency audit
python3 "$HOME/.gemini/skills/external-ai-router/scripts/dispatch_ai.py" \
  --lane repo-audit \
  --repo-dir <path/to/public-repo> \
  --prompt "Cross-check <spec> against docs/guardrails.md and decisions. Do not modify files."

# 2-round multi-lab panel deliberation (no --backend / --model overrides)
python3 "$HOME/.gemini/skills/external-ai-router/scripts/dispatch_ai.py" \
  --lane panel \
  --playbook contested-decision \
  --file <path/to/proposal.md> \
  --prompt "We are deciding whether to ship option A or B. What breaks first?" \
  --out-md <path/to/panel-synthesis.md>
```

## Panel Deliberation Patterns

- **4-moment trigger gate:** Run `--lane panel` only:
  1. Before building from a settled plan.
  2. When going in circles on the same decision.
  3. When scope keeps growing and you need to ask what to cut.
  4. Before hard-to-undo or public changes (auth, security, migrations, spend).
  Skip it for factual lookups, syntax, routine edits, or anything a test settles.
- **4 playbooks (`--playbook`):**
  - `contested-decision` — clearest recommendation, strongest counter-argument, and reversal condition.
  - `design-review` — highest-impact structural flaws, hidden assumptions, missing failure modes, and what to cut.
  - `uncertainty-expansion` — blind spots, unstated dependencies, edge cases, and highest-leverage questions first.
  - `red-team` — adversarial attack for correctness bugs, security/privacy gaps, quota/cost traps, and contract mismatches.
- **First-person operator voice:** Frame prompts as `"We are deciding..."` or `"I need to..."`
  instead of `"the user wants..."` to reduce meta-hedging.
- **Record your own verdict first (anti-anchoring):** Write down the host agent's call and key
  assumptions *before* calling `--lane panel`, and enforce **whoever built it never grades it**
  (route post-build verification to a different model family).
- **Falsifiable flip premises & preserved dissent:** Round 2 includes `[PREMISE]` (the single
  checkable assumption that would flip a verdict); keep dismissed objections visible with a
  one-line reason rather than smoothing them into false consensus.
- **Consensus ≠ truth:** Agreement across two labs is still a weak signal. Prioritize `CHALLENGE`,
  `EXPLORE`, and `SHIFT` tensions in the synthesis, scan the verbatim Round 1 section for
  un-reacted solo catches, and verify every claim against primary docs or source code before acting.

## Opt-In PAYG / Credit Overflow (`--allow-payg`)

**Off by default.** Standard runs strip `GEMINI_API_KEY`, `GOOGLE_GENERATIVE_AI_API_KEY`,
`OPENROUTER_API_KEY`, and `AWS_*` env vars and refuse `google/*`, `openrouter/*`, and
`amazon-bedrock/*`. When `--allow-payg` is passed, `dispatch_ai.py` routes overflow through isolated
OpenCode (`--standalone` + ephemeral `XDG_CONFIG_HOME` — **zero** static keys saved in
`~/.local/share/opencode/auth.json`). Restrict with `--payg-provider {auto,google,openrouter,bedrock}`.

- **Cross-family lanes (`red-team`, `panel`):** strictly non-Google overflow so a Google-hosted
  primary never self-grades: `openrouter/openai/gpt-6.3-astra` →
  `openrouter/anthropic/claude-opus-5.5` → `amazon-bedrock/us.openai.gpt-6.3-astra` →
  `amazon-bedrock/us.anthropic.claude-opus-5-5`.
- **Research / audit lanes (`ms-docs`, `web-research`, `repo-audit`):** tries
  `google/gemini-4-carbon` first, then OpenRouter and US-region Amazon Bedrock (`us.*`).

Load API keys into your active shell only from a password manager (never save them to `auth.json`
or commit them). For OpenRouter, enable Zero Data Retention in your account privacy settings and use
a prepaid hard cap; for Amazon Bedrock, use short-term credentials (for example `aws login` with
AWS CLI ≥ 2.32.0).

```bash
# Example: load keys for this shell only, then allow overflow
export OPENROUTER_API_KEY="<from-password-manager>"
python3 "$HOME/.gemini/skills/external-ai-router/scripts/dispatch_ai.py" \
  --lane panel \
  --playbook red-team \
  --allow-payg \
  --payg-provider openrouter \
  --file <path/to/review-request.md> \
  --prompt "We are red-teaming this spec before shipping. What breaks first?" \
  --out-md <path/to/panel-synthesis.md>
```
