"""HTTP-level concurrency benchmark: N simultaneous 32K-context chat requests,
long outputs so all N slots remain generating after all prefills finish.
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
MODEL = r"D:\models\muse-glimmer-1.5\Muse-Glimmer-1.5-30B-STQ-3.50bpw-Attn4.00.basalt"
LOGDIR = Path(r"D:\models\muse-glimmer-1.5\logs")
OUT = Path(r"D:\models\muse-glimmer-1.5\bench_http_long_results.json")
URL = "http://127.0.0.1:8080/v1/chat/completions"
MODEL_ID = "Muse-Glimmer-1.5-30B-STQ-3.50bpw-Attn4.00.basalt"

PARA = (
    "The architecture combines a 52-layer dense transformer with 39 sliding-window attention layers and 13 global layers. "
    "Each token passes a gated attention output and a SwiGLU feed-forward block. "
    "def verify(drafts, target):\n    accepted = []\n    for d in drafts:\n        if target.score(d) > threshold:\n"
    "            accepted.append(d)\n    return accepted\n\n"
)
SUFFIX = ("Write a detailed, thorough 2000-word technical essay analyzing every aspect of this document, "
          "with examples and section headings. Do not stop early.")


def prompt_for(slot: int) -> str:
    rotated = PARA[slot * 37:] + PARA[:slot * 37]
    return rotated * 430 + SUFFIX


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
        with urllib.request.urlopen(req, timeout=1800) as r:
            res = json.load(r)
        return {"ok": True, "wall": time.monotonic() - t0, "usage": res.get("usage", {})}
    except Exception as e:
        return {"ok": False, "wall": time.monotonic() - t0, "error": str(e)}


def parse_log(log: Path):
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    done = []
    last_read_idx = -1
    all_totals = []
    after_read_totals = []
    for i, line in enumerate(lines):
        if "[server]" not in line:
            continue
        m = re.search(r"\[server\] s(\d+) done\s+pp=(\d+)/\d+c\s+[\d.]+s\s+([\d.]+)t/s\s+tg=(\d+)\s+([\d.]+)t/s\s+acc=(\d+)%\s+dl=([\d.]+)\s+ttft=([\d.]+)s\s+end=(\w+)", line)
        if m:
            done.append({
                "slot": int(m.group(1)), "prompt_tokens": int(m.group(2)),
                "prefill_tps": float(m.group(3)), "completion_tokens": int(m.group(4)),
                "decode_tps": float(m.group(5)), "acc": int(m.group(6)),
                "dl": float(m.group(7)), "ttft_s": float(m.group(8)), "end": m.group(9),
            })
        if re.search(r"\[server\] s\d+ read\b", line):
            last_read_idx = i
        mt = re.search(r"live \|.*?\| total ([\d.]+)t/s", line)
        if mt:
            v = float(mt.group(1))
            all_totals.append(v)
            if i > last_read_idx:
                after_read_totals.append(v)
    kv = [l.strip() for l in lines if "KV pool:" in l or "kv-pool full" in l]
    return done, all_totals, after_read_totals, kv


def run(n: int):
    log = LOGDIR / f"long_{n}.log"
    cmd = [
        ENGINE, "serve", MODEL, "--gpu", "0",
        "--kv", "nvfp4", "--max-context", "69632", "--kv-pool", "full",
        "--max-running", str(n), "--spec", "16", "--vision", "dynamic",
        "--vram-reserve-mib", "256", "--port", "8080",
    ]
    with open(log, "w", encoding="utf-8", errors="replace") as lf:
        p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT)
        try:
            if not wait_ready():
                raise RuntimeError("server did not become ready")
            payloads = [{
                "model": MODEL_ID,
                "messages": [{"role": "user", "content": prompt_for(b)}],
                "max_tokens": 1024, "temperature": 1.0, "top_p": 0.95, "top_k": 64,
            } for b in range(n)]
            t0 = time.monotonic()
            with ThreadPoolExecutor(max_workers=n) as ex:
                responses = list(ex.map(post, payloads))
            wall = time.monotonic() - t0
        finally:
            p.terminate()
            try:
                p.wait(timeout=30)
            except Exception:
                p.kill()
    done, all_totals, after_read_totals, kv = parse_log(log)
    total_toks = sum(d["completion_tokens"] for d in done)
    return {
        "slots": n, "wall_all_s": round(wall, 2),
        "total_completion_tokens": total_toks,
        "end_to_end_tok_s": round(total_toks / wall, 1) if wall else None,
        "steady_agg_median_tok_s": round(statistics.median(after_read_totals), 1) if after_read_totals else None,
        "steady_agg_max_tok_s": max(after_read_totals) if after_read_totals else None,
        "steady_samples": len(after_read_totals),
        "all_live_max_tok_s": max(all_totals) if all_totals else None,
        "per_slot": sorted(done, key=lambda x: x["slot"]),
        "kv_pool": kv,
        "responses_ok": sum(1 for r in responses if r["ok"]),
    }


def main():
    results = []
    for n in (1, 2, 3, 4, 5, 6):
        print(f"=== LONG {n} slot(s) ===", flush=True)
        r = run(n)
        results.append(r)
        print(json.dumps(r, ensure_ascii=False), flush=True)
        OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2))
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
