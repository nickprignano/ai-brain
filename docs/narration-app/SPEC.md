# Unread: turn PDFs and articles into audiobooks

Drop in a PDF, a web link or pasted text, get back a clean, chaptered audiobook read by a natural
voice, and listen to it in the podcast app already on your phone: resume, speed, chapters and
lock-screen playback included.

Status: **draft spec, not built.** Written and red-teamed with Fable on 2026-12-09 (section 12;
all 11 findings folded in). "Unread" is a placeholder name for the owner to change. Section 1
recommends buying first; if the trial in 1.3 says build, the code goes in its own repo and this
file moves there as `docs/SPEC.md`. It waits its turn in the single-threaded build queue.

## 1. Build or buy

**Recommendation: buy first.** Use ElevenReader's free plan on real documents, scored with the
trial in 1.3. It uses the same ElevenLabs voices this app would, it's free for 10 hours a month
($99 a year for unlimited), and it's a native app, so lock-screen playback just works.

### 1.1 What exists (checked 2026-12-09)

| App | Price | Voices | PDF and links | Notes |
|---|---|---|---|---|
| [ElevenReader](https://elevenreader.io/pricing) | Free: 10 h a month. Ultra: $11 a month or $99 a year, unlimited within 24 h a day fair use, 150 h of offline downloads a month | ElevenLabs' own, 1,000+ | PDF, EPUB, DOCX, TXT, articles, Chrome extension; iOS, Android, web | Free plan has no offline downloads. Hours are charged once per text, at 1.0x, not on replay ([how hours work](https://help.elevenlabs.io/hc/en-us/articles/35971782968465-How-do-ElevenReader-hours-work)). Separate from ElevenLabs plans: the Starter plan's credits don't carry over. |
| Speechify | Premium about $29 a month or $159 a year ([third-party comparison](https://www.audeus.com/product-reviews/elevenreader-vs-speechify)) | 200+ | PDF up to 300 MB with original-layout view, browser extension | Offline listening falls back to the phone's built-in voices. |
| Readwise Reader | Readwise subscription | A few neural voices | Articles, PDFs, newsletters, highlights | Worth it if you'd also use it as a read-later app. |
| Voice Dream Reader | Subscription, iOS and Mac | Bundled and system voices | Strong PDF and EPUB handling | No Windows or Android. |
| Edge's Read Aloud | Free, built into Windows | Microsoft's natural voices | PDFs and pages open in Edge | No library or phone; a zero-cost baseline on the PC. |

Check the vendor's own page before paying for anything a third-party page priced.

### 1.2 What a custom app would add, honestly

| Possible reason to build | Against ElevenReader |
|---|---|
| **Learning project.** A real pipeline (extraction, cleanup, chunking, synthesis, a feed) that fits this knowledge base's AI-research goal | The real reason to build, if there is one. |
| **Cleaner PDFs.** Headers, footers, page numbers, footnote markers, equations, references and tables dropped or announced | The one possible gap. Untested: the trial in 1.3 measures it. |
| Listening in a podcast app | Not a gap. ElevenReader is already a native player. The feed here only works around the iPhone web-app audio bugs a custom app would otherwise have. |
| A free, unlimited on-device voice (Kokoro) | Small. Ultra is $99 a year; Kokoro saves at most that, with a less expressive voice and a laptop tab left open. |
| Your own library | Not a gap. Cloud voices send the same text to the same vendor, plus Cloudflare and possibly a podcast company. |

So the build is worth it only as a learning project, or if ElevenReader turns out to read PDF
noise aloud. Even then, build 0 (section 10) fixes the PDF gap with a static page and no backend.

### 1.3 Trial protocol

1. Take 5 of your own PDFs (a two-column paper, a footnoted report, a slide-deck PDF and two more)
   and 5 articles, all personal reading, not work material.
2. Listen in ElevenReader's free plan, 10 minutes each, and count noise events per 10 minutes:
   a header, footer, page number, footnote marker, table or equation read aloud, or text read
   out of order.
3. **PDFs average 2 or fewer:** stop here and keep ElevenReader (Ultra if you pass 10 hours).
   **More than 2:** do build 0 and repeat the count with its cleaned text imported into
   ElevenReader. Builds 1 to 3 start only if that still falls short, or as a deliberate learning
   project.

## 2. Goal and non-goals

**Goal.** One person drops a PDF, a link or pasted text into an installable web app, picks a voice,
sees the cost before anything is spent, and a few minutes later has a chaptered episode in a
private podcast feed.

**Non-goals.**

- One user. No sharing, no public library. Audio made from other people's articles stays private.
- **No work material at all.** Employer and customer documents never go into Unread, on any voice,
  because every path stores text in D1 and audio in R2 and lists the title in the feed. The app
  can't tell what's a work document, so this is the owner's rule; the import screen repeats it.
- No full player in the app (section 5); the podcast app is the player.
- No scanned PDFs (no OCR), EPUB, DOCX or email in v1. Pasted text covers the gap.
- No voice cloning, and no imitating real narrators or actors.

## 3. How it works

```text
PWA (behind Cloudflare Access)        Main Worker (Access)              Fetch Worker (no secrets)
  paste / URL / PDF (pdf.js) ───────▶ /api/import ──service binding──▶ fetch + Readability ─▶ text
  review: chapters, flags, cost ────▶ /api/jobs  ─▶ D1 (documents, chapters, chunks, spend)
                                      Queue consumer: chapter text ─▶ ElevenLabs ─▶ chunk MP3 in R2
  Kokoro tab on the PC (build 3) ───▶ /api/chunks/:id/audio
                                      join: one MP3 per document with ID3 chapters, in R2
  bare <audio> preview  ◀──────────── /api/audio/:id
Podcast app ◀── /feed/<secret>.xml, /ep/<secret>/<id>.mp3   (bypass: no Access, secret checked)
```

### 3.1 Inputs

- **Size cap: 300,000 characters per document** for every input (about 5.5 hours of audio), so
  the PDF, paste and join limits agree.
- **PDF.** Extracted in the browser with pdf.js (Apache-2.0); only cleaned text uploads. A PDF
  with no text layer stops at "This PDF is scanned images; Unread can't read it yet."
- **URL.** Fetched by a separate Fetch Worker that holds no secrets and no bindings, called over
  a service binding, so the Worker holding the ElevenLabs key talks to one outside host only
  ([decision 0016](../knowledge/decisions/0016-secrets-handling.md), step 6). Rules: https only;
  IP-literal and single-label hosts rejected; redirects followed by hand, at most 3, each
  re-checked; no cookies or credentials sent; bytes counted while streaming, stop at 5 MB; 10 s
  timeout; returns extracted text only. Readability (Apache-2.0) and a DOM shim (licence checked
  at build time) are bundled by Wrangler for this Worker only. When the extract is under 500
  characters (paywall, script-only page) the app asks for pasted text instead.
- **Pasted text.** Up to the cap.
- **Share.** On Android the installed app is a share target, but a shared link only pre-fills the
  import box; it never starts a fetch or a job. iPhone home-screen apps can't be share targets,
  so on iPhone: copy the link, open Unread, paste.

### 3.2 Cleanup

PDF cleanup runs in the browser on pdf.js text items, which carry position and font size.
Build 0 ships steps 1, 3, 5 and 7; steps 2, 4, 6 and 8 are added only when the corpus test
(section 9) shows they're needed.

1. **Headers and footers:** in the top or bottom 8% of the page, a line (digits masked) that
   repeats on at least half the odd pages or half the even pages is dropped, as is any line there
   that matches the document title or a chapter heading. Bare page numbers are dropped.
2. **Columns:** text items grouped into columns by x position before reading order is set, with
   full-width blocks (abstract, wide figures) kept as their own band.
3. **Hyphenation:** a line ending in a hyphen joins the next line's first word when the joined
   word is in the bundled word list; otherwise the hyphen stays.
4. **Footnotes:** superscript markers (smaller font, raised baseline) removed; footnote bodies
   (small font at the page bottom) dropped.
5. **References:** everything after a final heading named References, Bibliography, Works Cited
   or Notes is skipped.
6. **Tables:** grid-like blocks (many short items aligned in columns) become "Table skipped."
   Captions are kept.
7. **Inline noise:** numeric citations like `[12]` and `[3, 7]` removed; author-year citations only
   when they hold a 4-digit year and match a name in the reference list; bare URLs and email-like
   strings removed.
8. **Equations:** lines with a low share of dictionary words or a high share of math symbols
   become "Equation skipped."

Article cleanup is Readability's output plus step 7.

**Review screen.** Before any money is spent the owner sees each chapter with a **noise score**
and its **flagged paragraphs** (symbol-heavy, runs of very short lines, lines repeated across
pages), the character count, the voice and the cost, and can untick chapters or edit text.

**Optional "Tidy with Claude"** (question Q4). One Claude call per chapter fixes reading order,
describes tables in a sentence and removes leftover noise, returning text only. Output shorter
than 90% of the input (tables and equations aside) is rejected and the heuristic text kept. At
about 54,000 characters per audio hour (about 13,500 tokens each way) it costs roughly $0.01 per
audio hour on Claude Haiku 5.5 or $0.32 or more on Claude Opus 5.5 at list prices (Opus thinking
bills as output, so that's a floor). It sends the text to Anthropic too, and adds a Claude key
with its own cap.

### 3.3 Chapters, requests and the audio file

- **Chapters** come from the PDF outline when it has one, otherwise from headings (a font at least
  1.2 times the body size). Articles use `h2` and `h3`. With no headings, chapters are about 10
  minutes long, split at paragraph ends.
- **One request per chapter,** up to the model's per-request limit less 10% (check limits at build
  time; on 2026-12-09 the models page listed 5,000 characters for v3, 10,000 for Multilingual v2,
  40,000 for Flash v2.5). Only a chapter over the limit is split, at paragraph and then sentence
  ends, with `previous_text` and `next_text` sent where the model honours them. Request
  stitching isn't available on v3, so v3 seams inside a long chapter are unstitched.
- **One engine and one format per document.** If a job can't finish on its engine, it pauses; the
  owner can wait for the credit reset or regenerate the whole document on the other engine.
  Engines are never mixed in one file (ElevenLabs and Kokoro output different sample rates).
- **One file per document.** The queue consumer joins the chunk MP3s into one MP3: it strips each
  chunk's ID3 tag and Xing/Info header frame, writes one new header with the true length and an
  ID3 chapter table (CHAP frames, which Apple Podcasts reads), and streams the result to R2 as a
  multipart upload in equal parts of at least 5 MiB. The cap (5.5 hours at 64 kbps is about
  160 MB) keeps it within reach of a Worker. Chunk files are deleted after the join.
- **Output:** 64 kbps mono MP3 for speech, the lowest format on the owner's tier that sounds
  clean (check the format list at build time).

## 4. Voices and cost

### 4.1 Cloud: ElevenLabs (builds 1 and 2)

- Flash for everyday listening; v3 (or whatever the pricing page lists as best then, such as v4)
  for the best voices. One default voice, chosen once; each document can override it.
- The owner already has a Starter plan. On 2026-12-09 the account read a monthly allowance of
  38,200 credits with 8,810 used. The allowance is shared with everything else on the account
  (including the ElevenLabs connector in Claude).

### 4.2 On-device: Kokoro (build 3)

- [kokoro-js](https://npmjs.com/package/kokoro-js) (Apache-2.0 package and weights), 82M
  parameters, 28 English voices, runs in Chrome on the owner's Windows laptop with WebGPU.
- **Setup:** Chrome on Windows laptops uses the integrated GPU by default; set
  `chrome://flags/#force-high-performance-gpu` so it uses the RTX 3070. The generation screen
  shows the adapter name so the owner can see which GPU is working.
- **Download:** the fp32 model recommended for WebGPU is about 326 MB, cached by the browser (not
  the service worker). The model comes from Hugging Face and the scripts from a CDN, both pinned
  to versions; these are the app's only third-party calls besides ElevenLabs.
- **Reliability:** a first-run self-test generates a known sentence and checks its length and that
  it isn't silence or clipping (garbled WebGPU output has been reported on some GPUs). Each chunk
  gets the same check before upload. The tab holds a screen wake lock and should be excluded from
  Chrome's Memory Saver; a closed tab resumes at the first missing chunk.
- **Speed is unverified.** Before build 3, measure the realtime factor for a 10-minute chapter on
  the laptop and record it here.
- **Encoding:** 24 kHz mono MP3 at 48 to 64 kbps, with an encoder library loaded as an unmodified
  file. Check at build time the encoder's licence and the phonemizer's (it may bundle eSpeak NG,
  which would be GPL-3.0); decide vendoring or CDN then. Kokoro reads sentence by sentence, so
  there's no cross-chunk intonation context.

### 4.3 Cost per hour of audio

Narration runs at about 900 to 1,000 characters a minute, so **one hour is about 54,000 to
60,000 characters** (this spec uses 54,000). A 2,000-word article is about 12,000 characters
(13 minutes). A 30-page two-column paper can be 90,000 to 150,000 characters (1.7 to 2.8 hours)
before references are dropped.

| Engine | Price | Per hour of audio |
|---|---|---|
| ElevenLabs Flash, API | $0.04 per 1,000 characters ([API pricing](https://elevenlabs.io/pricing/api)) | about $2.16 |
| ElevenLabs v3 or Multilingual v2, API | $0.08 per 1,000 characters | about $4.32 |
| Owner's Starter allowance | 38,200 credits a month | **Unverified.** If one credit is one v3 character: 0.7 h of v3, 1.4 h of Flash. The pricing page instead lists 75,000 v3 or 150,000 Flash characters for Starter: 1.4 h or 2.8 h. A 1,000-character test on each model, then a read of the usage page, settles it. |
| Kokoro on the PC | electricity | $0 |
| ElevenReader Ultra | $99 a year | about $0.28 an hour at 30 hours a month |

**Yearly view.** At 5 to 30 listening hours a month, buying costs $0 (under 10 hours) to $99 a
year. ElevenReader Ultra beats the API once you listen more than about 3 to 4 hours of v3 a
month, or 6 to 8 hours of Flash. Building costs three or four PRs of queue time, up to $60 a year
of ElevenLabs top-ups at the default cap, and $60 a year for Workers Paid if the account isn't on
it already (needed for the CPU time Readability and the join use).

### 4.4 Spend controls

- **Cost shows before a job starts,** in characters and dollars at list price. The app doesn't
  claim a job is "covered by the allowance", because the allowance is shared.
- **Provider-side hard cap.** Starter has no usage-based billing. Spending past the allowance is
  ElevenLabs' Pay As You Go balance, bought by hand ($5 minimum) with auto top-up **off**, so the
  account stops when the balance hits zero. The production key also gets a per-key credit quota
  if Starter offers one (the API-keys docs list it; check at build time).
- **App-side caps,** in D1, failing closed (no cloud job starts if the counter can't be read):
  a monthly cap of $5 at list price, and a per-document cap in dollars, default $4 (about 100,000
  characters on Flash or 50,000 on v3). Longer documents go to Kokoro once it exists, or the owner
  raises the cap for that one document.
- **Spend is counted when a request is sent,** not when it succeeds. Before each call the consumer
  checks R2 for that chunk's audio, so a queue redelivery after a failed write doesn't pay twice.
  A quota-exceeded answer pauses the job; it isn't retried.

## 5. Listening

### 5.1 Private podcast feed (the player)

- `/feed/<secret>.xml`: RSS 2.0 with one episode per finished document, newest first, its title
  and chapter list in the show notes, the document's MP3 as the enclosure with its exact length,
  stable episode GUIDs, `<itunes:block>yes</itunes:block>` and `X-Robots-Tag: noindex`. A
  per-document "keep out of the feed" switch, and no source link in the notes by default.
- `/ep/<secret>/<id>.mp3`: the audio, checked against the same secret. No separate signing key,
  so rotating the secret from settings revokes the feed and every episode URL at once. Answers
  HEAD and byte ranges (206) from R2, which podcast apps use to seek and resume.
- The secret is 32 random bytes, stored only as a hash in D1, shown once. Wrong secrets get 404,
  and a Cloudflare rate-limit rule on `/feed/` and `/ep/` slows anyone guessing.
- Apps to test in build 1: Apple Podcasts ("Follow a Show by URL"), Pocket Casts and AntennaPod.
  Record for each whether it fetches the feed from the phone or from its own servers, and prefer
  phone-fetching apps; a server-fetching app's company sees titles and chapter names (accepted
  for personal reading; work material is out of scope).
- Settings shows the last fetch time per user agent, so the owner can tell whether an app ever
  reached the feed.

### 5.2 In the app

A bare `<audio>` preview on the review and library screens, to check a voice or a chapter. No
speed control, sleep timer, synced position or offline download: the podcast app does those. Home-screen web
apps on iPhone have open WebKit bugs with background audio
([Apple forum](https://developer.apple.com/forums/thread/762582),
[WebKit 291892](https://bugs.webkit.org/show_bug.cgi?id=291892)), which is why listening lives
in the podcast app.

## 6. App, hosting and install

- **Stack.** Plain JavaScript and DOM in the browser, no build step there. One main Worker serves
  the static files (Workers static assets) and the API; Wrangler bundles the Fetch Worker's
  dependencies. D1 holds documents, chapters, chunks and spend; R2 holds audio; a Cloudflare
  Queue runs synthesis and the join, so no long work runs inside a request. Workers Paid plan
  (Readability and the join need more than the free plan's 10 ms of CPU per request).
- **Sign-in.** Two Cloudflare Access applications: one covering the whole hostname with a
  one-time PIN to the owner's own address and a 30-day session, and one bypass application for
  `/feed/*` and `/ep/*`. The Worker also checks the Access JWT on every API call, so a
  misconfigured Access rule fails closed.
- **Behind Access as an installed app.** The manifest link uses `crossorigin="use-credentials"`
  (or the manifest and icons sit on a bypassed path) so install works. A failed or redirected API
  call shows "Sign in again" and opens a signed-in page, since a cached app shell outlives the
  session. On iPhone the home-screen app has its own cookies, so it asks for the PIN once there.
- **Request checks.** Routes that spend or write require a same-origin `Origin` header and a JSON
  body, so another site can't start a job with the owner's cookie.
- **Installable.** Built with the prompt library's
  [installable web app](../knowledge/prompting/library/installable-web-app.md) recipe; API and
  audio routes are left out of the precache and answered from the network. Orientation `any`.
- **Domain.** `unread.prignano.ai` (placeholder), added by the owner in the Cloudflare dashboard.
- **Deploys.** Workers Builds from `main` after the owner merges, version upload only, the owner
  releasing it in the dashboard, `preview_urls = false` (decision 0016).
- **Storage.** At 64 kbps an hour is about 29 MB, so R2's free 10 GB holds about 345 hours.
  Audio older than 90 days is deleted by default.

## 7. Secrets and privacy

- **Keys.** `ELEVENLABS_API_KEY` is a Worker secret on the main Worker only, pasted by the owner
  from Bitwarden into the Cloudflare dashboard (decision 0016). Scope: text to speech, plus usage
  read if the app ever shows the remaining allowance. Local development uses a separate key with
  a per-key quota of 10,000 credits, in `.dev.vars` (gitignored). The Fetch Worker has no secrets.
  If Q4 is yes, `ANTHROPIC_API_KEY` is added the same way with its own workspace cap. Each key's
  vault entry notes where it's deployed. Never in the repo, a claude.ai environment, tests or chat.
- **Tests never call** ElevenLabs, Claude or Cloudflare; they use recorded fixtures.
- **What leaves the device.** PDF files never leave the browser. Cleaned text goes to D1, and for
  cloud voices to ElevenLabs; the start button reads "This text will be sent to ElevenLabs". How
  ElevenLabs retains or uses API text is *unverified*: link and summarise its data-use terms
  before build 1. Kokoro jobs keep text in D1 too and upload their audio to R2.
- **What the Worker keeps.** Cleaned text (to regenerate with another voice), audio and spend.
  Deleting a document deletes all of it, R2 objects included.
- **Copyright.** Personal listening only: no sharing, and the feed is blocked from directories.

## 8. Failure modes

| What breaks | What the owner sees |
|---|---|
| ElevenLabs 429 or 5xx | The queue retries 3 times with backoff, checking R2 first; then the chapter shows "Failed, retry". Spend already counted stays counted. |
| Credits or the Pay As You Go balance run out | The job pauses with finished chunks kept; the owner waits for the reset, tops up, or regenerates on Kokoro. |
| Kokoro tab closed or the laptop sleeps | Done chunks kept; reopening resumes at the first missing chunk. |
| Kokoro output garbled | The chunk check fails and generation stops with "This GPU produced bad audio". |
| PDF extracts badly | Flagged paragraphs and a high noise score on the review screen, before any cost. |
| URL is paywalled or script-only | Extract under 500 characters: the app asks for pasted text. |
| Access session expired | "Sign in again", not an empty library. |
| A podcast app never fetches the feed | Settings shows no fetch from that app's user agent. |

## 9. Tests and checks

- `node --test` unit tests: cleanup on fixture text items (two-column paper, alternating headers,
  footnoted report, slide deck, equations), chunking (no request over the model limit, no
  mid-sentence split), the cost estimate, the caps (fail closed, counted on send), feed XML,
  secret checks, HEAD and Range on `/ep/`, the Fetch Worker's redirect and size rules, and the
  join (one header, reported duration and a seek to each chapter start match the chunks).
- A words test that keeps vendor and audiobook brand names out of served files.
- **Corpus test for cleanup:** 10 of the owner's own PDFs; pass is under 1 noise event per 10
  minutes on at least 8 of 10, with failures recorded here.
- Manual checklist: install on the owner's phone, play an episode in each tested podcast app with
  the phone locked, seek by chapter, sign in again after an expired session.

## 10. Build plan (waits its turn; one PR each)

0. **Cleanup page.** A static page, no backend, no keys: drop a PDF, get cleaned text with chapter
   headings as a `.txt` or EPUB to import into ElevenReader. Cleanup steps 1, 3, 5 and 7 plus the
   review screen's flags. Done when the trial's PDFs average 2 or fewer noise events per 10
   minutes in ElevenReader. If they do, stop here.
1. **Paste and URL, one cloud voice, the feed.** Main and Fetch Workers, Access, D1, R2, Queue,
   review screen with cost, spend caps, the join, the private feed and the bare preview. Done when
   an article plays in a podcast app on the owner's phone with the phone locked.
2. **PDF in the app.** Build 0's cleanup moved in, plus whichever of steps 2, 4, 6 and 8 the corpus
   test needs. Done when the corpus test passes.
3. **Kokoro on the PC.** Done when a 1-hour PDF is generated on the RTX 3070 and plays in the feed.
4. **"Tidy with Claude"** only if Q4 is yes.

Not in v1, considered: Workers AI voices (Deepgram Aura 2 at about $1.62 an hour; cheaper than
ElevenLabs but less natural, and Kokoro covers the free path), a full in-app player, EPUB and DOCX
input, OCR, a native app wrapper.

## 11. Open questions for the owner (defaults in bold)

- **Q1.** Run the trial in 1.3 before any build? **Yes; build only on its result, or as a
  deliberate learning project.**
- **Q2.** iPhone or Android? **Assumed iPhone,** which is why listening is the podcast feed.
- **Q3.** Monthly cloud cap? **$5 at list price, with a hand-bought Pay As You Go balance and auto
  top-up off.**
- **Q4.** Make "Tidy with Claude" the main PDF path instead of more heuristics, and on which model?
  **Only if build 2's corpus test fails; model is your call (about $0.01 per audio hour on Haiku
  5.5, $0.32 or more on Opus 5.5).**
- **Q5.** Name and subdomain? **"Unread" at unread.prignano.ai, placeholder.**

## 12. Red team (Fable, 2026-12-09)

Fable attacked the first draft; every finding was folded in above.

| ID | Finding | Severity | Status |
|---|---|---|---|
| RT-1 | Build-vs-buy overstated the build: only the PDF gap survives against ElevenReader, and it needs no backend | High | Fixed: 1.2 rewritten, trial protocol 1.3, build 0 |
| RT-2 | "Work documents through Kokoro" still put their text in D1, audio in R2 and titles in a feed outside Access | High | Fixed: work material out of scope entirely |
| RT-3 | Cost: $6 per-document figure was $12, allowance unverified both ways, no usage-based billing on Starter, retries could double-charge | High | Fixed: 4.3 and 4.4; allowance stays *unverified* until a test |
| RT-4 | Audio pipeline: mixed engines in one file, needlessly small chunks, no stitching on v3, a join that didn't fit a Worker, double storage | High | Fixed: 3.3 (one request per chapter, one engine, one file, specified join, 64 kbps, 300,000-character cap) |
| RT-5 | PDF heuristics miss alternating headers and equations; review screen couldn't see mid-chapter failures; acceptance was one PDF | High | Fixed: steps 1, 7, 8, noise flags, 10-PDF corpus test; Claude tidy as Q4 |
| RT-6 | Kokoro: Chrome uses the integrated GPU on laptops, model is about 326 MB, garbled-output reports, speed and phonemizer licence unchecked | Medium | Fixed in 4.2; speed and licences *unverified*, checked before build 3 |
| RT-7 | Feed: signing key couldn't be rotated from the app, query-string signatures, no Range support | Medium | Fixed: secret in the path, HEAD and 206, itunes:block, rate limit |
| RT-8 | URL fetch in the Worker holding the key defeats decision 0016's outbound-host check; SSRF rules unimplementable as written | Medium | Fixed: separate Fetch Worker with no secrets, concrete fetch rules, key scopes |
| RT-9 | Build plan built a full player and the feed twice, and iPhone listening came only in build 2 | Medium | Fixed: player cut to a preview, feed in build 1, builds split |
| RT-10 | Access plus an installed app: manifest without cookies, session expiry, CSRF, the bypass path | Medium | Fixed in section 6 |
| RT-11 | Small errors: Workers plan, bundling, paper length, break-even, tidy output check | Low | Fixed |

Still unverified, by design until a build needs them: the credit-to-character mapping on Starter,
per-key quotas on Starter, `previous_text` on v3, Kokoro's speed on the laptop, the phonemizer and
encoder licences, which podcast apps fetch from their own servers, and ElevenLabs' retention of
API text.
