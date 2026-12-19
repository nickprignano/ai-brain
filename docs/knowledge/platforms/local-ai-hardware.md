---
title: "Hardware for AI research on your own PC"
summary: "What GPU, RAM and disk to buy for local LLM inference and fine-tuning on Windows, what runs on 8 GB today, and when renting beats buying (prices checked December 2026)"
topic: platforms
status: partial
last_reviewed: 2026-12-19
sources:
  - https://www.shanethegamer.com/research/gpu-price/
  - https://www.pcprice.watch/search/RTX3090
  - https://www.runpod.io/pricing
  - https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements
  - https://flaviocopes.com/llm-vram-requirements/
  - https://aliteq.com/best-local-llm-vram-tiers-what-actually-fits
  - https://www.llamabuilds.ai/compare/dgx-spark-vs-ryzen-ai-max-plus-395
  - https://tomshardware.com/pc-components/ram/ram-price-index-2026-lowest-price-on-ddr5-and-ddr4-memory-of-all-capacities
---

# Hardware for AI research on your own PC

A buying guide for one person doing AI research at home on Windows: running open models,
fine-tuning small ones, and deciding when to rent instead. Image, video and audio models are in
[Running open image, video and audio models on your own PC](README.md#running-open-image-video-and-audio-models-on-your-own-pc).
Prices are US, from December 2026 snapshots dated in each table, in the middle of a DRAM
shortage. Re-check them before buying. Price sources are aggregators and blogs, not retailers, so
treat them as a guide.

## Start with what the research needs

Much AI research needs no GPU at all. Agents, tool use, prompting, evals, retrieval, security
testing and knowledge-base work all run against hosted model APIs, and a laptop is plenty. A
local GPU earns its place only for:

- **Running open models offline or privately**, with no per-token cost.
- **Studying the models themselves**: quantization, sampling, interpretability, small fine-tunes.
- **Fine-tuning** a small open model on your own data (LoRA or QLoRA).
- **Training tiny models from scratch** (tens of millions of parameters), which one GPU handles
  and which is useful for interpretability. Pretraining anything near a useful chat model is a
  datacenter job: rent it.

## VRAM decides what fits

Video memory (VRAM) is the number that matters; speed comes second. The sizing rule:

- **Weights:** billions of parameters x bits per weight / 8, plus ~10% runtime overhead
  ([Flavio Copes](https://flaviocopes.com/llm-vram-requirements/)). `Q4_K_M`, llama.cpp's usual
  4-bit default, averages a bit under 5 bits per weight, so plan on **~0.6-0.65 GB per billion
  parameters**; 8-bit is ~1.1 GB and 16-bit ~2.2 GB.
- **Plus the KV cache**, which grows with context: about 1 GB per 8K tokens for a Llama-3-class 8B
  model and ~2.6 GB for a 70B one at a 16-bit cache (same source). Long context can cost more than
  the weights; quantizing the cache to 8-bit roughly halves it.
- **Mixture-of-experts (MoE) models bend the rule.** Only a few experts run per token, so
  llama.cpp can keep the experts in system RAM (`--n-cpu-moe`) and the rest on the GPU, at a
  modest speed cost. A dense model that spills into RAM slows far more
  ([Aliteq](https://aliteq.com/best-local-llm-vram-tiers-what-actually-fits)).

What fits each tier at 4-bit with a working context (rough, December 2026):

| VRAM | Runs well | Fine-tune with QLoRA (short sequences, batch 1-2) |
|------|-----------|----------------------|
| 8 GB | 7-9B dense; 20-30B MoE with experts in RAM | up to ~8B, barely |
| 12 GB | 12-14B dense | up to ~14B |
| 16 GB | ~20B (and small-active MoE) | up to ~14B, longer sequences |
| 24 GB | ~27-32B dense | up to ~27B, barely |
| 32 GB | ~32B at higher quality, 30B-class MoE with long context | up to ~32B |
| 48 GB+ | 70B dense at 4-bit | 70B needs ~41 GB minimum |

QLoRA minimums from [Unsloth](https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements):
8B 6 GB, 14B 8.5 GB, 27B 22 GB, 32B 26 GB, 70B 41 GB. These are floors, so a card just above one
leaves little room for sequence length. Full 16-bit LoRA needs roughly 3-4x that (8B 22 GB, 14B
33 GB). Unsloth supports native Windows with an NVIDIA GPU; use WSL2 when a training repo
assumes Linux.

## What to run on an 8 GB card today

An 8 GB laptop GPU (for example a mobile RTX 3070) is a real research machine for small models:

- **Install** [Ollama](https://ollama.com) or LM Studio for chat and a local OpenAI-style API,
  or llama.cpp directly for full control (expert offload, KV cache settings). All run on Windows.
  Check the context-length setting: runners often default to a short context, so raise it to what
  the job needs and the card holds.
- **Turn off the silent spill.** On Windows the NVIDIA driver lets CUDA overflow into shared
  system memory instead of failing, which makes a too-big model crawl with no error. In NVIDIA
  Control Panel, set *CUDA - Sysmem Fallback Policy* to *Prefer No Sysmem Fallback* so you see
  the out-of-memory error instead.
- **Models:** an 8-9B instruct model at `Q4_K_M` with 8-16K context (or ~32K with an 8-bit KV
  cache) fits in about 7 GB, the sweet spot
  ([Aliteq](https://aliteq.com/best-local-llm-vram-tiers-what-actually-fits)). A 20-30B MoE model
  runs with its experts in system RAM if the PC has 32 GB of it; there the CPU and RAM speed set
  the pace.
- **Fine-tune** a 3-8B model with QLoRA in Unsloth on a small dataset: enough to learn the whole
  loop (data prep, training, eval, export to GGUF). 3-4B models leave comfortable room; 8B is at
  the floor.
- **Laptop limits:** mobile GPUs run at lower power than desktop cards of the same name, and long
  jobs throttle on heat. Plug in, raise the fan profile, keep runs short.
- **Can't upgrade it:** a laptop's GPU is soldered. More VRAM means a desktop, or an external GPU
  enclosure if the laptop has Thunderbolt or USB4. The link's lower bandwidth mostly slows model
  loading, not inference once the model is on the card (unverified for training), and an
  enclosure avoids buying a whole PC and shortage-priced RAM.

## What to buy, by budget

Street prices on 2026-12-03 ran 1.5-3.3x MSRP
([Shane the Gamer](https://www.shanethegamer.com/research/gpu-price/), from Tom's Hardware's
index); used 3090 sales are the 90 days to mid-December. Desktop NVIDIA cards first: CUDA is what
every Windows tool supports first.

| Card | VRAM | Street price | $/GB VRAM | Notes |
|------|------|--------------|-----------|-------|
| RTX 5060 Ti 16GB | 16 GB | ~$799 (MSRP $429) | ~$50 | Best $/GB; slower memory, but fits a lot |
| RTX 5070 Ti | 16 GB | ~$1,479 | ~$92 | Faster, same VRAM: worse value for AI |
| RTX 5080 | 16 GB | ~$2,149 | ~$134 | Same 16 GB again; pays for speed, not capacity |
| Used RTX 3090 | 24 GB | ~$1,600 median eBay sale ([pcprice.watch](https://www.pcprice.watch/search/RTX3090)) | ~$67 | Cheapest 24 GB on one card; ~350 W; no warranty, check fans and thermal pads |
| RTX 5090 | 32 GB | ~$6,499 (MSRP $1,999) | ~$203 | Fastest consumer card; at this price, rent instead |

A used RTX 4090 (24 GB) is faster than a 3090 for the same capacity; price it against the 3090 on
the day.

Rules that hold at any price:

- **Buy VRAM, not speed.** A 16 GB card that runs a model beats a faster 12 GB card that can't.
- **Start with one card.** Two cards (for example two used 3090s for 48 GB) are the usual home
  route to 70B models; llama.cpp splits a model across them, but it doubles power and heat, needs
  a big case, board and power supply, and many training tools want one card. For 48 GB+, rent
  until you know you need it daily.
- **AMD and Intel cards work for inference** (llama.cpp Vulkan, ROCm), but most tutorials,
  fine-tuning tools and research code assume CUDA. Pick them only to save real money and accept
  the friction.
- **128 GB unified-memory boxes** load 70-120B models a single GPU can't
  ([llamabuilds](https://www.llamabuilds.ai/compare/dgx-spark-vs-ryzen-ai-max-plus-395), October
  2026 reference prices: AMD Ryzen AI Max+ 395 mini PCs ~$3,300+, NVIDIA DGX Spark ~$6,950).
  Their memory is slow next to a GPU's, so big dense models crawl (a 70B estimated at ~2.6
  tokens/s at 8-bit, roughly double that at 4-bit; bandwidth estimates, not benchmarks) while big
  MoE models run well. The DGX Spark runs Linux, not Windows, and has CUDA, so it can fine-tune,
  slowly; the AMD boxes run Windows with weaker tool support. Apple Silicon Macs are the same
  idea, if you use macOS.

## The rest of the PC

- **System RAM:** 32 GB is enough beside a 24 GB card. Go to 64 GB only if you offload MoE experts
  or run big models from RAM, and price it first: on 2026-12-14 64 GB of DDR5 was ~$1,079 and
  32 GB ~$369-459
  ([Tom's Hardware](https://tomshardware.com/pc-components/ram/ram-price-index-2026-lowest-price-on-ddr5-and-ddr4-memory-of-all-capacities)),
  so RAM can cost as much as the GPU right now.
- **Disk:** a 2 TB NVMe SSD. Models are 5-40 GB each and you'll keep several versions.
- **Power supply:** a good 850 W unit for one 3090 or 5080-class card, 1000 W+ for a 5090. Transient
  spikes trip undersized units. RTX 50 cards use the 12V-2x6 connector: an ATX 3.1 unit with a
  native cable is the clean fit.
- **Case:** measure card length and slot width; 3090s and 5090s are three slots or more.
- **CPU:** barely matters for inference that fits on the GPU; it sets the speed once experts or
  layers run from RAM.
- **Windows:** current NVIDIA driver; WSL2 when a research repo is Linux-only.

## Rent or buy

Cloud GPUs by the hour on 2026-12-19 ([Runpod](https://www.runpod.io/pricing), secure cloud;
marketplaces like Vast.ai often run cheaper):

| GPU | VRAM | Per hour |
|-----|------|----------|
| RTX 3090 | 24 GB | $0.50 |
| RTX 4090 | 24 GB | $0.89 |
| RTX 5090 | 32 GB | $1.39 |
| A100 | 80 GB | $2.09-2.19 |
| H100 | 80 GB | $2.89-4.39 |

Free first: Google Colab and Kaggle notebooks offer free GPU time (often a 16 GB T4) with session
and weekly limits, already more VRAM than an 8 GB laptop.

Break-even against renting the same card, from the tables above:

| Buy | Rent at | Break-even | At 2 h/day | At 8 h/day |
|-----|---------|-----------|------------|------------|
| Used 3090, card only (~$1,600) | $0.50/h | ~3,200 h | ~4.4 years | ~1.1 years |
| 5090, card only (~$6,499) | $1.39/h | ~4,700 h | ~6.4 years | ~1.6 years |

- **A laptop owner buys a whole desktop, not just a card.** A 3090 desktop with 32 GB of RAM, a
  2 TB SSD, an 850 W supply, board, CPU and case is likely $2,800-3,200 at these prices (an
  estimate, not a quote), which pushes the 3090 break-even to roughly 6,000 hours.
- **Power** adds ~$0.06/h for a 3090 (~350 W at ~$0.17/kWh), pushing it out further.
- **Resale cuts both ways.** A card bought at 2-3x MSRP during the shortage will likely sell for
  less once prices fall, so count that loss, not a gain.
- **70B fine-tunes** need 41 GB+: rent an A100 or H100 by the hour. A short QLoRA run costs tens of
  dollars; bigger datasets and retries cost more. No single consumer card fits it.

Rent when the work is bursty (a weekend fine-tune, a big eval sweep) or bigger than 24-32 GB.
Buy when you use a GPU most days, need data to stay on the machine, or want a model always on.
Storage on a rented pod bills while it is idle, so delete volumes you aren't using.

## A sensible path

1. **Use the 8 GB machine** for small models, quantization experiments and QLoRA on 3-8B models.
2. **Use free notebook GPUs, then rent by the hour** for anything that doesn't fit, and log what
   you rented and why.
3. **Buy only after hitting the same wall repeatedly** (the same model or job that needs more
   VRAM, most weeks). Then a used 24 GB RTX 3090 is the pick for capacity, a 16 GB RTX 5060 Ti for
   value, and an external enclosure is worth pricing against a whole desktop. At late-2026
   shortage prices, waiting for street prices to fall back toward MSRP is a reasonable choice too.
