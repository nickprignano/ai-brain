---
title: "How an AI gateway works: a hands-on walkthrough"
summary: "Build a toy AI gateway (mitmproxy, LiteLLM) to see TLS inspection, recognition, redaction and logging; its limits; and the Dec 2026 market"
topic: privacy-and-safety
status: partial
last_reviewed: 2026-12-19
sources:
  - https://docs.mitmproxy.org/stable/overview/installation/
  - https://docs.mitmproxy.org/stable/concepts/certificates/
  - https://docs.mitmproxy.org/stable/concepts/modes/
  - https://docs.litellm.ai/docs/proxy/quick_start
  - https://docs.litellm.ai/docs/proxy/guardrails/pii_masking_v2
  - https://developers.cloudflare.com/ai-gateway/features/
  - https://developers.cloudflare.com/ai-gateway/features/dlp/
  - https://developers.cloudflare.com/ai-gateway/usage/providers/anthropic/
  - https://developers.cloudflare.com/ai-gateway/integrations/coding-agents/claude-code/
---

# How an AI gateway works: a hands-on walkthrough

An "AI gateway" is anything that sits between people or apps and AI services and gets to say
yes, no, or "yes, but with that part removed". This page builds a toy one on your own computer so
you can watch every step, from the network level up. It is for learning, not a product to deploy.

Checked 2026-12-19: the mitmproxy lab (Parts 1 to 3) was run end to end on Linux, through the
addon below, against the real Anthropic API with a fake key, and so was the basic LiteLLM setup
in Part 4. The Windows commands follow the tools' own docs but weren't run on Windows here.

## The idea in one picture

```mermaid
flowchart LR
  App["App or browser"] -->|"1. steer"| GW["Gateway"]
  GW -->|"2. decrypt (TLS inspection)"| GW
  GW -->|"3. recognize: is this AI?"| GW
  GW -->|"4. policy: allow, block, redact"| GW
  GW -->|"5. log"| Log[("Log")]
  GW -->|"re-encrypt"| AI["AI service"]
```

There are two ways traffic gets to a gateway, and the difference matters more than any product:

- **Cooperative (an API gateway or LLM proxy).** The app is configured to send its AI calls to the
  gateway's URL instead of the provider's: a base-URL setting. Nothing is decrypted against the
  app's will, because the app talks to the gateway on purpose. LiteLLM and Cloudflare AI Gateway
  work this way. Good for apps you own; useless for apps you don't.
- **Network-level (a forward proxy with TLS inspection).** The gateway sits in the traffic path and
  catches everything, including apps that never heard of it. To read HTTPS it must pretend to be
  every website, which only works on devices that trust its certificate authority (CA). This is
  how corporate secure web gateways see AI use. mitmproxy is the free tool for learning it.

