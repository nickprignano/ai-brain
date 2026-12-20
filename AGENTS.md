# Instructions for AI assistants

Read [docs/guardrails.md](docs/guardrails.md) before changing anything. These are not optional:

- Never put API keys, account, org or workspace IDs, domains, IPs, emails, local user home paths,
  secrets, or employer, customer or private-project names in the repo, the knowledge base, commits
  or PR text.
- Never ask for, show or store a secret in chat. The user runs the step that handles it.
- Propose changes as pull requests. Never change a real account, deployment or spend setting
  without the owner's explicit yes.
- Code from repos with no license is reference only: use facts from it, cite it, never copy it.
- Add new knowledge to the topic page it belongs to in [docs/knowledge/](docs/knowledge/README.md)
  instead of starting a new file.
- Don't duplicate vendor docs or weekly release notes here; link to upstream docs and record only
  what we learned, gotchas, fixes, and decisions.
- When you write a prompt that will be useful again, add a generalized copy to the
  [prompt library](docs/knowledge/prompting/library/README.md).

## How to make a change

- Say what you assumed. When the ask leaves a detail open, pick the reasonable default, say which,
  and keep going. Stop to ask only when the choice changes the goal, something the owner will
  notice, or a step no one can undo.
- Write the least code that does the job: no features, options or abstractions nobody asked for,
  and no handling for cases that can't happen.
- Touch only what the task needs and match the style around it. Every changed line should trace
  back to the ask.
- Before you start, name the check that proves the task is done, and don't call it done until it
  passes in front of you.

## Checks to run

```bash
python3 scripts/leak_check.py
python3 -m unittest discover -s scripts -p "test_*.py" -v
```
