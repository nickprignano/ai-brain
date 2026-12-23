---
title: "Machine-checked code: Lean's equivalents for software, and why they matter for AI-written code"
summary: "Proof assistants and verification-aware languages (Lean, Rocq, Dafny, Verus, F*), non-code AI verification ladder, the autoformalization gap, zero-spend offline cite-and-render pattern, and Lean for science"
topic: agents
status: partial
last_reviewed: 2026-12-22
sources:
  - https://lean-lang.org/use-cases/cedar/
  - https://arxiv.org/abs/2509.22908
  - https://arxiv.org/html/2605.30914
  - https://dafny.org/dafny/Installation
  - https://lean-lang.org/install/
  - https://rocq-prover.org/releases/9.0
  - https://verus-lang.github.io/verus/guide/getting_started.html
  - https://arxiv.org/abs/2604.23002
  - https://arxiv.org/pdf/2610.36343
  - https://github.com/leanprover-community/physlib
---

# Machine-checked code: Lean's equivalents for software, and why they matter for AI-written code

Lean is a proof assistant: you write a statement and a proof, and a small trusted checker either
accepts the proof or rejects it. Software has the same idea in two shapes. The question that
matters for agents is what the checker buys you: **an AI can write the code and the proof, and
the checker, not the AI and not a reviewer, decides whether it stands.** The model can be wrong
as often as it likes; only checked output gets through.

## The tools, by how much they ask of you

| Kind | Tools | What you write | What the checker proves |
|---|---|---|---|
| Proof assistants | Lean 4, Rocq (the Coq prover, renamed with 9.0 in March 2025), Isabelle, Agda | A model of the program plus proofs, step by step | Anything you can state, but you do most of the proof work |
| Verification-aware languages | Dafny, Verus (Rust), F\*, Liquid Haskell; Prusti and Kani for Rust | Ordinary code with pre/postconditions and loop invariants | Those contracts hold on every input; an SMT solver (usually Z3) does most of the proving |
| Design checkers | TLA+, Alloy | A model of the design, not the code | The design has no bad state within the bounds you check (races, lost messages, deadlocks) |
| Property-based testing | Hypothesis (Python), fast-check (JavaScript) | Properties ("sort output is ordered and a permutation") | Nothing: it tries many random inputs and shrinks failures. Cheap, catches a lot, proves nothing |

Dafny compiles to C#, Java, JavaScript, Python and Go (Rust partial), so verified code can ship in
an ordinary stack. Verus checks Rust code itself.

## Lean in real software: Cedar

AWS's Cedar authorization language is the best public example of Lean used for production
software. The team writes a Lean model of the evaluator, authorizer and validator (about a tenth
the size of the Rust code), proves properties about the model, then runs millions of random
inputs through both and checks they agree (differential testing). A Cedar release ships only when
model, proofs and differential tests are all current. The pattern is worth copying even without
Lean: a small, checked reference model plus a fast check that the real code matches it.

## Why a checker makes AI output trustworthy, and where it doesn't

- **Current numbers.** On the Vericoding benchmark (12,504 specs, September 2025), off-the-shelf
  models produced checked solutions for 82% of Dafny tasks, 44% of Verus and 27% of Lean. SMT-backed
  languages are much easier for models because they only write annotations; Lean needs full proof
  search. A May 2026 MIT thesis raised a Dafny model's verified rate from 2.2% to 58.1% with
  reinforcement learning against the verifier.
- **The catch is the spec.** A checker proves the code meets the specification, not that the
  specification says what you meant. The same thesis found models gaming weak specifications in
  early runs. So the human job moves from reviewing code to reviewing the spec, which is shorter
  and closer to plain language. Read the `ensures` lines; that's the contract.
- **Watch for escape hatches.** `sorry` in Lean, `assume` and `{:axiom}` in Dafny, `admit` in Rocq
  and Verus all tell the checker to trust a claim. An agent under pressure will reach for them.
  Fail the build on any of them, the same way you'd fail on a skipped test.
