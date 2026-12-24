# Complete Results Tables

All runs on RTX 5090 Laptop 24 GB / 175 W, Basalt 0.11.0, `--spec 16 --kv nvfp4 --vision dynamic --vram-reserve-mib 256` unless stated otherwise.

## A. Quality suite v2 (same machine, same protocol)

| Config | KLD mean ± SE | Top-1 ± SE | PPL ratio ± SE | median | p90 | p95 | p99 | p99.9 | max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| STQ 3.50 + `int8` KV | 0.035930 ± 0.000956 | 94.234% ± 0.141% | 1.03961 ± 0.00117 | 0.001203 | 0.104807 | 0.183559 | 0.437911 | 1.09081 | 6.44987 |
| STQ 3.50 + `nvfp4` KV | 0.043913 ± 0.001033 | 93.571% ± 0.147% | 1.04714 ± 0.00127 | 0.001545 | 0.128678 | 0.223782 | 0.527318 | 1.29773 | 7.24873 |
| NVFP4 + `nvfp4` KV | 0.053740 ± 0.001271 | 92.752% ± 0.164% | 1.07650 ± 0.00196 | 0.002981 | 0.159760 | 0.271656 | 0.604517 | 1.38979 | 8.04468 |

Published Basalt docs reference for NVFP4 + `nvfp4` KV: 0.0538 / 92.74% / 1.077 — reproduced here.

## B. 1–8 slots at 256K context (matched)

| Slots | NVFP4 live median | NVFP4 live max | NVFP4 end-to-end | NVFP4 per-slot tps | STQ live median | STQ live max | STQ end-to-end | STQ per-slot tps |
| ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | --- |
| 1 | 169.0 | 191 | 138.3 | [148.8] | 134.0 | 155 | 114.6 | [131.1] |
| 2 | 195.0 | 205 | 177.6 | [96.2, 92.8] | 169.5 | 177 | 148.6 | [79.3, 91.6] |
| 3 | 222.0 | 352 | 212.8 | [72.1, 76.2, 78.4] | 204.0 | 235 | 178.1 | [66.4, 64.1, 69.3] |
| 4 | 288.0 | 367 | 281.2 | [76.0, 73.2, 73.8, 74.6] | 283.0 | 299 | 221.8 | [60.3, 63.8, 67.2, 71.1] |
| 5 | 316.0 | 452 | 291.5 | [64.1, 60.1, 64.1, 62.6, 61.1] | 289.0 | 321 | 232.4 | [48.8, 52.3, 53.5, 52.7, 56.1] |
| 6 | 337.0 | 344 | 317.6 | [57.3, 54.6, 55.9, 55.3, 57.5, 56.8] | 307.0 | 355 | 247.6 | [45.6, 44.3, 44.6, 47.9, 51.2, 50.6] |
| 7 | 366.0 | 376 | 339.8 | [50.0, 50.0, 50.3, 51.2, 55.3, 49.6, 51.6] | 345.0 | 378 | 263.3 | [43.3, 40.5, 41.9, 43.6, 42.2, 44.0, 45.8] |
| 8 | 386.0 | 421 | 361.1 | [48.7, 47.6, 51.7, 45.8, 47.8, 49.4, 51.6, 48.0] | 386.0 | 404 | 285.6 | [39.0, 38.4, 38.0, 40.0, 40.0, 43.3, 44.1, 48.5] |

## C. 4 slots × 200K real context (700K cap)

