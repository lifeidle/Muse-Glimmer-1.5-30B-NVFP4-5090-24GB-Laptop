# Methodology & Reproduction

All benchmarks were run on 2026-12-24 on a single **RTX 5090 Laptop (24,463 MiB, 175 W)** under Windows x64 with **Basalt 0.11.0** (`14a54d7236`, CUDA 13.0.88, driver 621.47 / CUDA 13.5).

## Models

| Tag | File | Quantization |
| --- | --- | --- |
| `nvfp4` | `Muse-Glimmer-1.5-30B-NVFP4.basalt` (19.3 GB / 17.98 GiB) | Meta official NVFP4 QAD bits, byte-for-byte |
| `stq350` | `Muse-Glimmer-1.5-30B-STQ-3.50bpw-Attn4.00.basalt` (16,449,457,670 bytes) | Community Dense STQ `PAIR1`, 3.59 avg bpw on 260 projections; SHA-256 `fe98f7c78d2a61eb1adf5f296472741af2b61e3b7bf3ca89992d68fcf751536a` |
| `iq3xxs` | `magnitudedev/Muse-Glimmer-1.5-30B-GGUF` | 11.29 GB `IQ3_XXS` + 1.88 GB DFlash drafter + 1.66 GB mmproj; literature comparison only |

## Common serving flags

```
--gpu 0 --kv nvfp4 --spec 16 --vision dynamic --vram-reserve-mib 256
```

Sampling for all HTTP concurrency tests: `temperature=1.0`, `top_p=0.95`, `top_k=64`.

## 1. Quality suite (Basalt quality suite v2)

Reference file downloaded from `jesdga/basalt-quality-v2`, path `muse-glimmer-1.5-30b/ref_glimmer15_bf16_assistant.safetensors` (323,089,171 bytes).

```sh
basalt-bench.exe --model PACK.basalt \
  --quality ref_glimmer15_bf16_assistant.safetensors \
  --kv nvfp4 --spec 0 --quality-max-context 36864 --quality-boot 2000 -o json
```

Identical command for `--kv int8` where noted. 417 conversations, 322,164 assistant rows, top-256 + leftover, 2000 conversation-bootstrap resamples. Raw outputs: `data/quality_*.json`.

## 2. 1–8 slot matched concurrency (256K context)

`scripts/bench_compare_256k.py` starts a fresh `basalt.exe serve` for each (model, slot count), waits for `/v1/models` status `loaded`, then submits N identical short-prompt chat requests simultaneously via `ThreadPoolExecutor` (`max_tokens=512`). Flags: `--max-context 262144 --max-running N --kv nvfp4 --spec 16 --vision dynamic --vram-reserve-mib 256`.

Aggregate = median of Basalt's `live | ... | total Xt/s` lines (2-second aggregate decode rate over all generating requests). Raw output: `data/bench_compare_256k.json`, logs `logs/cmp256_*.log`.

## 3. 4 slots × 200K real context (700K cap)

`scripts/bench_200k4.py` builds four distinct ~199,004-token prompts (rotated realistic prose + code text, calibrated against the server tokenizer), submits all four at once with `max_tokens=512`. Flags: `--max-context 716800 --max-running 4 --kv-pool on --kv nvfp4 --spec 16 --vision dynamic --vram-reserve-mib 256`.

Raw output: `data/bench_200k4_results.json`, logs `logs/b200k_*.log`.

## 4. Startup envelope at 4 slots

`scripts/probe_ctx.py` starts `basalt.exe serve --max-running 4` at `--max-context` ∈ {1,048,576; 786,432; 524,288; 393,216; 262,144} for both models and records whether the engine reaches `loaded` or prints `did not load`. Logs: `logs/probe_*.log`.

## 5. Earlier exploratory runs (also included)

- `scripts/bench_compare.py` + `data/bench_compare_results.json` + `logs/cmp_*.log`: 1M context, 1–8 slots (NVFP4 refuses 2+ slots; STQ starts all).
- `scripts/bench_http.py` + `data/bench_http_long_results.json` + `data/bench_http_results.json` + `logs/long_*.log`: 32K real context, 1–6 slots, long outputs.
- `scripts/bench_32k.py` + `data/bench_32k_results.json` + `logs/bench_*.log`: low-level `BGEN` protocol 32K prompts (shows chunked prefill serialization).
- `scripts/batch_identity.py`: upstream Basalt batch-identity tool, kept for reference.

## 6. Charts

`scripts/generate_charts.py` renders all four PNG charts in `charts/` from the measured values above using Pillow.

## Caveat on interpretation

Basalt's `--max-context` is a **per-slot cap**, not a reservation. The KV pool is shared; its real capacity is printed at startup, e.g. `KV pool: 6.64 GiB ... 1904184 positions in all (3.7 KiB each)` for STQ and `3.95 GiB ... 1131756 positions` for NVFP4 at 4 slots. Multi-slot workloads must stay under that shared ceiling.