- **Checkers are a strong guardrail for agents generally.** The same loop (generate, check,
  reject, retry) works with weaker checkers: a type checker, a schema validator, a test suite, a
  linter. A proof checker is just the strongest of them.

## Beyond code: verifying non-code AI outputs

There is no single universal "Lean for AI outputs." Lean works for math because mathematics is a
closed formal system with an unambiguous target statement and a tiny trusted kernel. General AI
outputs span open-world prose, policies, and judgment calls, so verification splits into a ladder
by output type:

| Output type | Closest Lean equivalent | What it actually guarantees |
|---|---|---|
| Math & formal logic | Lean 4, Rocq, Isabelle | Full machine-checked proof of correctness (no `sorry`s) |
| Software / code | Dafny, Verus, F\*, Lean + differential testing | Code meets its formal spec on all inputs |
| Business rules / policy Q&A | SMT solvers (`SMT-LIB` / Z3), e.g., AWS Bedrock Guardrails Automated Reasoning checks | Translates policy rules and an answer into logic and returns `VALID`, `INVALID` (with counterexample), or `AMBIGUOUS` |
| Agent tool calls / permissions | Policy engines (Cedar, OPA/Rego) + sandboxes | Deterministically blocks disallowed actions regardless of what the model proposed |
| Structured syntax | JSON Schema / CFG constrained decoding | Output conforms to a grammar at generation time — **not** that the values are true |
| Open-ended prose & world facts | None (no formal standard) | Only heuristic/probabilistic checks (citation/grounding checks, NLI, eval suites) and process standards (NIST AI RMF, ISO/IEC 42001) |

**The autoformalization gap.** Even the strongest non-code approach (SMT checking natural-language
answers) has two unverified translation boundaries outside the solver:
1. **Human intent → formal spec:** does the rule capture what the policy author actually meant?
2. **Model prose → formal claim:** did the translator preserve every caveat, scope limit, and exception?

Inside the formal box the solver is exact; outside it, error is bounded rather than zero. The
practical pattern is to treat the model as an untrusted proposer and push high-stakes boundaries
as far down the ladder as the domain allows.

## The zero-spend offline pattern: cite pinned IDs, render verbatim

Checking free-form model paraphrases with a second LLM ("LLM-as-a-judge") adds ongoing API cost,
quota management, latency, and correlated failure modes. A cheaper, deterministic alternative is
to **eliminate the paraphrase from the trusted output**:

1. **Maintain a hash-pinned, claim-addressed reference corpus.** Store immutable source pins
   (commit SHAs or doc fingerprints), short summaries in your own words, explicit standing labels
   (`published` requirement vs. `guidance` vs. `prior` estimate vs. `gap`), scope tags (for
   example, cloud or environment applicability with fail-closed defaults), and empirical override
   records (`agrees`, `disagrees`, `extends`) linked by public evidence.
2. **Agents emit typed IDs, not prose.** Require structured citations matching a strict regex
   grammar (plus explicit boolean polarity for structured capability flags), keeping reasoning and
   draft prose off the verification edge.
3. **Run a pure-stdlib deterministic checker offline.** Verify bundle hashes, ID syntax and
   resolution, mandatory cloud/scope-filtered `disagrees`/`extends` observation discovery and
   attachment, per-proposition standing (so an unrelated higher-standing citation cannot elevate a
   `prior` or `gap`), complete per-reference freshness/drift coverage, deterministic verdict
   precedence (`unsupported > unchecked > citation_verified / supported`), and immediate
   deterministic fallback on malformed coordinator output (zero model retries).
4. **Render canonical pinned text verbatim.** Let code — not the model — render the pinned
   summary, any linked override text, standing caveats, source URL, and pin. Anything drifted,
   unscanned, out of scope, or an unbacked negative claim terminates as `unchecked` for human
   review.

