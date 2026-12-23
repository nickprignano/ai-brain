---
title: "CPU-only hybrid estate RAG: architecture, hardening, and evaluation patterns"
summary: "How qmd fits as retrieval, the CPU-only OSS stack, the three-layer hybrid pattern for docs plus structured cloud-estate snapshots, and hard-won security, integrity, and eval gotchas"
topic: agents
status: partial
last_reviewed: 2026-12-22
sources:
  - https://github.com/tobi/qmd
  - https://github.com/asg017/sqlite-vec
  - https://github.com/qdrant/fastembed
  - https://www.sqlite.org/fts5.html
  - https://lancedb.com/
  - https://duckdb.org/
---

# CPU-only hybrid estate RAG: architecture, hardening, and evaluation patterns

When you want agents to answer questions across **both** curated Markdown documentation **and** structured cloud-estate telemetry without buying a GPU or operating a vector database daemon, pure document RAG fails quickly. This guide distills what `qmd` actually provides, the CPU-only open-source stack, a three-layer hybrid architecture for estate/inventory data, and the concrete security, data-integrity, and evaluation traps to avoid.

## What `qmd` is (and isn't)

[`tobi/qmd`](https://github.com/tobi/qmd) is the **retrieval half ("R") of RAG**, not a complete RAG system:

- Under the hood it combines **SQLite FTS5 (BM25)**, **`sqlite-vec` (dense vectors)**, **Reciprocal Rank Fusion (RRF)**, and optional local query expansion and reranking, exposed over CLI and MCP.
- Paired with an MCP-capable LLM, it becomes **agentic RAG**, where the model chooses lexical vs. semantic queries and reads exact line ranges.
- **Where it hits its ceiling:** It indexes **documents** (Markdown, notes, specs). If you chunk raw JSON inventory dumps or telemetry exports into vectors and ask *"how many pooled hosts in region X have flag Y enabled or latency > 120 ms?"*, top-K retrieval silently drops rows and breaks counts, range filters, joins, and snapshot diffs.

## CPU-only open-source RAG stack (no GPU)

Separate **Retrieval** from **Generation**, because running without a GPU affects them very differently.

### Retrieval on CPU (solved, fast, zero GPU)

| Layer | CPU-only OSS options | When to pick it |
|---|---|---|
| **Embeddings** | [`fastembed`](https://github.com/qdrant/fastembed) (`ONNX Runtime`, `int8`-quantized `bge-small-en-v1.5`, `nomic-embed-text-v1.5`) | Fast on standard laptop CPUs (~100–300 MB RAM, no PyTorch bloat). |
| **Embedded store** | **SQLite** ([`FTS5`](https://www.sqlite.org/fts5.html) + [`sqlite-vec`](https://github.com/asg017/sqlite-vec)) — what `qmd` uses<br>[**LanceDB**](https://lancedb.com/) (Arrow, disk-backed ANN + FTS + filters)<br>[**DuckDB**](https://duckdb.org/) (full SQL over JSON/Parquet/CSV + FTS/VSS) | Single portable file, zero daemon. SQLite shines up to ~50–100k chunks; LanceDB scales past 100k; DuckDB fits heavy ad-hoc tabular analytics. |
| **Service store** | **Qdrant** (single binary; dense + sparse hybrid + payload filters) | Only when multiple users/services need a shared server with strict filtering. |
| **Reranking** | **BM25 + Dense + RRF** (often sufficient on CPU), or small ONNX cross-encoders (e.g., FlashRank) | Avoid 0.6B+ LLM rerankers on CPU-only machines (pass `rerank: false` in `qmd`). |
| **Doc conversion** | Docling, MarkItDown | Only when ingesting PDFs/DOCX/XLSX into Markdown. |

### Generation without a GPU (the real bottleneck)

- **Local CPU retrieval + cloud LLM:** Best reasoning quality by far. Retrieval stays local and free on CPU; only retrieved snippets leave the machine, which makes **redaction** the primary security boundary.
- **100% air-gapped CPU-only (`llama.cpp` / Ollama, 3B–8B `Q4_K_M`):** Usable for simple Q&A and summarization, but noticeably weaker at multi-step troubleshooting and reliable tool calling.

## The three-layer hybrid estate RAG pattern

For infrastructure or cloud-estate datasets (`<estate-id>`, `<snapshot-id>`), avoid cramming prose docs and structured telemetry into a single vector store. Split them into three complementary layers behind one versioned query contract:

```mermaid
flowchart LR
    subgraph Inputs["Immutable Offline Inputs"]
        STD["Standards & Methodology Bundle"]
        VLT["Human-Approved Vault (Decisions, Risks, Runbooks)"]
        SNP["Schema-Validated Inventory & Benchmark Snapshots"]
    end

    subgraph Store["Local Hybrid Index"]
        T0["Tier 0: SQLite (FTS5 + Preaggregated Read-Only Views)"]
        CRD["Canonical Entity Cards (JSON metadata + sanitized text)"]
        T1["Tier 1 Optional: Pinned sqlite-vec + Offline ONNX or RO qmd"]
    end

    subgraph Live["Live Read-Only Tools (Separate Path)"]
        API["Control-Plane / Telemetry Queries (Budgeted)"]
    end

    STD --> T0
    VLT --> T0
    SNP --> T0
    SNP --> CRD
    CRD --> T0
    CRD -.->|"Redacted cards only"| T1
    API -.->|"Right-now operational state (never mutates snapshot)"| Agent["Agent / Consumer"]
    T0 --> Agent
    T1 -.->|"RRF hybrid fusion"| Agent
```

1. **Layer 1 — Pinned knowledge:** Methodology/standards bundles and human-merged vault Markdown (decisions, risks, assumptions, runbooks). Answers *"what should it be, and why?"*
2. **Layer 2 — Structured snapshot store (SQL, not vectors):** Immutable, timestamped offline snapshots loaded into read-only preaggregated SQL views. Answers *"what is deployed, with exact counts?"* Right-now operational state (e.g., active sessions or recent flips) stays on separate live read-only tools — never mixed ad-hoc into the snapshot DB.
3. **Layer 3 — Canonical Entity Cards:** Deterministic, concise summaries (one per resource pool, assessment run, benchmark run, or snapshot diff) linking structured IDs to standards references and vault decisions. Using **JSON metadata blocks** (e.g., inside HTML comment delimiters) instead of YAML frontmatter eliminates any YAML parser dependency.

### Tiered zero-install + optional semantic runtime

- **Tier 0 (zero-install, cloud-shell & air-gap safe):** Python 3.10+ standard library `sqlite3` (`FTS5` BM25 + preaggregated SQL views) plus small contract-specific stdlib validators generated at release time against the authoritative JSON Schemas (because Python's stdlib has no JSON Schema Draft 2020-12 validator and no YAML parser).
- **Tier 1 (optional workstation semantic layer):** Pinned/hashed `sqlite-vec` + offline `int8` ONNX embeddings (keyed by `(doc_kind, doc_id, chunk_id, content_sha256, embedding_config_sha256)` — not just card IDs, so vault and standards docs fit cleanly), **or** a read-only `qmd` MCP collection pointing solely at exported redacted cards and public standards docs.
- **Fail-open deterministic consumers:** Core collectors, validators, and benchmarks should feed the index via immutable contracts and **never** depend on RAG output for verdicts or machine-readable core fields. Narrative enrichment lives in a separate field or artifact.

### Five typed operations (CLI JSON stdout + thin stdio MCP)

Expose one narrow contract to both scripted tools and agents:

- `search_knowledge` — BM25 (Tier 0) or RRF hybrid (Tier 1) over cards, vault docs, and standards docs.
- `query_estate` — exact filtering over explicitly named preaggregated views (no raw SQL strings, no dynamic `GROUP BY`).
- `explain_entity` — one-call join uniting facts, findings, benchmarks, standards references, decisions, and open risks with per-section pagination.
- `diff_snapshots` — compares two immutable snapshots inside the same privacy mode and estate, separating real estate drift from methodology or measurement-window changes.
- `check_index` — reports health, build age vs. source observation age, storage footprint, retained lineage, FTS5 availability, and storage persistence preflight.

## Hard-won security, integrity, and evaluation gotchas

These defects surfaced during independent multi-model spec reviews before writing code and apply to almost any local estate RAG system:

| Area | Pitfall | Fix |
|---|---|---|
| **Non-circular hashing** | Storing `dbSha256` or `dbSizeBytes` inside SQLite's `meta` table invalidates the digest when written. | Close and checkpoint the DB first (`journal_mode=DELETE`), then store digests and sizes exclusively in external `manifest.json` and pointer files. Re-verify `dbSha256` on first open per process. |
| **Snapshot lineage & crashes** | Immutable per-snapshot DBs cannot know about newer or pruned snapshots; renaming staging into `snapshots/` before swapping `current.json` leaves orphans on crash. | Keep lineage in a separate mutable `catalog.sqlite` verified against on-disk manifests. Use a single-writer lock, `staging -> sealed -> published -> retired` state machine with `fsync`, startup orphan recovery, and TTL-capped UUID-only reader leases (handling open-handle deletion deferral on Windows). |
| **SQLite query hardening** | Allowing SQL filter strings conflicts with `set_authorizer` (views require `SQLITE_READ` on underlying base tables, which lets caller subqueries bypass view filters). | Replace SQL strings with a strict structured filter AST (rejecting duplicate JSON keys, booleans-as-numbers, `NaN`/`Inf`, and unbounded `in` lists/offsets). Install a **default-deny `set_authorizer`** *before* the first `prepare` (explicitly allowlisting FTS5 auxiliaries like `bm25`/`snippet`/`highlight`/`rank`), add `setlimit(...)` caps, disable `load_extension` on data DBs, and enforce monotonic deadlines (not just `set_progress_handler`). |
| **FTS5 & URI injection** | Passing raw user queries to FTS5 `MATCH` allows column-filter bypasses (`provenance:proposed`) and syntax-error leaks; `Path.as_uri()` quirks and UNC paths break `?mode=ro`. | Tokenize queries server-side, cap token count, double-quote tokens as literals, restrict to `{title body} : (...)`, and filter `provenance`/`scope` in the same SQL `WHERE`. Build URIs with `urllib.parse.quote(path.as_posix(), safe="/:") + "?mode=ro&immutable=1"`, reject UNC/`\\?\`, symlinks, hardlinks, and reparse points. Use `casefold()` + `str.find()` (never regex) for linear fallback when FTS5 is unavailable. |
| **Privacy & free-text leaks** | "Strip or scrub" free text leaves emails, UPNs, tenant domains, and resource IDs in Azure tags/errors; sibling `redacted/` and `raw-local/` dirs under one root rely on code checks instead of OS boundaries; env-var gates are trivial for a subprocess to set. | Use a **built-in, versioned field-level allowlist** with **default-deny free text** in `redacted` mode (drop tags/errors or reduce to HMAC-SHA-256 `≥ 64-bit` tokens / enums). Store `raw-local` under a separate OS-ACL'd parent directory outside agent sandboxes, unlocked via ACL-restricted token file. Stamp `meta.privacyMode` inside the DB and verify it on open. Keep `privacy_mode` and `include_proposed` off cloud-facing MCP tools; use fixed template-only error messages and uniform `NOT_FOUND` (no existence oracle). |
| **Prompt injection & provenance** | Trusting frontmatter `provenance` or working-tree branch names lets agents self-tag unreviewed notes as `approved`; PR-merged docs can still carry invisible Unicode tag characters (`U+E0000–E007F`). | Derive provenance strictly from verified pipeline outputs or **clean git blobs (`git show <commit>:<path>`)** on the default branch (defaulting unknown inputs to `proposed`). Apply NFKC + strip `Cc`/`Cf`/`Co`/`Cs` + code-point truncation + JSON-encoding across **all** scopes, and wrap MCP results as JSON with `"trust": "data-not-instructions"`. |
| **Supply chain (Tier 1)** | Floating `uvx` installs, runtime model downloads, and unrestricted `sqlite-vec` extension loading bypass local isolation. | Pin exact versions with `uv` lockfile `--require-hashes`; pre-fetch ONNX artifacts into an offline cache verified against `artifactSha256` with `HF_HUB_OFFLINE=1`; isolate `enable_load_extension(True)` to the dedicated vector DB connection and immediately disable it; mount `qmd` read-only over sentinel-verified, symlink-free exported redacted cards only. |
| **Scoped refresh & billing** | A single-pool refresh overwriting a subscription-wide snapshot fakes deletions; query row limits (`take 500`) break exact counts **and** do not cap Log Analytics scan billing. | Stamp `collectionScope`, `coverage`, and `collectionStatus` on every manifest; block incompatible diffs and never replace a complete baseline with a partial snapshot. Separate exhaustive collection (paginated control-plane reads / server-side `summarize`) from diagnostic sampling (`take`). Restrict default table plans, cap total requests/concurrency/elapsed time, and scale disk headroom checks dynamically with peak build size. |
| **Falsifiable evals & stats** | Scanning a clean synthetic fixture for leaks is tautological; `0/5` negative queries does **not** prove a 5% false-positive rate (~45.1% one-sided 95% upper confidence bound); checking verdicts alone misses silent drift in structured outputs. | Inject explicit **canary** identifiers (hostnames, GUIDs, emails, UPNs, FQDNs, IPv4/IPv6, MACs, SAS/JWT strings, high-entropy values, tainted tags), confirm they exist in `raw-local`, and assert zero matches across **every** `redacted` table, FTS5 index, card, manifest, catalog, `stderr`, lock/lease/staging dir, and vector store. Label `0/5` as a regression gate (use `≥ 59` independent negative cases for `< 5%` FPR at 95% confidence). Verify fail-open consumers with byte-for-byte canonical deterministic output projections across absent/stale/corrupt/incompatible/degraded index states. |

## Related pages

- [Mental model and concept map for enterprise AI agents](enterprise-agent-mental-model.md) — trust boundaries, tool isolation, and production readiness checks.
- [Machine-checked code](machine-checked-code.md) — using deterministic checkers instead of model self-review.
- [Hardware for AI research on your own PC](../platforms/local-ai-hardware.md) — when CPU-only stops being enough and what local hardware buys.
