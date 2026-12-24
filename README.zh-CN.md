# Muse Glimmer 1.5 30B 在 RTX 5090 Laptop 24 GB 上的实测：质量、并发与长上下文

[English](README.md) · [测试方法](benchmarks/methodology.md) · [完整成绩表](benchmarks/results.md) · [About 与 SEO](benchmarks/about.md)

![BF16 保真度对比](benchmarks/charts/01-quality.png)

![1–8 槽聚合解码速度](benchmarks/charts/02-concurrency.png)

![4 槽 × 200K 真实长上下文负载](benchmarks/charts/03-4x200k.png)

![4 槽 KV 池与启动上限](benchmarks/charts/04-kv-pool.png)

---

## 最终结论

**我们最终选择 `jesdga/Muse-Glimmer-1.5-Basalt`（Meta 官方 NVFP4 QAD 权重）+ `--kv nvfp4` + `--spec 16`，运行在 Basalt 0.11.0 上。**

决定性的依据是这台 **RTX 5090 Laptop（24 GB / 175 W）** 上的核心负载：**4 个客户端并发，每个约 200K 上下文**。在这个真实压力下，NVFP4 的预填充快 **65%**（2,320 vs 1,406 tok/s），第 4 个客户端的首字延迟少 **40%**（331 s vs 554 s），完成 796K 提示 token 的总耗时为 **343 s，而 STQ 需要 566 s**；同时它 1.13M positions 的 KV 池仍能装下 4 × 200K = 796K positions 并留有余量。

社区 `STQ-3.50bpw-Attn4.00` 包**仅在**以下情况更值得选：需要更大的 KV 池（7.03 GiB / 1.90M positions vs 3.95 GiB / 1.13M）、需要 4 槽跑满 1M 上下文，或更看重与 BF16 的分布接近程度（KLD 0.0439 vs 0.0537，均配 `--kv nvfp4`）。代价是长上下文的 prompt 路径明显更慢（走 MXFP8 trellis 解码，而非原生 FP4 张量核）。

Magnitude 的 `IQ3_XXS` GGUF（11.29 GB）也做了评估：加上 DFlash-2 草稿（1.88 GB）和视觉投影（1.66 GB）后，显存约 13.81 GiB，相比 Basalt NVFP4 的 16.34 GiB 只省约 2.5 GiB，没有公开的 5090 吞吐数据，且量化误差更大（其自有评测集 KLD 0.0647 / Top-1 92.48%）。

---

## 测试平台

| 项目 | 数值 |
| --- | --- |
| GPU | NVIDIA GeForce RTX 5090 Laptop，**24,463 MiB**，功耗上限 **175 W** |
| 驱动 / CUDA | 621.47 / 13.5（Basalt 使用 CUDA 13.0.88 构建） |
| 引擎 | Basalt 0.11.0（`14a54d7236`），Windows x64 |
| 所有测试共享参数 | `--spec 16`（DFlash 2）、`--kv nvfp4`、`--vision dynamic`、`--vram-reserve-mib 256`、`--gpu 0` |
| 采样 | `temperature=1.0`、`top_p=0.95`、`top_k=64` |
| 质量参考 | `jesdga/basalt-quality-v2` 精简 BF16 assistant 参考文件 |

---

## 1. 质量：与 BF16 的分布距离（同机同协议）

Basalt quality suite v2：417 段对话、322,164 个 assistant token，teacher-forced 对比 BF16 参考，`--spec 0 --quality-max-context 36864 --quality-boot 2000`，2000 次对话级配对 bootstrap。

| 配置 | 平均 KLD ↓ | Top-1 ↑ | PPL 比 ↓ | KLD 中位数 | KLD p99 |
| --- | ---: | ---: | ---: | ---: | ---: |
| STQ 3.50 + `int8` KV | **0.0359 ± 0.0010** | **94.23% ± 0.14%** | **1.0396** | 0.00120 | 0.438 |
| STQ 3.50 + `nvfp4` KV | 0.0439 ± 0.0010 | 93.57% ± 0.15% | 1.0471 | 0.00155 | 0.527 |
| **NVFP4 + `nvfp4` KV（最终选择）** | 0.0537 ± 0.0013 | 92.75% ± 0.16% | 1.0765 | 0.00298 | 0.605 |

我们的 NVFP4 + nvfp4 KV 实测与 Basalt 官方文档（0.0538 / 92.74% / 1.077）几乎逐位吻合，说明协议复现无误。STQ 的 KV 从 int8 换成 nvfp4 后 KLD 上升 +0.0080（约 5.7σ），相当于让出了约一半相对 NVFP4 的优势；但 STQ + nvfp4 KV 仍比 NVFP4 + nvfp4 KV 好约 6σ。

