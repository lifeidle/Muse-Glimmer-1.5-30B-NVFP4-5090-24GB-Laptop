"""Matched 1..8 slot comparison of STQ 3.50 vs NVFP4 on the user's exact flags.

Flags: --spec 16 --kv nvfp4 --max-context 1048576 --vision dynamic --vram-reserve-mib 256
Normal short chat prompt, 512 max output tokens, recommended sampling.
"""
import json
import re
import statistics
import subprocess
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ENGINE = r"C:\Users\chenhua\Desktop\muse-glimmer-1.5-5090\basalt-v0.11.0-windows-x64\bin\basalt.exe"
LOGDIR = Path(r"D:\models\muse-glimmer-1.5\logs")
OUT = Path(r"D:\models\muse-glimmer-1.5\bench_compare_results.json")
URL = "http://127.0.0.1:8080/v1/chat/completions"
PROMPT = "Explain how a B-tree differs from an LSM tree, with a worked example of each. Write a detailed answer of about 600 words."
MODELS = {
    "stq350": r"D:\models\muse-glimmer-1.5\Muse-Glimmer-1.5-30B-STQ-3.50bpw-Attn4.00.basalt",
    "nvfp4": r"D:\models\muse-glimmer-1.5\Muse-Glimmer-1.5-30B-NVFP4.basalt",
}


def wait_ready(timeout=180):
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        try:
            with urllib.request.urlopen("http://127.0.0.1:8080/v1/models", timeout=3) as r:
                d = json.load(r)
                if d["data"][0].get("status", {}).get("value") == "loaded":
                    return True
        except Exception:
            pass
        time.sleep(1)
    return False


def post(payload):
    body = json.dumps(payload).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            res = json.load(r)
        return {"ok": True, "wall": time.monotonic() - t0, "usage": res.get("usage", {})}
    except Exception as e:
        return {"ok": False, "wall": time.monotonic() - t0, "error": str(e)}


def parse_log(log: Path):
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    done, totals, kv = [], [], []
    for line in lines:
        m = re.search(r"\[server\] s(\d+) done\s+pp=(\d+)/\d+c\s+[\d.]+s\s+([\d.]+)t/s\s+tg=(\d+)\s+([\d.]+)t/s\s+acc=(\d+)%\s+dl=([\d.]+)\s+ttft=([\d.]+)s\s+end=(\w+)", line)
        if m:
            done.append({"slot": int(m.group(1)), "prompt_tokens": int(m.group(2)),
                         "prefill_tps": float(m.group(3)), "completion_tokens": int(m.group(4)),
                         "decode_tps": float(m.group(5)), "acc": int(m.group(6)),
                         "dl": float(m.group(7)), "ttft_s": float(m.group(8)), "end": m.group(9)})
        mt = re.search(r"live \|.*?\| total ([\d.]+)t/s", line)
        if mt:
            totals.append(float(mt.group(1)))
        if "KV pool:" in line or "did not load" in line or "slots " in line or "loaded " in line:
            kv.append(line.strip())
    return done, totals, kv[:5]


def run(tag: str, model: str, n: int):
    log = LOGDIR / f"cmp_{tag}_{n}.log"
    cmd = [ENGINE, "serve", model, "--gpu", "0", "--kv", "nvfp4",
           "--max-context", "1048576", "--spec", "16", "--vision", "dynamic",
           "--vram-reserve-mib", "256", "--max-running", str(n), "--port", "8080"]
    with open(log, "w", encoding="utf-8", errors="replace") as lf:
        p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT)
        try:
            if not wait_ready():
                return {"model": tag, "slots": n, "error": "server not ready", "log": str(log)}
            payload = {"model": Path(model).name,
                       "messages": [{"role": "user", "content": PROMPT}],
                       "max_tokens": 512, "temperature": 1.0, "top_p": 0.95, "top_k": 64}
            t0 = time.monotonic()
            with ThreadPoolExecutor(max_workers=n) as ex:
                resps = list(ex.map(post, [payload] * n))
            wall = time.monotonic() - t0
        finally:
            p.terminate()
            try:
                p.wait(timeout=30)
            except Exception:
                p.kill()
    done, totals, kv = parse_log(log)
    total_toks = sum(d["completion_tokens"] for d in done)
    return {
        "model": tag, "slots": n, "wall_s": round(wall, 2),
        "total_tokens": total_toks,
        "aggregate_tok_s": round(total_toks / wall, 1) if wall else None,
        "live_total_median_tok_s": round(statistics.median(totals), 1) if totals else None,
        "live_total_max_tok_s": max(totals) if totals else None,
        "slot_decode_tps": [d["decode_tps"] for d in sorted(done, key=lambda x: x["slot"])],
        "slot_acc": [d["acc"] for d in sorted(done, key=lambda x: x["slot"])],
        "slot_completion_tokens": [d["completion_tokens"] for d in sorted(done, key=lambda x: x["slot"])],
        "ttft_s": [d["ttft_s"] for d in sorted(done, key=lambda x: x["slot"])],
        "responses_ok": sum(1 for r in resps if r["ok"]),
        "kv": kv,
    }


def main():
    results = []
    for tag, model in MODELS.items():
        for n in range(1, 9):
            print(f"=== {tag} {n} slot(s) ===", flush=True)
            r = run(tag, model, n)
            results.append(r)
            print(json.dumps({k: v for k, v in r.items() if k != "kv"}, ensure_ascii=False), flush=True)
            OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2))
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