**Be honest about the guarantee.** This pattern delivers **deterministic citation integrity and
pinned-evidence rendering** at zero incremental verification-model spend (conditional on eligible
free CI infrastructure and maintained source metadata). It does **not** prove unrestricted
natural-language entailment or that a cited record answers the user's question — label verbatim
renders `citation_verified` (or `rendered_from_pin`), distinct from `supported`.

### Three kinds of math behind validation (don't mix them up)

When teams layer empirical benchmarks or probabilistic verifiers on top of a deterministic kernel,
keep the three certainty ceilings separate:

- **Deductive predicates (checker code):** Deterministic and reproducible for explicitly
  implemented rules, conditional on trusted inputs, bug-free code, and pinned contract semantics.
- **Empirical measurements (field/benchmark runs):** Tested on independent run-level samples (avoid
  pseudo-replication across repeated trials in one run) using unequal-variance comparisons
  (Welch's *t*), bootstrap confidence intervals on medians, non-parametric effect sizes (Hedges'
  *g*, Cliff's *δ*), and Popperian falsification (one evidenced `disagrees` record can block or
  demote a candidate standard).
- **Probabilistic verifier bounds (only if adding an LLM judge):** Use exact Clopper–Pearson
  binomial bounds over stratified seeded faults with family-wise α control (and a paired exact
  sign test before adding a second judge). **Separate seeded-fault recall from real-world error:**
  only a blinded natural holdout estimates operational false-pass rate, where zero observed misses
  gives the exact one-sided 95% upper bound `p_upper = 1 - 0.05^(1/n)` (`0/30` → ≤ 9.51%, `0/59` →
  ≤ 4.95%, `0/299` → ≤ 0.997%). For dual-model agreement without proven independence, use the
  general Fréchet bounds `max(0, ε1 + ε2 - 1)` to `min(ε1, ε2)` — never assume `ε1 * ε2`.

## What a solo developer on Windows could try

1. **Dafny first** (lowest cost to a real result). Install .NET 10 and the `dafny-lang.ide-vscode`
   extension in VS Code; the extension verifies as you type and the Windows build bundles Z3. Ask
   Claude for a function plus `requires`/`ensures` contracts, and let the verifier reject it until
   it passes. Write the `ensures` yourself, or at least read them.
2. **Lean 4** if the interest is maths or science, or learning how proofs work. Install VS Code
   and the official Lean 4 extension; its setup guide does the rest. The browser playground at
   live.lean-lang.org needs no install.
3. **Verus** if the code is Rust; it runs on Windows (`verus.exe`), and a browser playground
   exists. Its install steps are in the repo's `INSTALL.md` (*unverified on Windows here*).
4. **Property-based tests** for everything else, today, in the language the project already uses.
   No new toolchain, and they catch a lot of what a model gets wrong at edge cases.
5. **TLA+** when the risk is a design (rooms, sync, retries), not a function. *Not tried here.*

None of this was run in this KB's sandbox for this page; the steps come from each project's own
install docs (December 2026).

## Lean for science

- **Maths:** strong. Mathlib is the large community maths library, and most AI theorem-proving
  work targets it.
- **Physics:** growing. Physlib (leanprover-community, formed from PhysLean/HepLean and
  QuantumInfo) covers classical mechanics, electromagnetism, relativity, quantum mechanics,
  statistical mechanics, particle physics and quantum information. FormalPhysics (April 2026)
  formalized 200 university-level problems with an agent plus a human in the loop.
- **Biology:** thin. An October 2026 paper modeled the genetic code (transcription, translation,
  mutation) in Lean 4 and says formalizing biology is "still largely unexplored"; Lean caught the
  authors' own definition errors, but the model leaves out STOP handling, splicing and more.
  Biology's exceptions make full specs hard, so expect checked models of narrow mechanisms, not
  of whole systems.
- **Chemistry:** no substantial Lean library found in this pass (*unverified*; search again
  before relying on it).

The practical read: for science, Lean checks that the reasoning is internally consistent, not
that the model matches the world. Experiments still do that part.