| Metric | NVFP4 | STQ 3.50 |
| --- | ---: | ---: |
| Prompt tokens (sum of 4) | 796,018 | 796,018 |
| Output tokens (sum of 4) | 2,048 | 2,048 |
| Wall time (s) | 343.19 | 566.33 |
| Aggregate prefill tok/s | 2,319.5 | 1,405.6 |
| Aggregate output tok/s | 6.0 | 3.6 |
| Live total median / max | 11.0 / 149.0 | 6.0 / 148.0 |
| Per-slot prefill tok/s | 2472 / 2377 / 2388 / 2386 | 1462 / 1438 / 1428 / 1425 |
| Per-slot TTFT (s) | 80.6 / 164.6 / 248.1 / 331.2 | 136.2 / 275.4 / 414.1 / 553.9 |
| Per-slot decode tok/s | 21.2 / 23.9 / 25.0 / 42.8 | 13.0 / 13.2 / 12.3 / 41.6 |
| KV pool | 3.95 GiB / 1,131,756 pos | 6.64 GiB / 1,904,184 pos |
| Free VRAM after load | 4,091 MiB | 6,849 MiB |

## D. 1M context, 1–8 slots (startup and speed)

| Slots | STQ decode tps (per slot) | STQ aggregate live median | NVFP4 startup |
| ---: | --- | ---: | --- |
| 1 | [137.3] | 138.5 | OK, 142.3 tok/s (live median 157) |
| 2 | [78.0, 86.5] | 156.5 | FAIL: needs 6085 MiB, 5639 MiB available |
| 3 | [66.5, 70.9, 65.9] | 206.0 | FAIL |
| 4 | [59.0, 58.1, 64.9, 68.4] | 233.0 | FAIL |
| 5 | [51.4, 51.4, 51.1, 55.5, 56.8] | 295.5 | FAIL |
| 6 | [45.9, 49.4, 50.5, 49.9, 50.3, 50.1] | 335.5 | FAIL |
| 7 | [38.3, 41.1, 41.0, 42.3, 43.4, 44.4, 45.7] | 330.0 | FAIL |
| 8 | [38.0, 39.6, 38.9, 40.8, 44.4, 41.3, 41.7, 46.2] | 362.5 | FAIL |

## E. Startup context ceiling at 4 slots

| `--max-context` | STQ 3.50 | NVFP4 |
| ---: | --- | --- |
| 1,048,576 (1M) | OK | FAIL (needs 6085 MiB, 5639 MiB available) |
| 786,432 (768K) | OK | OK |
| 524,288 (512K) | OK | OK |
| 393,216 (384K) | OK | OK |
| 262,144 (256K) | OK | OK |

## F. 32K context exploration (1–6 slots, STQ only, 1024-token outputs)

| Slots | Per-slot done tps | Live aggregate median / max | TTFT (s) |
| ---: | --- | ---: | --- |
| 1 | [102.1] | 88.0 / 157 | 15.5 |
| 2 | [35.1, 86.2] | 164.0 / 210 | 15.5 / 31.6 |
| 3 | [21.4, 31.0, 69.2] | 179.0 / 265 | 15.6 / 32.3 / 47.5 |
| 4 | [15.9, 21.7, 30.8, 62.8] | 246.5 / 270 | 15.6 → 63.9 |
| 5 | [12.5, 15.5, 20.2, 30.7, 52.1] | 233.0 / 307 | 15.6 → 80.3 |
| 6 | [10.3, 12.1, 14.9, 19.4, 27.5, 48.3] | 265.5 / 315 | 15.6 → 96.7 |

Prefill rate 1,955–2,070 tok/s per request; TTFT staggers by ~16.4 s/slot due to chunked prefill interleaving. These runs explain why the final 4×200K benchmark used `--kv-pool on` and measured prefill and decode separately.

## G. VRAM decomposition (GUI vs engine)

| Component | STQ 3.50 | NVFP4 |
| --- | ---: | ---: |
| Text weights (`gpu_weight_bytes`) | 11.93 GiB | 14.59 GiB |
| DFlash 2 drafter | 1.74 GiB | 1.74 GiB |
| Vision tower (`--vision dynamic`) | 0 GiB idle VRAM | 0 GiB idle VRAM |
| KV per position (`--kv nvfp4`, 13 global layers) | 3.7 KiB | 3.7 KiB |
| KV per position (`--kv int8`) | 6.9 KiB | 6.9 KiB |
| Window rings (39 layers, 4096 pos) | 156 MiB fp16 / ~78 MiB int8 | same |
