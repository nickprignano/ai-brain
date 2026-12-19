---
title: "Prompt: Near-zero-cost controls for AI use on managed desktops"
summary: "Has Claude design the cheapest controls for staff AI use on a managed virtual desktop fleet, from tools already licensed, with a pilot plan and a red team"
topic: prompting
status: verified
last_reviewed: 2026-12-19
---

# Prompt: Near-zero-cost controls for AI use on managed desktops

**Use when** you run a managed desktop fleet (virtual desktops or managed laptops) and want to see,
steer and limit staff use of outside AI services before buying an AI security product.

**Paste into** the project or thread that owns that fleet's design and repos.

**Run so far:** not yet as written (written 2026-12-19 for a virtual desktop project).

It builds on [How an AI gateway works](../../privacy-and-safety/ai-gateway-walkthrough.md), which
explains the network-level versus endpoint trade-offs this prompt asks Claude to weigh.

## Placeholders

| Placeholder | What goes in | Example |
|---|---|---|
| `{{FLEET}}` | The desktop platform and how hosts are built and managed | pooled Windows multi-session virtual desktops, image-built, policy-managed |
| `{{LICENSES}}` | The licences and services already paid for, as far as known | an E3/E5-class suite, a cloud firewall, a SIEM; or "unknown, find out" |
| `{{APPROVED_AI}}` | The AI services staff are allowed to use, if decided | one enterprise chat assistant; or "not decided" |
| `{{REPOS}}` | Where the design and any code should land | the project's KB and its infra-as-code repo |

## Prompt

```text
Goal: a near-zero-cost way to secure staff AI use on {{FLEET}}. "Near zero" means
no new product and no new always-on infrastructure where avoidable: use what
{{LICENSES}} already includes, then name the cheapest add-on only where there's a
real gap. Approved AI services: {{APPROVED_AI}}.

Work through these, and check every product claim and price against current
vendor docs (cite them, with the date); don't answer from memory:

1. Inventory: which AI services are in use today, and how we'd find out
   (existing proxy, firewall or DNS logs, cloud-app discovery we already own).
2. The controls ladder, cheapest first, with cost, effort and what each misses:
   a. Identity and app access: sign-in rules that limit approved AI to work
      accounts, and blocking consumer sign-ins where the platform allows it.
   b. Browser policy: managed browser settings (extension allowlist, blocked
      AI sites, built-in DLP if licensed), since most AI use is in a browser.
   c. Desktop session policy: clipboard, drive and file transfer redirection,
      so data can't leave through the remote session instead.
   d. DNS or firewall hostname rules: allow or block whole AI services
      without decryption.
   e. Endpoint DLP on the hosts, if licensed: content-aware block or warn on
      paste and upload to AI sites.
   f. TLS inspection at a firewall or proxy: only if a gap remains; give its
      real cost, latency and breakage (pinned apps, per-runtime trust stores).
   g. A cooperative gateway for any internal apps or agents that call model
      APIs: keys held by the gateway, never on the desktop.
3. Recommend the smallest set that covers "see it, allow the approved one,
   stop sensitive data going to the rest", and say what it still misses
   (unmanaged devices, AI inside other SaaS, personal phones).
4. A pilot: one host pool or group, what to measure (blocked attempts, false
   blocks, user complaints, login time), how long, and how to roll back.
5. Red team the recommendation (bypasses, over-blocking, privacy and notice
   to staff, the log as a sensitive asset) before calling it final, and say
   what changed.

Deliver: a design note in {{REPOS}} as a pull request, a short table of the
ladder (control, cost, effort, covers, misses), and the open questions only the
owner can answer. Don't change any real tenant, policy or firewall setting;
anything that would is a step in the pilot plan for the owner to run.
Keep it public-safe: no tenant, domain, account or customer names.
```
