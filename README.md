# Muse Glimmer 1.5 30B on RTX 5090 Laptop 24 GB — Real-World Quality & Concurrency Benchmarks

[简体中文](README.zh-CN.md) · [Methodology](benchmarks/methodology.md) · [Full Results](benchmarks/results.md) · [About & SEO](benchmarks/about.md)

![BF16 Fidelity - Quality Suite v2](benchmarks/charts/01-quality.png)

![Aggregate Decode Throughput - 1 to 8 Slots](benchmarks/charts/02-concurrency.png)

![Real Long-Context Load: 4 Slots x 200K Tokens](benchmarks/charts/03-4x200k.png)

![KV Pool & Startup Envelope at 4 Slots](benchmarks/charts/04-kv-pool.png)

---

## Final verdict

**We chose `jesdga/Muse-Glimmer-1.5-Basalt` (Meta's official NVFP4 QAD bits) with `--kv nvfp4` and `--spec 16` on Basalt 0.11.0.**

Reason: on this **RTX 5090 Laptop (24 GB, 175 W)**, the decisive workload is **4 concurrent clients with ~200K-token contexts**. Under that exact load, NVFP4 is **65% faster at prefill** (2,320 vs 1,406 tok/s), reaches the 4th client's first token **40% sooner** (331 s vs 554 s), and finishes 796K prompt tokens in **343 s instead of 566 s** — while its 1.13M-position KV pool still fits 4 × 200K = 796K positions with headroom.

The community `STQ-3.50bpw-Attn4.00` pack is the stronger alternative **only** if you need a larger KV pool (7.03 GiB / 1.90M positions vs 3.95 GiB / 1.13M), 4 slots at the full 1M context, or the lower BF16 divergence (KLD 0.0439 vs 0.0537, both with `--kv nvfp4`). It pays for that with a much slower MXFP8 prompt path on long contexts.

Magnitude's `IQ3_XXS` GGUF (11.29 GB) was also evaluated: once its DFlash-2 drafter (1.88 GB) and vision projector (1.66 GB) are added, it is ~13.81 GiB in VRAM vs Basalt NVFP4's 16.34 GiB — only ~2.5 GiB saved, with no published RTX 5090 throughput and higher quantization error (KLD 0.0647 / Top-1 92.48% on Magnitude's own suite).

---

## Test platform

| Item | Value |
| --- | --- |
| GPU | NVIDIA GeForce RTX 5090 Laptop, **24,463 MiB**, **175 W** power limit |
| Driver / CUDA | 621.47 / 13.5 (Basalt built with CUDA 13.0.88) |
| Engine | Basalt 0.11.0 (`14a54d7236`), Windows x64 |
| Flags shared by all runs | `--spec 16` (DFlash 2), `--kv nvfp4`, `--vision dynamic`, `--vram-reserve-mib 256`, `--gpu 0` |
| Sampling | `temperature=1.0`, `top_p=0.95`, `top_k=64` (Muse Glimmer 1.5 recommended) |
| Reference | `jesdga/basalt-quality-v2` slim BF16 assistant reference (`ref_glimmer15_bf16_assistant.safetensors`) |

---

## 1. Quality: BF16 fidelity (same machine, same protocol)

Basalt quality suite v2: 417 conversations, 322,164 assistant tokens, teacher-forced against the BF16 reference, `--spec 0 --quality-max-context 36864 --quality-boot 2000`, top-256 + leftover bucket, 2000 conversation-bootstrap resamples.

| Config | Mean KLD ↓ | Top-1 ↑ | PPL ratio ↓ | KLD median | KLD p99 |
| --- | ---: | ---: | ---: | ---: | ---: |
| STQ 3.50 + `int8` KV | **0.0359 ± 0.0010** | **94.23% ± 0.14%** | **1.0396** | 0.00120 | 0.438 |
| STQ 3.50 + `nvfp4` KV | 0.0439 ± 0.0010 | 93.57% ± 0.15% | 1.0471 | 0.00155 | 0.527 |
| **NVFP4 + `nvfp4` KV (chosen)** | 0.0537 ± 0.0013 | 92.75% ± 0.16% | 1.0765 | 0.00298 | 0.605 |

Our NVFP4 + `nvfp4` KV result reproduces the published Basalt documentation (0.0538 / 92.74% / 1.077) almost exactly. Switching STQ's KV from `int8` to `nvfp4` raises its KLD by +0.0080 (~5.7 sigma), giving away roughly half of its advantage over NVFP4 — but STQ + `nvfp4` KV is still ~6 sigma better than NVFP4 + `nvfp4` KV.

Published Magnitude `IQ3_XXS` fidelity for comparison (different suite, not directly subtractable): KLD 0.06468, Top-1 92.48%, EAR 92.71% vs Meta's own QAT `Q4_K` at 0.09468 / 90.26%. Meta's 16-benchmark average degradation is 1.3% for NVFP4 and 2.0% for INT4.

---

## 2. Speed: 1–8 slots, matched conditions (256K context)

Both models start cleanly at 8 slots with `--max-context 262144`. Aggregate = Basalt's live 2-second total decode rate median (tok/s).

| Slots | NVFP4 aggregate | STQ 3.50 aggregate | NVFP4 per-slot mean | STQ per-slot mean |
| ---: | ---: | ---: | ---: | ---: |
| 1 | **169** | 134 | **148.8** | 131.1 |
| 2 | **195** | 169.5 | **94.5** | 85.5 |
| 3 | **222** | 204 | **75.6** | 66.6 |
| 4 | **288** | 283 | **74.4** | 65.6 |
| 5 | **316** | 289 | **62.4** | 52.7 |
| 6 | **337** | 307 | **56.2** | 47.4 |
| 7 | **366** | 345 | **51.1** | 43.2 |
| 8 | 386 | 386 | **48.7** | 41.9 |

At 1M `--max-context`, STQ starts 1–8 slots; NVFP4 starts only 1 slot and refuses 2 slots with `--max-context 1048576 needs 6085 MiB, 5639 MiB available`.

---

## 3. Decisive test: 4 slots × 200K real context (700K cap)

`--max-context 716800`, `--max-running 4`, `--kv-pool on`, each slot fed a real **199,004-token** prompt + 512 output tokens.

| Metric | NVFP4 (chosen) | STQ 3.50 |
| --- | ---: | ---: |
| KV pool (measured) | 3.95 GiB / 1,131,756 positions | **6.64 GiB / 1,904,184 positions** |
| Free VRAM after load | 4,091 MiB | **6,849 MiB** |
| Per-slot prefill speed | **2,377–2,472 tok/s** | 1,425–1,462 tok/s |
| Aggregate prefill throughput | **2,319.5 tok/s (+65%)** | 1,405.6 tok/s |
| TTFT per slot (1→4) | **81 / 165 / 248 / 331 s** | 136 / 275 / 414 / 554 s |
| Per-slot decode (incl. contention) | **21.2 / 23.9 / 25.0 / 42.8 tok/s** | 13.0 / 13.2 / 12.3 / 41.6 tok/s |
| Total wall time | **343 s** | 566 s |
| Peak aggregate decode (all 4 decoding) | 149 tok/s | 148 tok/s |

Why: NVFP4's prompt path runs on native Blackwell FP4 tensor cores, while STQ's prompt path uses block-scaled MXFP8 trellis decoding. Once all four slots are purely decoding, both peak at ~148–149 tok/s.

---

## 4. Recommended configuration

```bat
basalt.exe serve "D:\models\muse-glimmer-1.5\Muse-Glimmer-1.5-30B-NVFP4.basalt" ^
  --gpu 0 --kv nvfp4 --max-context 786432 --spec 16 ^
  --vision dynamic --vram-reserve-mib 256 --max-running 4 --port 8080
```

Suggested client context window: **256K–384K** for 4 concurrent slots (leaves room for `xhigh` reasoning output and avoids KV-pool preemption). For a single long session, `--max-context 786432` (768K) is the largest that starts reliably with 4 slots configured.

---

## Repository layout

```
.
├── README.md                 # English (default)
├── README.zh-CN.md           # Chinese
└── benchmarks/               # all detailed artifacts
    ├── about.md              # SEO keywords, search topics, discovery notes
    ├── methodology.md        # exact commands and reproduction steps
    ├── results.md            # complete tables from every run
    ├── charts/               # 4 PNG charts
    ├── data/                 # 9 raw result JSON files
    ├── logs/                 # 62 raw Basalt server logs
    └── scripts/              # benchmark and chart-generation scripts
```

## License & attribution

Benchmark data and scripts: MIT. Model weights remain Apache-2.0 subject to Meta's Muse Glimmer 1.5 Usage Policy (`meta-models/Muse-Glimmer-1.5-30B`). This is an independent community benchmark and is not affiliated with Meta, Basalt, Magnitude, or `florian862-art`.

## Search keywords

Muse Glimmer 1.5 30B, RTX 5090 Laptop, 24GB VRAM, NVFP4, STQ PAIR1, Basalt 0.11.0, GGUF IQ3_XXS, Magnitude, local LLM benchmark, 200K context, 4 concurrent slots, KV cache nvfp4, BF16 KLD, DFlash 2 speculative decoding, Windows local inference.
