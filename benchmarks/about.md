# About & SEO — GitHub Discoverability

This file documents the search optimization applied to this repository so that people researching **Muse Glimmer 1.5 30B on RTX 5090 Laptop 24 GB** can find these real measurements on GitHub.

## Repository About (GitHub right-hand sidebar)

**Description (English, recommended):**
```
Real-world benchmarks of Muse Glimmer 1.5 30B on RTX 5090 Laptop 24GB: NVFP4 vs STQ 3.50bpw vs GGUF IQ3_XXS quality (BF16 KLD), 1-8 slot concurrency, 200K context, DFlash 2, Basalt 0.11.0.
```

**Description (Chinese alternative, for the repo homepage / README subtitle):**
```
Muse Glimmer 1.5 30B 在 RTX 5090 Laptop 24GB 上的实测：NVFP4 vs STQ 3.50bpw vs IQ3_XXS 质量对比、1–8 并发、200K 长上下文、DFlash 2、Basalt 0.11.0。
```

**Website:** `https://github.com/lifeidle/Muse-Glimmer-1.5-30B-NVFP4-5090-24GB-Laptop`

## GitHub Topics (applied to the repository)

| # | Topic | Why it is searched |
| ---: | --- | --- |
| 1 | `muse-glimmer` | Model family |
| 2 | `muse-glimmer-1-5` | Exact version |
| 3 | `rtx-5090` | GPU |
| 4 | `rtx-5090-laptop` | Exact form factor (24 GB / 175 W) |
| 5 | `24gb-vram` | VRAM constraint |
| 6 | `nvfp4` | Quantization format |
| 7 | `stq` | Trellis quantization format |
| 8 | `pair1` | STQ codebook |
| 9 | `gguf` | GGUF format |
| 10 | `iq3-xxs` | Magnitude 3-bit quant |
| 11 | `basalt` | Inference engine |
| 12 | `magnitude` | Inference engine / quantizer |
| 13 | `local-llm` | Broad category |
| 14 | `llm-benchmark` | Benchmark intent |
| 15 | `benchmarks` | GitHub topic |
| 16 | `quantization` | Quantization intent |
| 17 | `kv-cache` | KV cache sizing |
| 18 | `speculative-decoding` | DFlash 2 |
| 19 | `dflash-2` | Drafter name |
| 20 | `long-context` | 200K / 700K / 1M context |
| 21 | `concurrency` | Multi-slot serving |
| 22 | `windows` | OS |
| 23 | `blackwell` | GPU architecture (sm_120) |
| 24 | `bf16-kld` | Quality metric |
| 25 | `open-weights` | Model license category |

## Keyword coverage

### Primary exact-match phrases
- `Muse Glimmer 1.5 30B RTX 5090`
- `Muse Glimmer 1.5 30B RTX 5090 Laptop 24GB`
- `Muse Glimmer 1.5 NVFP4 benchmark`
- `Muse Glimmer 1.5 STQ 3.50bpw`
- `Muse-Glimmer-1.5-30B-STQ-3.50bpw-Attn4.00`
- `Muse-Glimmer-1.5-30B-NVFP4.basalt`
- `Muse-Glimmer-1.5-30B-IQ3_XXS`
- `Basalt 0.11.0 Muse Glimmer benchmark`
- `Magnitude Muse Glimmer 1.5 IQ3_XXS`

### Long-tail questions this repository answers
- "Does Muse Glimmer 1.5 30B fit in 24 GB VRAM with 1M context?" → no for 4 slots with NVFP4; yes for 1 slot with STQ.
- "Is STQ 3.50bpw better than NVFP4?" → better BF16 fidelity, larger KV pool, slower prefill.
- "NVFP4 vs STQ on RTX 5090 Laptop 175W 4 concurrent slots" → 343 s vs 566 s at 4 × 200K.
- "How much KV cache does Muse Glimmer 1.5 need for 200K context?" → 3.7 KiB/position on 13 global layers with `--kv nvfp4`.
- "What context length should I set for 4 concurrent clients?" → 256K–384K with NVFP4 on 24 GB.
- "Does `--kv nvfp4` hurt STQ quality?" → KLD +0.0080 (5.7 sigma) vs `--kv int8`.
- "How fast is Basalt DFlash 2 on Muse Glimmer 1.5 with 8 slots?" → up to 386 tok/s aggregate at 256K context.

### Chinese search phrases
- `Muse Glimmer 1.5 5090 24G 实测`
- `Muse Glimmer 1.5 NVFP4 STQ 对比`
- `Muse Glimmer 1.5 并发 上下文 显存`
- `Basalt 0.11.0 STQ 3.50bpw 测试`
- `5090 Laptop 24GB 跑 30B 模型 200K 上下文`

## Optimization notes

1. **Repo name** carries the exact model name, GPU, VRAM and form factor: `Muse-Glimmer-1.5-30B-NVFP4-5090-24GB-Laptop`. GitHub repository names are strongly weighted in GitHub code/repo search.
2. **Bilingual READMEs**: `README.md` (English default) and `README.zh-CN.md` (Chinese), linked at the top of each other so both language queries land on readable content.
3. **Charts at the top**: every README starts with 4 PNG charts; images increase dwell time and make the result immediately scannable without running anything.
4. **Exact artifact names in body text**: `.basalt` pack filenames, `ref_glimmer15_bf16_assistant.safetensors`, CLI flags (`--spec 16`, `--kv nvfp4`, `--max-context`), and error strings are quoted verbatim so GitHub code search indexes them.
5. **Raw JSON + logs + scripts included**: 9 result JSONs, 62 server logs and 8 scripts under `benchmarks/` provide reproducible evidence and expand the indexed text surface.
6. **Only one root directory**: `benchmarks/` holds all detailed material; root stays clean with the two READMEs plus that directory.
7. **About description + 25 topics** mirror the keyword clusters above (topics are one of the strongest GitHub discovery signals).

## Data provenance

All numbers in this repository were measured on 2026-12-24 on the author's own RTX 5090 Laptop 24 GB with Basalt 0.11.0. No numbers were copied from vendor charts except where explicitly labelled "published" (Magnitude model card, Meta release, Basalt documentation).