Magnitude `IQ3_XXS` 的公开保真度（不同评测集，不可直接相减）：KLD 0.06468 / Top-1 92.48% / EAR 92.71%；Meta 官方 QAT `Q4_K` 为 0.09468 / 90.26%。Meta 官方 16 项基准平均掉点：NVFP4 1.3%，INT4 2.0%。

---

## 2. 速度：1–8 槽配对实测（256K 上下文）

两款模型均能在 `--max-context 262144` 下开满 8 槽。聚合 = Basalt 日志 `live | ... | total` 的 2 秒实时解码速率中位数（tok/s）。

| 槽数 | NVFP4 聚合 | STQ 3.50 聚合 | NVFP4 单槽均速 | STQ 单槽均速 |
| ---: | ---: | ---: | ---: | ---: |
| 1 | **169** | 134 | **148.8** | 131.1 |
| 2 | **195** | 169.5 | **94.5** | 85.5 |
| 3 | **222** | 204 | **75.6** | 66.6 |
| 4 | **288** | 283 | **74.4** | 65.6 |
| 5 | **316** | 289 | **62.4** | 52.7 |
| 6 | **337** | 307 | **56.2** | 47.4 |
| 7 | **366** | 345 | **51.1** | 43.2 |
| 8 | 386 | 386 | **48.7** | 41.9 |

在 `--max-context 1048576`（1M）下，STQ 可启动 1–8 槽；NVFP4 仅 1 槽可启动，第 2 槽报 `--max-context 1048576 needs 6085 MiB, 5639 MiB available`。

---

## 3. 决定性测试：4 槽 × 200K 真实上下文（700K 上限）

`--max-context 716800`、`--max-running 4`、`--kv-pool on`，每槽实际灌入 **199,004 token** 提示 + 512 token 输出。

| 指标 | NVFP4（最终选择） | STQ 3.50 |
| --- | ---: | ---: |
| KV 池（实测） | 3.95 GiB / 1,131,756 positions | **6.64 GiB / 1,904,184 positions** |
| 加载后剩余显存 | 4,091 MiB | **6,849 MiB** |
| 单槽预填充速度 | **2,377–2,472 tok/s** | 1,425–1,462 tok/s |
| 聚合预填充吞吐 | **2,319.5 tok/s（+65%）** | 1,405.6 tok/s |
| 各槽首字延迟（1→4） | **81 / 165 / 248 / 331 s** | 136 / 275 / 414 / 554 s |
| 各槽解码速度（含抢占期） | **21.2 / 23.9 / 25.0 / 42.8 tok/s** | 13.0 / 13.2 / 12.3 / 41.6 tok/s |
| 总墙钟 | **343 s** | 566 s |
| 四槽同时纯解码峰值 | 149 tok/s | 148 tok/s |

原因：NVFP4 的 prompt 路径跑在 Blackwell 原生 FP4 张量核上，STQ 的 prompt 路径则是块缩放 MXFP8 trellis 解码。一旦四槽都进入纯解码阶段，两者峰值几乎相同（148–149 tok/s）。

---

## 4. 推荐配置

```bat
basalt.exe serve "D:\models\muse-glimmer-1.5\Muse-Glimmer-1.5-30B-NVFP4.basalt" ^
  --gpu 0 --kv nvfp4 --max-context 786432 --spec 16 ^
  --vision dynamic --vram-reserve-mib 256 --max-running 4 --port 8080
```

4 并发下客户端上下文窗口建议设在 **256K–384K**，给 `xhigh` 推理输出和 KV 池留余量；单会话最长可设 768K（4 槽配置下能稳定启动的最大值）。

---

## 仓库结构

```
.
├── README.md                 # 英文（默认）
├── README.zh-CN.md           # 中文
└── benchmarks/               # 全部详细资料
    ├── about.md              # SEO 关键词、搜索主题与说明
    ├── methodology.md        # 测试命令与复现步骤
    ├── results.md            # 全部运行的完整成绩表
    ├── charts/               # 4 张 PNG 对比图
    ├── data/                 # 9 份原始结果 JSON
    ├── logs/                 # 62 份 Basalt 原始日志
    └── scripts/              # 测试与制图脚本
```

## 许可与署名

测试数据和脚本采用 MIT；模型权重仍为 Apache-2.0 并受 Meta Muse Glimmer 1.5 Usage Policy 约束。本仓为独立社区实测，与 Meta、Basalt、Magnitude、`florian862-art` 无隶属关系。

## 搜索关键词

Muse Glimmer 1.5 30B、RTX 5090 Laptop、24GB 显存、NVFP4、STQ PAIR1、Basalt 0.11.0、GGUF IQ3_XXS、Magnitude、本地大模型实测、200K 上下文、4 并发、nvfp4 KV 缓存、BF16 KLD、DFlash 2 投机解码、Windows 本地推理。