**Steering** (how traffic reaches a network gateway): an explicit proxy setting (system proxy, a
PAC file, or `HTTPS_PROXY`), transparent redirection at a firewall or router, or a local agent
that captures traffic on the device (mitmproxy's local capture mode does this for one process).

**Recognizing AI traffic** happens in two layers. Before decryption, the gateway sees only the
hostname the client asks for (the TLS SNI), the IP and the volume, which is enough to allow or
block whole services (`api.anthropic.com`, `api.openai.com`, `claude.ai`). After decryption it
sees the path (`/v1/messages`, `/v1/chat/completions`), the JSON body (model, prompt, files) and
the headers, which is what redaction and logging need.

## Part 1: install mitmproxy and trust its CA (about 15 minutes)

On Windows, use the installer from [mitmproxy.org](https://mitmproxy.org/) or the Microsoft Store
(updates itself). On macOS (Apple Silicon only) `brew install --cask mitmproxy`; on Linux the
standalone binaries; anywhere with Python, `uv tool install mitmproxy`.

Start the web UI: `mitmweb`. It listens as a proxy on `127.0.0.1:8080` and opens a page in your
browser that lists every request. The first run creates its CA in `%USERPROFILE%\.mitmproxy`
(`~/.mitmproxy` elsewhere).

Trust the CA **for your user only**, so it's easy to remove (PowerShell):

```powershell
certutil -user -addstore Root "$env:USERPROFILE\.mitmproxy\mitmproxy-ca-cert.cer"
```

Windows asks you to confirm. (mitmproxy's docs show the machine-wide `certutil -addstore root`,
which needs an admin prompt; the `-user` form keeps it to your account.) Alternatively, set your
proxy to `127.0.0.1:8080` and open `http://mitm.it` for guided installers per platform.

**Why this step is the whole trick.** That CA can sign a certificate for any website, and your
machine now believes it. Anyone who gets the private key in `.mitmproxy` can read your HTTPS
traffic. A company's gateway CA is pushed to managed devices the same way, which is also why it
can't see devices it doesn't manage.

## Part 2: watch an AI call get decrypted

No API key is needed: a call with a fake key still travels all the way to the provider and comes
back with an authentication error, and you see the whole exchange.

```powershell
curl.exe -x http://127.0.0.1:8080 https://api.anthropic.com/v1/messages `
  -H "x-api-key: not-a-real-key" -H "anthropic-version: 2023-06-01" `
  -H "content-type: application/json" `
  -d '{\"model\":\"claude-haiku-5-5\",\"max_tokens\":16,\"messages\":[{\"role\":\"user\",\"content\":\"hello from test@example.com\"}]}'
```

The reply is `{"type":"error","error":{"type":"authentication_error",...}}`. In the mitmweb page,
open the flow: host, path, every header (including `x-api-key`, in clear text) and the prompt.
That is exactly what a TLS-inspecting gateway sees.

If `curl.exe` fails with a revocation error (`CRYPT_E_NO_REVOCATION_CHECK` or `0x80092012`), add
`--ssl-no-revoke`: Windows' TLS stack tries to check revocation for mitmproxy's made-up
certificates and can't. Real inspection products publish revocation info to avoid this.

**Try an app that doesn't cooperate.** Run a Python script that uses the Anthropic SDK with
`$env:HTTPS_PROXY = "http://127.0.0.1:8080"` set. It fails with a certificate error, because
Python ships its own CA list and ignores the Windows store. Point it at the CA file and it works:

```powershell
$env:SSL_CERT_FILE = "$env:USERPROFILE\.mitmproxy\mitmproxy-ca-cert.pem"
```

(The SDK's HTTP client, httpx, reads `SSL_CERT_FILE`.) This is the real-world pain of network
inspection: every runtime with its own trust store (Python, Node, Java, Git, many desktop apps)
needs its own fix, and each unfixed one either breaks or has to be exempted.

To capture one program without touching proxy settings, use local capture mode:
`mitmweb --mode local:python` (Windows, macOS and Linux).

## Part 3: make it a gateway (recognize, block, redact, log)

Save this as `ai_gateway.py` and run `mitmweb -s ai_gateway.py`. It is about 50 lines and does
the four jobs every AI gateway does.

```python
"""A toy AI gateway as a mitmproxy addon: recognize, block, redact, log."""
import json
import re
import time

from mitmproxy import http

# Hosts we treat as "AI services". Real gateways keep a much longer, updated list.
AI_HOSTS = {
    "api.anthropic.com": "Anthropic API",
    "api.openai.com": "OpenAI API",
    "generativelanguage.googleapis.com": "Gemini API",
    "api.x.ai": "xAI API",
}
ALLOWED = {"api.anthropic.com"}  # policy: only this AI service may be used

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
SECRET_HEADERS = {"x-api-key", "authorization", "cf-aig-authorization"}


def request(flow: http.HTTPFlow) -> None:
    host = flow.request.pretty_host
    service = AI_HOSTS.get(host)
    if service is None:
        return  # not AI traffic: pass through untouched

    # 1. Policy: block AI services that aren't allowed.
    if host not in ALLOWED:
        flow.response = http.Response.make(
            403, f"Blocked by policy: {service} is not an approved AI service.\n",
            {"Content-Type": "text/plain"})
        log(flow, service, action="blocked")
        return

    # 2. Redact: replace email addresses in the prompt before it leaves.
    body = flow.request.get_text(strict=False) or ""
    redacted, count = EMAIL.subn("[EMAIL]", body)
    if count:
        flow.request.set_text(redacted)
    log(flow, service, action="redacted" if count else "allowed", redactions=count)


def log(flow: http.HTTPFlow, service: str, **extra) -> None:
    # 3. Log: who, where, which model, how big. Never log the keys themselves.
    try:
        model = json.loads(flow.request.get_text(strict=False) or "{}").get("model")
    except ValueError:
        model = None
    headers = {k: ("<redacted>" if k.lower() in SECRET_HEADERS else v)
               for k, v in flow.request.headers.items()}
    entry = {
        "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "client": flow.client_conn.peername[0] if flow.client_conn.peername else None,
        "service": service, "path": flow.request.path, "model": model,
        "bytes": len(flow.request.raw_content or b""), "headers": headers, **extra,
    }
    with open("ai-gateway-log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
```

Run the Part 2 call again: the prompt now reaches the provider as `hello from [EMAIL]`, and
`ai-gateway-log.jsonl` gets a line with the model, size and `"action": "redacted"`. Send anything
to `https://api.openai.com/...` through the proxy and you get the 403 page instead.

Things this toy teaches that the brochures don't:

- **Blocking in the request hook is late.** mitmproxy connects to the real server first (to copy
  its certificate details), so the blocked host still saw a connection; only the request was
  stopped. We saw this in the test run. Block by hostname at the TLS handshake, or start with
  `--set connection_strategy=lazy`, if the connection itself must not happen.
- **Redaction by pattern is crude.** The regex misses names, addresses, code secrets and anything
  inside an uploaded file or image, and it can break a request (JSON escaping, signed payloads).
  Real products use entity detection (Microsoft Presidio, Cloudflare's DLP profiles), and still
  miss things.
- **Responses stream.** AI replies arrive as server-sent events a few words at a time. Scanning a
  response means buffering it, which delays the first word; Cloudflare's docs say the same of
  their DLP.
- **The log is now the most sensitive file you own.** The gateway saw every key and prompt. Ours
  drops key headers; logging full prompts is a separate decision with its own retention.

## Part 4: the cooperative kind (LiteLLM)

Same jobs, no decryption: the app sends to the gateway on purpose. Install the proxy with
`uv tool install 'litellm[proxy]'` (its docs warn that a bare `pip install` may pick the wrong
Python), then write `config.yaml`:

```yaml
model_list:
  - model_name: claude
    litellm_params:
      model: anthropic/claude-haiku-5-5
      api_key: os.environ/ANTHROPIC_API_KEY
general_settings:
  master_key: os.environ/LITELLM_MASTER_KEY
```

Recent versions refuse to start without a master key (an open gateway would accept anyone), so
make one, and set your provider key yourself in the same terminal (never paste it into chat):

```powershell
$env:LITELLM_MASTER_KEY = "sk-" + [guid]::NewGuid().ToString("N")
litellm --config config.yaml
```

It listens on `http://localhost:4000`. Point an app at it with the SDK's base URL
(`base_url="http://localhost:4000"`) and the master key as the app's key. The gateway checks that
key, then calls the provider with the real one, so the app never holds the provider key. That is
the same idea as the credential router in NVIDIA's NOCA (see the agents page, "Controls for
computer-use agents", [ai-brain PR #127](https://github.com/nickprignano/ai-brain/pull/127)) and
as keeping model keys in a Worker secret ([decision 0016](../decisions/0016-secrets-handling.md)).
With a database, LiteLLM hands out per-app "virtual keys" with their own budgets instead of one
master key.

Run here (LiteLLM 1.114.2, Linux, fake Anthropic key): without a master key it exits with
`UnsafeMasterKeyError`; with one, a request carrying the master key reaches Anthropic and comes
back as Anthropic's `invalid x-api-key` error, and a request with any other key is refused by the
gateway before anything leaves.

For redaction, LiteLLM's guardrails can call Microsoft Presidio (two Docker containers) before
the call: a `guardrails:` block with `guardrail: presidio` and `mode: "pre_call"`, with
`MASK` or `BLOCK` per entity type. That part follows LiteLLM's docs and wasn't run here.

## Where it fits us: Cloudflare AI Gateway

For apps already on Cloudflare Workers, the hosted, cooperative version is Cloudflare AI Gateway:
change the base URL to `https://gateway.ai.cloudflare.com/v1/{account_id}/{gateway_id}/anthropic`
and add a `cf-aig-authorization` header. Its features page (checked 2026-12-19) lists logging,
caching, rate limiting, DLP (scan prompts and responses, then flag or block), guardrails, stored
provider keys (BYOK) and routing. Two things worth knowing: the old "spend limits" feature is
marked deprecated in favour of spend and model access policies, and DLP response scanning buffers
streamed replies. Claude Code can be pointed at it with `ANTHROPIC_BASE_URL` and
`ANTHROPIC_CUSTOM_HEADERS` (see the agents page on gateways and subscriptions before trying that
with a subscription login).

## Where network gateways fall short

- **Certificate pinning.** Apps that only accept their maker's certificate (common on phones,
  some desktop apps) break under inspection. The choice is to exempt them, which means not seeing
  them, or to block them.
- **Unmanaged devices.** A personal phone or laptop doesn't trust the company CA and may not use
  the company network at all. The gateway sees nothing, or at most hostnames.
- **Detection gaps.** HTTP/3 over QUIC (UDP 443) skips TCP proxies unless it's blocked to force a
  fallback; Encrypted Client Hello can hide the hostname; AI built into other software (office
  suites, note apps, IDEs) goes to that vendor's domain, not to an AI API, so a hostname list
  misses it; new AI services appear weekly.
- **Latency and breakage.** Two TLS handshakes per connection, buffering for scans, and every
  runtime with its own trust store to fix (Part 2).
- **A high-value target.** The gateway holds a CA key that can impersonate any site and sees every
  prompt and API key in the organization. It needs the protection of the most sensitive system
  you run, and its logs need retention rules and, at work, a notice to the people being monitored.

**The alternative is the endpoint.** A browser extension or endpoint agent sees the page or app
before encryption, knows which user and app is acting, works on any network, and needs no CA. It
has to be installed and kept installed, can be disabled on unmanaged devices, and only covers the
browsers and apps it supports. Most real deployments combine both: network for coverage of known
services, endpoint for context and for traffic the network can't read. For agents, the cleanest
control is the cooperative kind: the agent can only reach a router that holds the keys.

## The market, as of December 2026

No one leads yet. Gartner splits "securing AI" into AI usage control (managing staff use of
outside AI tools), AI gateways, AI application security and AI governance, names no leader in any
of them, and expects "increased consolidation and acquisitions"
([forecast, 2026-08-26](https://www.gartner.com/en/newsroom/press-releases/2026-08-26-gartner-forecasts-the-market-for-securing-ai-will-reach-almost-5-billion-in-2027)).
It has a peer-review category for AI usage control with 39 vendors listed, not a ranking
([category](https://www.gartner.com/reviews/market/ai-usage-control)).

- **Network-level:** the secure web gateway and SASE vendors already decrypt traffic on managed
  devices, so AI detection, DLP and blocking are a feature for them (Palo Alto's Prisma, Zscaler,
  Netskope, Cisco, Cloudflare). Gartner expects major vendors to keep their lead in gateways.
- **Buying the startups** ([list of deals](https://datapace.ai/blog/alice-activefence-agent-security-consolidation)):
  Palo Alto bought Protect AI (2025, $634.5M) and the Portkey LLM gateway (closed 2026-05-29);
  SentinelOne bought Prompt Security; Check Point bought Lakera; Snyk bought Invariant Labs.
- **Still independent:** many AI usage control startups (Harmonic, Lasso, WitnessAI and others),
  often the browser-extension or endpoint route.
- **Developer-side gateways:** LiteLLM (open source) and Cloudflare AI Gateway (hosted) cover
  apps you own without an enterprise product.

Which vendor is "ahead" is our read of the deals, not a published ranking; check again before
relying on it.

## Clean up

Stop mitmweb, then remove the CA and its private key:

```powershell
certutil -user -delstore Root mitmproxy
Remove-Item -Recurse "$env:USERPROFILE\.mitmproxy"
```

Check `certmgr.msc` (Trusted Root Certification Authorities > Certificates) for any leftover
"mitmproxy" entry, clear any `HTTPS_PROXY` or `SSL_CERT_FILE` you set, and turn off a system proxy
if you turned one on. The cleanup commands weren't run on Windows here; the certmgr check is the
one to trust.
