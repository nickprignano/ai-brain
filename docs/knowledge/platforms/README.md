---
title: "Platforms for AI apps"
summary: "Hosting AI apps: Workers (Access, key-holding deploys), Alexa skills, game rooms, installable web apps, app-wrapper sign-in, GitHub API, media GPUs and costs, ambient sound, posting to X"
topic: platforms
status: verified
last_reviewed: 2026-11-18
sources:
  - https://docs.github.com/en/rest/using-the-rest-api/getting-started-with-the-rest-api
  - https://developers.cloudflare.com/cloudflare-one/identity/authorization-cookie/validating-json/
  - https://developers.cloudflare.com/workers/ci-cd/builds/
  - https://developers.cloudflare.com/kv/api/write-key-value-pairs/
  - https://developers.cloudflare.com/kv/api/read-key-value-pairs/
  - https://developers.cloudflare.com/kv/platform/pricing/
  - https://developers.cloudflare.com/durable-objects/platform/pricing/
  - https://developers.cloudflare.com/durable-objects/platform/limits/
  - https://developers.cloudflare.com/durable-objects/concepts/durable-object-lifecycle/
  - https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html
  - https://willitrunai.com/blog/video-generation-gpu-guide-2026
  - https://rocm.blogs.amd.com/artificial-intelligence/comfyui-windows/README.html
  - https://tomshardware.com/pc-components/ram/ram-price-index-2026-lowest-price-on-ddr5-and-ddr4-memory-of-all-capacities
  - https://developers.cloudflare.com/workers-ai/platform/pricing/
  - https://docs.x.ai/developers/models
  - https://docs.x.com/changelog
  - https://docs.x.com/x-api/getting-started/pricing
  - https://support.buffer.com/article/859-does-buffer-have-an-api
  - https://developers.buffer.com/guides/integrations/claude.md
  - https://elevenlabs.io/sound-effects-terms
  - https://www.itu.int/rec/R-REC-BS.1770
  - https://developer.mozilla.org/en-US/docs/Web/API/DynamicsCompressorNode
  - https://w3c.github.io/audio-session/
  - https://developers.cloudflare.com/workers/configuration/previews/
  - https://developers.cloudflare.com/workers/wrangler/commands/
  - https://developers.cloudflare.com/workers/runtime-apis/cache/
  - https://developers.cloudflare.com/workers/platform/limits/
  - https://developer.amazon.com/en-US/docs/alexa/custom-skills/progressive-response-api-reference.html
  - https://developer.amazon.com/en-US/docs/alexa/interaction-model-design/tips-for-using-built-in-slots-for-your-skill.html
  - https://developer.amazon.com/es/docs/custom-skills/host-a-custom-skill-as-a-web-service.html
  - https://developer.amazon.com/en-US/docs/alexa/test/test-your-skill-overview.html
---

# Platforms for AI apps

Where and how AI apps run: serverless workers and their databases, sign-in from inside app
wrappers, and calling third-party APIs from them.

## Cloudflare repos worth watching

For apps and remote MCP servers on Workers, watch these for releases (GitHub: Watch > Custom >
Releases). Checked 2026-10-20 as the union of two independent searches:

