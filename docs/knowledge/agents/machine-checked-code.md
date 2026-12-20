---
title: "Machine-checked code: Lean's equivalents for software, and why they matter for AI-written code"
summary: "Proof assistants and verification-aware languages (Lean, Rocq, Dafny, Verus, F*), lighter checkers, how a checker makes AI output trustworthy, and Lean for science"
topic: agents
status: partial
last_reviewed: 2026-12-19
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
