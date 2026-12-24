"""32K-context concurrency benchmark for Basalt's serve protocol.

For each slot count N in 1..6, starts a fresh engine with --max-running N,
--kv-pool full, --max-context 69632, --kv nvfp4, --spec 16, --vision dynamic,
then sends N concurrent 32,768-token prompts and records token timestamps.
Reports per-slot decode tok/s and steady-state aggregate decode tok/s.
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ENGINE = r"C:\Users\chenhua\Desktop\muse-glimmer-1.5-5090\basalt-v0.11.0-windows-x64\bin\basalt.exe"
MODEL = r"D:\models\muse-glimmer-1.5\Muse-Glimmer-1.5-30B-STQ-3.50bpw-Attn4.00.basalt"
FIXTURE = r"C:\Users\chenhua\Desktop\muse-glimmer-1.5-5090\basalt-v0.11.0-windows-x64\data\bench\museglimmer\prefill.ids"
OUT = Path(r"D:\models\muse-glimmer-1.5\bench_32k_results.json")
LOGDIR = Path(r"D:\models\muse-glimmer-1.5\logs")
LOGDIR.mkdir(exist_ok=True)

PROMPT_LEN = 32768
MAX_NEW = 256
MAX_CONTEXT = 69632  # 68K


def build_prompts(n: int) -> list[str]:
    lines = Path(FIXTURE).read_text().splitlines()
    head = [int(x) for x in lines[0].split(",") if x.strip()]
    body = [int(x) for x in lines[1].split(",") if x.strip()]
    tail = [int(x) for x in lines[2].split(",") if x.strip()]
    inner = PROMPT_LEN - len(head) - len(tail)
    prompts = []
    for b in range(n):
        rot = (b * 137) % len(body)
        rotated = body[rot:] + body[:rot]
        seq = head + (rotated * (inner // len(body) + 1))[:inner] + tail
        assert len(seq) == PROMPT_LEN
        prompts.append(",".join(map(str, seq)))
    return prompts


def start_engine(n: int, log: Path):
    cmd = [
        ENGINE, "--model", MODEL, "--serve",
        "--max-running", str(n), "--prompt-cache", "0",
        "--kv", "nvfp4", "--max-context", str(MAX_CONTEXT),
        "--kv-pool", "full", "--spec", "16",
        "--vram-reserve-mib", "256",
    ]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=open(log, "w", encoding="utf-8", errors="replace"),
                         text=True, bufsize=1)
    while True:
        line = p.stdout.readline()
        if not line:
            raise RuntimeError("engine exited before READY, see " + str(log))
        if line.startswith("READY"):
            return p, cmd


def run(n: int):
    log = LOGDIR / f"bench_{n}.log"
    prompts = build_prompts(n)
    p, cmd = start_engine(n, log)
    toks = {b: [] for b in range(n)}
    first_t = {}
    last_t = {}
    first_bgen = None
    last_done = None
    live = set()
    waiting = []
    events = []

    def handle(line: str, admitting: int):
        nonlocal last_done
        f = line.split()
        if not f:
            return None
        now = time.monotonic()
        if f[0] == "T":
            if admitting >= 0 and admitting < n:
                toks[admitting].append(int(f[1]))
                first_t.setdefault(admitting, now)
                last_t[admitting] = now
        elif f[0] == "BT":
            b = int(f[1])
            if b in toks:
                new = [int(x) for x in f[2:]]
                toks[b].extend(new)
                if new:
                    first_t.setdefault(b, now)
                    last_t[b] = now
                    events.append((now, b, len(new)))
        elif f[0] == "BADM":
            b = int(f[1])
            if f[2] != "0":
                live.add(b)
            return "admitted"
        elif f[0] == "BWAIT":
            waiting.append(admitting)
            return "wait"
        elif f[0] == "BDONE":
            b = int(f[1])
            live.discard(b)
            last_done = now
            return "done"
        elif f[0] == "ERR":
            raise RuntimeError(line)
        return None

    def admit(b: int, ids: str):
        p.stdin.write(f"BGEN {b} {MAX_NEW} {ids}\n")
        p.stdin.flush()
        while True:
            r = handle(p.stdout.readline(), b)
            if r in ("admitted", "wait"):
                return r

    try:
        first_bgen = time.monotonic()
        for b, ids in enumerate(prompts):
            admit(b, ids)
        while live or waiting:
            if not live:
                raise RuntimeError("all slots waiting with nothing running")
            if handle(p.stdout.readline(), -1) == "done" and waiting:
                admit(*waiting.pop(0))
    finally:
        try:
            p.stdin.write("QUIT\n")
            p.stdin.flush()
            p.wait(timeout=60)
        except Exception:
            p.kill()

    # per-slot rates (mean since each slot's first token)
    slot_rates = {}
    for b in range(n):
        if len(toks[b]) > 1 and b in first_t and b in last_t:
            slot_rates[b] = round(len(toks[b]) / (last_t[b] - first_t[b]), 1)
    # steady-state aggregate: interval where all N slots are generating
    t_start = max(first_t.values()) if len(first_t) == n else None
    t_end = min(last_t.values()) if len(last_t) == n else None
    steady = None
    if t_start is not None and t_end is not None and t_end > t_start:
        steady_toks = sum(k for t, b, k in events if t_start <= t <= t_end)
        steady = round(steady_toks / (t_end - t_start), 1)
    whole = round(sum(len(v) for v in toks.values()) / (last_done - first_bgen), 1)
    ttft = [round(first_t[b] - first_bgen, 2) for b in range(n)] if len(first_t) == n else []
    text = log.read_text(errors="replace")
    kv_pool = [l.strip() for l in text.splitlines() if "KV pool" in l or "loaded " in l][:3]
    return {
        "slots": n, "tokens_per_slot": {str(b): len(toks[b]) for b in range(n)},
        "slot_tok_s": slot_rates, "steady_aggregate_tok_s": steady,
        "whole_run_tok_s": whole, "ttft_s": ttft,
        "steady_window_s": round(t_end - t_start, 2) if t_start and t_end else None,
        "kv_pool_lines": kv_pool,
    }


def main():
    results = []
    for n in (1, 2, 3, 4, 5, 6):
        print(f"=== starting {n} slot(s) ===", flush=True)
        r = run(n)
        results.append(r)
        print(json.dumps(r, ensure_ascii=False), flush=True)
        OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2))
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
