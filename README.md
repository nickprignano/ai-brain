# ai-brain

A lean, public Markdown knowledge base for AI research: APIs, agents, prompting, evals,
platforms, privacy, troubleshooting, and architectural decisions.

Start at [docs/knowledge/](docs/knowledge/README.md). Reusable agent skills live in `skills/`.

## Search and tooling

Everything here is plain Markdown with zero custom framework or build step. Use whatever local
tools you prefer:

- **[`tobi/qmd`](https://github.com/tobi/qmd)** — local hybrid search (BM25 + vector embeddings +
  reranking) and MCP server over plain Markdown, with zero API token cost.
- **Obsidian + [`obsidianmd/obsidian-skills`](https://github.com/obsidianmd/obsidian-skills)** —
  optional human UI, linking, and clean web extraction (`defuddle`).

See [decision 0023](docs/knowledge/decisions/0023-retire-custom-kb-framework.md) for why the
earlier custom KB framework was retired.

## Checks

CI runs two lightweight checks on every pull request and push (Python 3.11+ stdlib only):

- **validate** — runs `python3 scripts/leak_check.py` (denywords, local home paths, emails, public
  IPv4s) and `python3 -m unittest discover -s scripts -p "test_*.py" -v`.
- **gitleaks** — scans every commit for secrets.

## Guardrails

This repo is public. Nothing in it identifies a real person's account, an employer, a customer or
a private project, and secrets never pass through it or through chat. Every change goes through a
reviewed pull request. The full rules are in [docs/guardrails.md](docs/guardrails.md).

## License

Apache-2.0 ([LICENSE](LICENSE)). See [NOTICE](NOTICE) for attributions.