- [cloudflare/workers-sdk](https://github.com/cloudflare/workers-sdk): Wrangler, Miniflare and the
  Vitest pool; the most direct signal for local dev and deploys. Releases several times a week.
- [cloudflare/agents](https://github.com/cloudflare/agents): the Agents SDK that remote MCP servers
  on Workers are built on.
- [cloudflare/workers-oauth-provider](https://github.com/cloudflare/workers-oauth-provider): OAuth
  for a remote MCP server on Workers.
- [cloudflare/mcp-server-cloudflare](https://github.com/cloudflare/mcp-server-cloudflare) and
  [cloudflare/mcp](https://github.com/cloudflare/mcp): Cloudflare's own MCP servers.
- Lower priority: [cloudflare/workerd](https://github.com/cloudflare/workerd) (the runtime),
  [cloudflare/skills](https://github.com/cloudflare/skills) (agent skills for building on
  Cloudflare), [cloudflare/sandbox-sdk](https://github.com/cloudflare/sandbox-sdk) and
  [cloudflare/ai](https://github.com/cloudflare/ai).

Skip cloudflare/miniflare: Miniflare now lives in workers-sdk.

**Microsoft overlap is thin.** Searching the cloudflare org on 2026-10-20 for Azure, Microsoft,
Windows, Entra, Intune and Teams found one Microsoft-specific repo:
[cloudflare/msft-risky-user-ad-sync](https://github.com/cloudflare/msft-risky-user-ad-sync), a
scheduled Worker that copies Entra ID risky users into groups for Zero Trust policies (small, a
handful of stars, open issues). The rest lives in
[cloudflare/cloudflare-docs](https://github.com/cloudflare/cloudflare-docs), which takes outside PRs:
about 35 Zero Trust pages on Entra ID (SSO, SCIM, Conditional Access, risky users) plus Intune
deployment, Microsoft 365 egress IPs and browser-based RDP, but nothing on Azure Virtual Desktop,
Windows 365 or VDI. Realistic ways to contribute from Microsoft experience: an issue or fix in that
small repo, a generic virtual-desktop tutorial in the docs, Windows issues in
[cloudflare/cloudflared](https://github.com/cloudflare/cloudflared) (the Tunnel client runs as a
Windows service), and an Entra ID upstream-login example for workers-oauth-provider, which no issue
asks for yet.

## Calling GitHub's API from Cloudflare Workers

GitHub's REST API requires a `User-Agent` header on every request. Browsers and curl send one
automatically, but `fetch()` in a Cloudflare Worker doesn't, so calls fail until you set one. Any
value that names your app works. Observed on a site that lists repos from a Worker, and fixed by
adding the header (2026-09).

- Unauthenticated calls are rate limited per IP (60 an hour at last check), and Workers can share
  IPs, so add a token for anything that refreshes often.

## Google sign-in inside Android app wrappers

Google OAuth refuses sign-in inside an embedded Android WebView, with the error
`disallowed_useragent`. To ship a web app that uses Google sign-in as an Android app, use a Trusted
Web Activity (TWA), which runs in real Chrome, or install it as a PWA from Chrome. Observed on
2026-09-11 while making a web app installable on Android.

- Installing the PWA from Chrome needs no build at all and is the quickest path.
- A TWA (for example built with Bubblewrap) needs a signing keystore and a matching fingerprint in
  `/.well-known/assetlinks.json`, or the app shows the browser bar.
- A PWA's service worker should never cache API routes.

## Cloudflare Access in front of a Worker

Access only protects the hostnames it covers, so both halves are needed (2026-10-18):

- **The Worker checks the Access JWT itself** (the `Cf-Access-Jwt-Assertion` header against the
  team's keys and the app's AUD tag), and the `workers.dev` and preview URLs are turned off.
  Otherwise those URLs reach the Worker without going through Access.
- **Keep PWA install working** with a second Access app on the manifest, icons and
  `/.well-known/assetlinks.json` with a Bypass/Everyone policy. The more specific path wins.
- **A lockout is recoverable.** The Cloudflare dashboard isn't behind your Access apps. To back
  out, turn off the Worker's Access check first, then delete the apps.
- The Zero Trust menus were renamed: identity providers are under Integrations, apps under
  Access controls → Applications ("Self-hosted and private"), and the AUD tag under the app's
  Configure → Additional settings (checked 2026-10-18).

## Workers Builds failures you can't see

A cloud session can't read Cloudflare's build logs. Reproduce the build locally instead: run the
build with no settings to see the failure, then with sample values plus
`npx wrangler deploy --dry-run` to see it pass. When config moves into build variables, the
deploy command has to run the step that applies them first (for example
`npm run configure && npx wrangler deploy`, and the same before `wrangler versions upload` for
preview builds). Keep preview builds strict: a build that skips quietly shows green while a
setting is missing (2026-10-19).

## Workers that hold a production key

Three Cloudflare defaults that undo a careful deploy, found red-teaming a voice-skill spec
(2026-11-18; Cloudflare's docs, not yet tested on a live Worker):

- **Version URLs are public by default on `workers.dev`.** With `workers_dev` on and no setting,
  every uploaded version gets its own URL (`<version-prefix>-<worker>.<subdomain>.workers.dev`)
  that anyone can call. An upload-only build with a manual release
  ([decision 0016](../decisions/0016-secrets-handling.md), step 6) then guards nothing: the
  uploaded version already answers requests, and versions carry the Worker's bindings, so assume
  its secrets too. Set `preview_urls = false` in the Wrangler config and confirm in the dashboard
  (Settings, Domains & Routes) that version URLs show as disabled.
- **`wrangler versions upload` (and `deploy`) delete dashboard variables** that aren't in the
  Wrangler config, unless `--keep-vars` or `keep_vars = true`. Secrets survive. An allowlist or
  ID typed into the dashboard vanishes on the next build, so keep identifiers that mustn't be in a
  public repo as secrets, and make an empty allowlist reject everything rather than allow all.
- **The Cache API does nothing on `workers.dev`.** Its calls succeed and store nothing; it needs
  a custom domain or route. On `workers.dev`, cache in KV (one write per refresh) or in memory,
  and don't build a stale-copy fallback on the Cache API.
- **Workers Free CPU is 10 ms a request**, with tolerance only for rare overruns; a low-traffic
  Worker is cold on almost every request, so measure the cold path (parsing, crypto) before
  counting on the free plan.

## Voice assistants: Alexa custom skills

Facts for a private Alexa skill that calls an AI backend (checked against Amazon's docs
2026-11-18):

- **Eight seconds, including your model call.** A skill has eight seconds to return its full
  response. Up to five progressive responses (each at most 600 characters of speech) can play
  meanwhile, but they don't extend the eight seconds. A progressive response posts to the
  request's `apiEndpoint` with its `apiAccessToken` and `requestId`. Keep the model's output short
  (a spoken answer of about 75 words is ~150 tokens) and build anything longer, like the app card,
  in code.
- **Free-form questions lose their first word.** `AMAZON.SearchQuery` needs a carrier phrase and
  must be the only slot in the utterance, and the carrier isn't in the slot value: "why does X"
  arrives as "does X". Use one intent per question word and put the word back in code.
- **A self-hosted endpoint verifies every request itself:** the `SignatureCertChainUrl` (https,
  `s3.amazonaws.com`, path under `/echo.api/` after normalizing, port 443), the signing
  certificate (dates, `echo-api.amazon.com` in its SANs, chain to a trusted root), the
  `Signature-256` header over the raw body, and a timestamp within 150 seconds; answer 400 on any
  failure. On a serverless platform with no trust store, pin the roots: Amazon's chain ended in
  cross-signed certificates for Amazon Root CA 1 and Starfield Services Root G2, not self-signed
  roots (seen 2026-11-18), so "ends in a self-signed root" rejects real traffic, and "each
  certificate signs the next" alone accepts a forged chain.
- **A developer-stage skill needs no certification** for the developer's own account: it works on
  Echo devices registered to that account and in the console simulator. *Unverified:* how
  devices on Alexa+ treat developer-stage custom skills; test it first.
- **Speech-to-text mangles AI jargon** ("cloud" for Claude, spelled-out acronyms); map the usual
  mishearings before searching, and show the heard question somewhere the user can check it.
- **Keep the session short.** An open session after an answer sends any speech that starts with a
  carrier word ("what's for dinner") to the backend as a question.

## Room codes for two-player web games

A browser game where a friend joins by a short code runs well on one Durable Object per room with
the WebSocket Hibernation API. A red team of a four-in-a-row game built on an earlier chess app's
rooms found the parts that don't show up when testing locally (2026-11-10; spec only, not yet
built):

- **Don't put a KV lookup in front of a brand-new room.** A write is visible at once where it was
  made, but can take up to 60 seconds elsewhere, and a miss is cached too (negative lookups are
  cached at the edge, 60 seconds by default). A friend on another network who types the code
  seconds after it was made can be told it doesn't exist, and keeps being told for a minute.
  `wrangler dev` uses a local KV that is consistent at once, so tests never see it. Ask the
  room's Durable Object directly: it is consistent, and an empty one answers "no such room"
  without storing anything.
- **Count every free-plan limit, not just requests.** On the Workers Free plan KV allows only
  1,000 key writes a day (one per room made), next to 100,000 Worker and 100,000 Durable Object
  requests. Past a limit, calls fail until 00:00 UTC rather than charging. The limits are per
  account, so one script hammering one game can switch off every other app's rooms, and any
  budget counter on the same account, for the rest of the day.
- **Rows written run out before requests in a turn-based room.** Durable Objects' SQLite storage
  allows 100,000 rows written a day on the Free plan, while incoming WebSocket messages count only
  one request per 20. A room that saves after every move spends a row a move, so in a
  hidden-fleet guessing game (about 100 shots a game) writes cap online play at a few hundred
  games a day long before requests do. Write only when state changes, call `setAlarm` only when
  the alarm time changes, and give each room a lifetime write cap so one player can't spend the
  account's day (2026-11-10, spec; pricing page checked that day).
- **Rate-limit by IPv6 /64, not by full address.** One home connection has a whole /64, so a
  per-address limit gives a guesser billions of fresh keys. The rate-limiting binding is also
  approximate and counted per location, so treat it as a brake and the daily cap (or, on a paid
  plan, a rate-limiting rule) as the backstop.
- **Don't award a win for disconnecting when there are no clocks.** A phone drops its socket
  when it locks, so "claim the win after 3 minutes away" lets the player who is waiting beat a
  friend whose screen turned off. Show "your friend is away" and let the waiting player leave.
- **In a hidden-information game the room keeps the secrets.** When each player hides something
  (a fleet, a hand of cards), the room holds both secrets and answers every move itself, so
  neither browser ever has the other's. Build every outgoing message with one `view(room, seat)`
  function and test it over thousands of random games for anything of the other seat's that
  isn't revealed yet (unhit squares, its seat token). Accept each secret once per game and no
  moves until both are in, or a player can move a ship after it's hit; and never hand a left
  seat to the next tokenless connection, or a stranger with the link inherits that secret
  (red team of a hidden-fleet game spec, 2026-11-10).
- **A hidden-card leak isn't only card codes.** Scanning messages for the other player's cards
  misses a leak as a hand name ("pair of eights"), an early winner, a win chance or a deck index.
  Test non-interference instead: play the same seat's actions over two deals that differ only in
  what that seat can't see, and require its messages to be byte-for-byte identical until the
  reveal. Run the same check on what a computer opponent and an odds helper are given. Node tests
  of the room logic don't see the Durable Object's own WebSocket code, so run a smaller version
  through the real object under `wrangler dev` too. Reveal only once no betting decision is left:
  an all-in that isn't called yet, a resignation or a claim reveals nothing (card-game spec, Fable
  red team and Gemini review, 2026-11-10).
- **A Durable Object has one alarm.** Setting a turn clock with `setAlarm()` replaces the room's
  expiry alarm, so a paused or reset clock can leave a room, and its secrets, stored for good.
  Store every deadline (turn clock, disconnect grace, idle expiry, a hard expiry) and always set
  the alarm to the earliest; when it fires, handle what's due and set the next. The chess app's
  rooms already do this with one `nextAlarm(state)` function.
- **With clocks, pause them while a seat is disconnected.** In a game where timeouts auto-act
  (check or fold), a locked phone loses dozens of hands in a minute while the other player
  clicks through. Pause the clock and start no new round while a seat has no socket, against a
  total grace budget per match (3 minutes), then allow a claim. A total, not a per-disconnect
  allowance, stops disconnecting from buying thinking time. Without a timer, still give each
  decision a ceiling (5 minutes), or a losing player who keeps the app open traps the other.
- **Put the room code in the link's `#`, and make joining a tap.** `/#room=CODE` is never sent to
  a server, so it can't leak to a CDN in a `Referer`; add `Referrer-Policy: no-referrer` anyway.
  A link that connects on open lets a chat app's link preview take the second seat.
- **Hard daily caps live in a Durable Object, not the rate-limit binding.** One small counter
  object (one write per room made) caps new rooms per day for the whole app, plus a lifetime
  action budget per room, so the worst case one person can cause is a known share of the
  account's rows written (outside review of the card-game spec, 2026-11-10).
- **Keep seats fixed when rematches swap who goes first.** If a seat is "white" and turn order
  comes from move count, swapping seats for a rematch leaves each open socket holding the
  other player's color. Record the first mover per game instead.

## Real-time game rooms on Durable Objects

Turn-based rooms (above: one Durable Object per room, the WebSocket Hibernation API, a move every
few seconds) cost almost nothing. A real-time game, where the room runs the game loop and both players
send input many times a second, is a different budget. Learned designing a 1v1 action game, with a
red team by a second model (2026-11-11; designed, not yet built or measured):

- **Check the platform numbers, then which of them stops you.** The Free plan allows 100,000
  Durable Object requests and 13,000 GB-s of duration a day and fails past them rather than
  billing. Incoming WebSocket messages count 20 to 1 "for billing", outgoing ones are free, and an
  awake object is billed at 128 MB. A room with a running timer can't hibernate, so it pays
  duration for the whole match
  ([pricing](https://developers.cloudflare.com/durable-objects/platform/pricing/)).
- **The 20-to-1 ratio may not apply to the Free plan's daily stop.** The docs say it is for
  billing and that metrics show the real message count, so reading the usage page can't tell you.
  For two players sending 10 messages a second over a 7-minute match, the two readings give about
  227 or about 11 matches a day. Decide it with a test before building: in the last half hour
  before 00:00 UTC, send just over 100,000 messages to a throwaway room and see whether it still
  answers.
- **Cap the real-time game at a share of the day.** The limits are per account (above), so a busy
  real-time game can switch off a calm turn-based one. Count match starts (rematches included),
  room creations and starts per address in one small counter object.
- **Keep storage out of the loop.** Rows written are a separate daily limit, and a room ported
  from a turn-based game that reads and writes storage on every message spends one write per
  input. Keep the match in memory; write at match start, round end and match end, and replay the
  round if a deploy or crash restarts the object.
- **Timers don't keep time for you.** Run a fixed step with catch-up (ticks owed from the
  round's start time, a few per wake at most), put deadlines in storage alarms so they survive a
  restart, and pin `compatibility_date` at 2026-10-01 or later, where pending timers keep an
  object in memory for up to 15 minutes each
  ([lifecycle](https://developers.cloudflare.com/durable-objects/concepts/durable-object-lifecycle/)).
- **An input queue that only drops at its cap drifts to the cap.** If the server uses one input
  per tick and the browser sends one per tick, a late message leaves the queue two deeper for the
  rest of the match; a few hiccups add a third of a second of delay. Let each repeated tick
  cancel a later sample and trim to two.
- **Per-second message limits punish lag.** Counted per calendar second and closing the socket,
  they fire when a stalled TCP connection delivers its backlog at once. Use a token bucket with a
  burst, drop extra messages, and close only on sustained excess; count per match, not per
  connection, so rematches don't run into the limit.
- **Do the dodge arithmetic with the whole delay.** Input sampling, send batching, one-way trip,
  queue and tick added 170 to 270 ms at a 60 ms round trip, not the 100 ms first assumed. That
  changed the projectile speed.

## Home-screen web apps (iOS and PWA installs)

Things that differ from Android and desktop when a web app is added to an iPhone home screen
(2026-10-19; sign-in not yet checked on a real device):

- **Icons.** iOS paints transparent corners black, so ship a square, opaque `apple-touch-icon`.
- **Speech.** Speech recognition can be refused inside a home-screen app. Fall back to the
  keyboard's mic button rather than telling users to change settings.
- **Sign-in.** The app keeps its own login, separate from Safari's. Google sign-in and Access
  sign-in leave the app briefly; a PIN form inside the app doesn't.

Learned making a static canvas game installable (2026-11-08; checked in headless Chromium, real
devices not yet):

- **Storage is separate too.** The home-screen app gets its own `localStorage`, so scores or
  settings saved in Safari don't carry over.
- **Status bar.** `apple-mobile-web-app-status-bar-style: black-translucent` forces white status
  text, which disappears on a light theme. `default` follows `theme-color` (iOS 15+); set that
  meta from the page's background when the theme toggles.
- **Sound stops after a lock.** iOS leaves the Web Audio context `interrupted` after the phone
  locks or the app goes to the background. Call `resume()` on every tap, not only the first.
- **Double-tap zoom.** Fast taps on a button zoom the page; `touch-action: manipulation` stops it.
- **No install prompt.** Safari never fires `beforeinstallprompt`; show "Share, then Add to Home
  Screen" instead. iPadOS reports itself as a Mac, so test for touch points too.
- **Service worker caching traps.** Cloudflare Workers static assets redirect `/index.html` to
  `/`, and a redirected response can't answer a navigation, so cache the page as `/`. Fetch the
  precache with `cache: 'reload'`, or a new version can store old files from the HTTP cache. If
  the worker calls `clients.claim()`, `controllerchange` fires on the first visit too, so reload
  only after the player asked for the update.
- **Checking it.** Lighthouse no longer has a PWA category. Chrome DevTools Protocol
  `Page.getInstallabilityErrors` gives Chrome's own verdict, and stopping the local server (not
  `setOffline`, which can miss service worker fetches) proves offline play. Nothing on Linux
  can test iOS install, so keep a short manual list for a real iPhone.
  The full recipe is the [installable web app prompt](../prompting/library/installable-web-app.md).

Learned on a second canvas game, a terminal plus a reflex game (2026-11-09; headless Chromium at
phone and desktop sizes):

- **`hidden` loses to CSS.** A rule such as `.prompt { display: flex }` overrides the `hidden`
  attribute, so add `[hidden] { display: none !important; }`.
- **Hover sticks on phones.** A tapped button keeps its `:hover` style; put hover rules inside
  `@media (hover: hover)`.
- **Glow without `shadowBlur`.** It is slow on iPhones. A wide, faint stroke under a thin, bright
  one with `globalCompositeOperation = 'lighter'` looks the same and stays fast.
- **A fixed-shape playfield wastes a portrait phone.** A 1000 × 600 field scaled to fit left a
  thin strip of sky on an upright phone; choosing a tall field at game start fixed it.
- **Flash safety as a pure, tested limiter.** For a game with explosions, the game logic asks a
  limiter for each glow (at most 3 a second, each under a quarter of the playfield, none when
  reduced motion is on), so the WCAG 2.3.1 limit is checked by unit tests, not by eye.

Learned on a generative line-art screensaver with 18 styles (2026-11-10; [Vibes](https://github.com/nickprignano/vibes),
art and tests in [prignano-theme](https://github.com/nickprignano/prignano-theme) `art/` and `tools/`):

- **Scan the real frames for flashes.** Art that is generated can't be checked by eye or by a
  limiter in the game logic. Step the page at a fixed 1/60 s in headless Chromium, measure relative
  luminance in a grid of cells, and count WCAG 2.3.1 general and red flashes: a pair of opposing
  changes of at least 0.1 within a second, the darker side under 0.8, over more than a quarter of a
  10° field (about 341 × 256 px at 1024 × 768)
  ([W3C](https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html)).
  Measure a quarter-size copy of each frame and run pages in parallel: 18 styles × 3 seeds plus
  every hand-over took about 75 minutes, too slow for CI, so it gates the pull request instead.
- **Stripes need their own limits.** Repeating line patterns can trigger seizures without any
  flash. We set our own limits (repeat at least 4% of the screen height, thin lines, contrast at
  most 4:1 over the background, motion under half a repeat per second) and test them across 1000
  seeds and phone to desktop sizes. Measure the gap between parallel lines in the drawn output: a
  style's declared repeat was wrong at phone size and only the measurement caught it.
- **Crossfade the right way.** Fading the old picture out while fading the new one in dims the
  midpoint, a luminance dip on every hand-over. Draw the new picture at full opacity and fade the
  old one out on top. Between two repeating patterns, fade through the background instead, since
  two overlaid grids make a moiré.

From design-stage red teams of a 3D racing game for kids (2026-11-10 and 11, not yet built; two
passes with a second model):

- **Measure road patterns by distance along the road, at the highest reachable speed.** In
  perspective, near marks move faster on screen but are longer by the same factor, so a fixed
  screen point sees speed ÷ period cycles a second at every depth. A 20 m period at 60 m/s is
  3 flashes a second, WCAG's limit, not half of it; we use 40 m at the 66 m/s a car can reach
  downhill or pushed. The first 20 m of road fills about half the screen, so nothing periodic
  should span the road's width.
- **A luminance cap alone is weak on dark scenes.** A 0.08 step is 1.14:1 between mid greys and
  over 2:1 between near-blacks, so a night track can flicker hard while staying "under" a fixed
  cap. Cap the ratio too ((lighter + 0.05) / (darker + 0.05) at most 1.25, our own default) and
  keep alternating colors in one hue family.
- **Scenery passing the screen edges flashes more than the road.** Trees spaced so 6 passed a
  second per side would fail, since one near tree covers enough of a 16 × 9 cell grid to count.
  Space low obstacles 40 m apart, set tall thin things well back from where a car can drive, and
  check by projecting each object's box through the real camera in a Node test.
- **In 3D, check rendered luminance, not the palette.** Sun-lit flat-shaded hills render
  neighboring facets about 0.15 apart (a 15° tilt each way, sun at 45°), sweeping past several
  times a second, while every palette color passes. Bake the ground's shading into vertex colors
  where a test can hold neighbors within the cap, light only cars and objects, and skip tone
  mapping so the tested colors are the shown ones.
- **Shimmer is invisible to a flash scan.** Cell averages can't see a sub-pixel lane line
  crawling or a night window twinkling. Make lines wide, low-contrast and mipmapped, and put "no
  shimmer" on the real-phone checklist.

## Running open image, video and audio models on your own PC

For language models and a GPU buying guide, see
[Hardware for AI research on your own PC](local-ai-hardware.md).

Checked 2026-10-20 for a Windows PC (ComfyUI, NVIDIA):

- **VRAM decides what loads; system RAM is the overflow.** 16 GB runs every image and audio model and
  LTX-2.3 video with offloading; 24 GB runs Wan 2.2 14B at 720p in FP8, the open quality benchmark;
  full-precision Wan needs 54-65 GB ([Will It Run AI](https://willitrunai.com/blog/video-generation-gpu-guide-2026)).
  Pair 16-24 GB cards with 64 GB of RAM or more.
- **One bigger card beats two.** ComfyUI doesn't split one image or video job across GPUs, and a used
  24 GB RTX 3090 beats a faster 16 GB card for video.
- **NVIDIA first on Windows.** AMD's Ryzen AI Max+ 395 loads big models in its shared memory but ran a
  Wan 2.2 640x640 clip in 27 minutes, needs Python 3.12, and ComfyUI's install can replace its ROCm
  PyTorch with a CUDA one ([AMD ROCm blog](https://rocm.blogs.amd.com/artificial-intelligence/comfyui-windows/README.html)).
- **Local video still trails hosted video.** Open models make ~5 s clips in 10+ minutes on a 24 GB card;
  hosted APIs make longer clips with sound in a minute or two. Open stills and speech are close to hosted,
  and open speech models can clone voices.
- **Cost rarely pays back for one person.** In October 2026 GPU and DDR5 prices were up several-fold
  on a memory shortage (64 GB of DDR5 at ~$989 against a $159 low,
  [Tom's Hardware](https://tomshardware.com/pc-components/ram/ram-price-index-2026-lowest-price-on-ddr5-and-ddr4-memory-of-all-capacities)).
  At a few hundred images a month, a ~$2,700 entry PC buys years of API credits. Buy for privacy,
  unlimited iteration, voice cloning or music; rent a cloud GPU by the hour to learn first.
- **ComfyUI's local HTTP API makes it an easy MCP backend.** A media MCP server can post a saved
  workflow to `127.0.0.1:8188` instead of calling a paid API, cost 0, with the same job-id polling as
  hosted video.

## Paying for image, video and speech at low volume

Checked 2026-10-20 for one person making a few images, short clips and a podcast a month:

- **A usage-billed API's spend cap isn't its cost.** xAI's media API has no monthly fee (images from
  $0.02, video from $0.02 a second, speech $15 per million characters,
  [xAI models](https://docs.x.ai/developers/models)), so light use costs a few dollars a month
  whatever the cap is. Before looking for a cheaper provider, price the actual volume.
- **A free tier is the only bigger lever.** Workers AI gives 10,000 neurons a day free on both
  Workers plans, enough for roughly 90 FLUX.2 klein 1024px images a day; overage needs Workers Paid
  ([Workers AI pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/)). It has
  image, speech and transcription models but no video, so a hosted video API stays in the kit.
- **Workers AI doesn't need a Worker.** It has a plain REST API, so a script or skill with an API
  token can call it; a Worker or MCP server is extra build for a personal tool.
- **Transcribe podcasts locally.** Whisper (whisper.cpp or faster-whisper) runs free on a CPU on
  Windows and macOS and keeps audio on the machine. Hosted transcription of an hour-long file has to
  be chunked to fit request-size limits.
- **Podcast cover art is 3000x3000.** Apple and Spotify want 3000 px (1400 minimum), above what image
  models make by default. Generate a background, set the type as SVG, render to 3000 px locally.
- **Hosted audio cleanup is another data processor.** Free web tools that enhance speech upload the
  recording; keep them off any episode with a child's voice if the data rules forbid that.


## Ambient sound made in code (Web Audio)

Learned adding white, pink and brown noise, ocean and wind to the same screensaver
(2026-11-10; [Vibes](https://github.com/nickprignano/vibes), PR #4):

- **Make noise beds in code, and use recordings for anything with events.** Noise colors (pink
  through Paul Kellet's published filter, brown through a leaky integrator), an ocean (a low-pass
  swelling on an 8 to 14 second cycle) and wind (a wandering band-pass) passed the owner's ear.
  Rain drops, stream bubbles and cricket chirps built from decaying sines all sounded fake, so
  those came from files (next section).
- **One file for the page, the audio thread and the tests.** Put the pure generators and the
  processor in one ES module, and register the processor only when `registerProcessor` exists.
  The page imports the sound list from that file, `audioWorklet.addModule()` loads it, and Node
  imports it to measure the output. There's no `import` inside the worklet (browser support for
  it has been uneven), and the service worker caches it like any other file, so it works offline.
- **Level the sounds in Node with a BS.1770 meter.** Render 30 to 60 seconds of each sound and
  apply K-weighting with 400 ms gated blocks
  ([ITU-R BS.1770](https://www.itu.int/rec/R-REC-BS.1770)). Then set each sound to −20 LUFS, or
  lower where peaks would pass −6 dBFS. K-weighting discounts bass, so brown noise needs the most
  raw gain and hits the peak limit first. Add 50 ms windows to the 400 ms ones, because a
  400 ms block averages away a startling tick.
- **`DynamicsCompressorNode` is not a limiter.** It adds makeup gain, which would undo the
  levelling ([MDN](https://developer.mozilla.org/en-US/docs/Web/API/DynamicsCompressorNode)).
  Clamp the samples in the worklet instead.
- **Order matters on Safari.** Create the `AudioContext` and call `resume()` synchronously in the
  tap or key handler, before awaiting `addModule()`, because Safari forgets the tap across an
  `await`. Drive the button from `ctx.state`, since iOS moves the context to "interrupted" after
  calls and locks. Set `navigator.audioSession.type = "playback"` where it exists so the silent
  switch doesn't mute a sound the person picked ([Audio Session](https://w3c.github.io/audio-session/)).
- **Pin `new AudioContext({ sampleRate: 48000 })`.** Then filters, levels and tests are tuned for
  one rate rather than every rate a device might run.
- **A sound panel needs to be a native `<dialog>`** when the page already uses the arrow keys and
  Space. Otherwise radio buttons and a slider fight the page's key handler. The red team caught
  this before the build.
- **Check "silent until a tap" in Playwright.** Wrap `window.AudioContext` in an init script that
  counts constructions, launch Chromium with `--autoplay-policy=user-gesture-required`, and check
  that the count is zero after taps on the art. Tap an `AnalyserNode` on the output to confirm a
  sound actually plays, offline too.

## Ambient sound loops from a sound-effects model

Learned adding rain, stream, thunderstorm, bonfire and night sounds to an installable screensaver
(2026-11-10; [Vibes](https://github.com/nickprignano/vibes), PR #5), after rain, stream and
crickets made in code with Web Audio sounded fake to the owner (noise colors, ocean and wind made
in code were fine):

- **The ElevenLabs connector can make sound effects even though no tool says so.** The generic
  flow tool takes node type `sfx` with model `eleven_text_to_sound_v2`, whose parameters include
  `loop: true` (a seamless loop) and up to 30 seconds. Read the parameters with
  `creative_get_model_schema`, not by guessing. A 30-second take cost 100 credits, although the
  estimate said 300 a take.
- **Prompt one plain sound, and name what to leave out:** "steady heavy rain with soft distant
  rolling thunder, no sharp cracks" worked first time. Crickets took a second try: "a few
  distant crickets over quiet grass and room tone" passed where "crickets chirping" sounded fake.
  Make two takes and let a person pick by ear, because the model can't judge its own output.
- **The files live on a separate CDN host** (`elevenlabsusercontent.com`). A sandbox with a domain
  allowlist may not reach it, so the person downloads the picks and uploads them.
- **Level and limit the loops, or they can startle.** The raw takes ranged from −30 to −44 LUFS,
  and the fire's pops had about 33 dB of crest. To bring the loops to −20 LUFS with peaks under −7 dBFS
  (MP3 adds up to a decibel), the limiter cut fire pops by up to 20 dB and rain drops by 15 dB.
  Lay the take end to end three times before filtering, then keep the middle copy, so the
  filters and limiter don't break the seam. Check 400 ms and 50 ms loudness against the average
  to catch sudden sounds.
- **Make the loop survive MP3 padding.** Store the 30-second loop starting 0.25 seconds in, and
  repeat its first 0.5 seconds at the end. Then play a looping `AudioBufferSourceNode` from 0.25 to
  30.25 seconds, so it doesn't matter whether a browser trims the encoder delay.
- **Guard the async load.** A decode that a newer pick or Off has overtaken must not start. Without
  a turn counter, two copies play sample-aligned at +6 dB. Keep only one decoded file, since 30
  seconds of stereo float at 48 kHz is about 11 MB. Cache the files under their own hash, so app
  updates don't download them again.
- **License:** paid plans may use the output commercially inside apps and games. But the
  [sound effects terms](https://elevenlabs.io/sound-effects-terms) bar making it available as
  isolated audio files, samples or a sound library, and a public repo does that. Mark the files as
  outside the repo's open license, or keep them out of git. Free-plan output needs attribution
  and can't be used commercially
  ([ElevenLabs help](https://elevenlabs.io/docs/help-center/legal/can-i-publish-the-content-i-generate-on-the-platform/llms.txt)).

## Posting to X from Claude or a script

Compared on 2026-11-10 for one person posting by hand at low volume, wanting to post from chat
and from a terminal without logging in to X each time.

- **X's own API is no longer free to start.** Pay-per-use replaced the free tier on 2026-02-06,
  and from 2026-04-20 a post costs $0.015, or **$0.20 if it contains a URL**
  ([X changelog](https://docs.x.com/changelog), [pricing](https://docs.x.com/x-api/getting-started/pricing)).
  Link posts are the expensive case, which matters for someone sharing their own blog posts. X's
  official CLI, [xurl](https://docs.x.com/tools/xurl.md), handles the OAuth sign-in once and keeps the
  tokens locally, but it still needs your own developer app and credits.
- **Buffer is the free route, and it covers both chat and scripts.** Its API comes with every plan,
  Free included, through one API key on the GraphQL endpoint, and an official MCP server covers chat
  ([Buffer help](https://support.buffer.com/article/859-does-buffer-have-an-api),
  [Claude setup](https://developers.buffer.com/guides/integrations/claude.md)). You don't need an
  X developer account. The Free plan allows 3 channels and 10 scheduled posts per channel
  ([pricing](https://buffer.com/pricing)).
  - The posts guide documents only `addToQueue` and `customScheduled`. `shareNow` (publish right away)
    and `shareNext` appear only in the API reference and in the MCP tool's schema. The MCP tool
    defaults to `addToQueue`.
  - On a new Free account, each MCP response showed three rate-limit windows: 150 requests per
    15 minutes, 600 per day, and 1,000 per 30 days for each connected channel (it went to 2,000 when
    a second channel was added). Buffer documents up to 3,000 a month, and says the API key and MCP
    draw on the same budget.
  - Buffer also ships an official CLI (`npm install -g @bufferapp/cli`, reads `BUFFER_API_KEY`). It's
    complete but wordy for one-line posts, so a short PowerShell wrapper over the GraphQL
    `createPost` mutation was written instead (not yet run against a real account).
- **A connector added mid-session can reach a running cloud session.** After the owner connected
  Buffer in claude.ai, its tools appeared through tool search in a Claude cloud session that was
  already running, with no restart needed. A search of the connector directory earlier in that
  session hadn't listed Buffer. Buffer's docs give `https://mcp.buffer.com/mcp` for adding it as a
  custom connector, but the owner didn't need that here.
- **Zapier and Make are out.** Zapier removed its Twitter integration on 2023-08-31, and Make
  removed X on 2025-04-03
  ([Zapier community](https://community.zapier.com/general-discussion-13/make-is-officially-decommissioning-x-formerly-twitter-app-will-it-still-be-supported-by-zapier-48640)).
  IFTTT wasn't checked, because it's built around triggers rather than posting on demand.
- **Typefully** also has an API key with a "publish now" option and an MCP server
  ([API docs](https://typefully.com/docs/api)). A third-party page lists the Free plan at 10 posts a
  month, *unverified*, since Typefully's own pricing page didn't show plan details.
- **Most search results on X API pricing are marketing from competing posting tools.** The figures
  checked out against X's own changelog, but the framing tilts toward their products, so go to
  docs.x.com first.
