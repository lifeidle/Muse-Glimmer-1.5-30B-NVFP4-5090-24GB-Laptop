"""Matched 1..8 slot comparison at 256K context (fits both models at 8 slots)."""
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
OUT = Path(r"D:\models\muse-glimmer-1.5\bench_compare_256k.json")
URL = "http://127.0.0.1:8080/v1/chat/completions"
PROMPT = "Explain how a B-tree differs from an LSM tree, with a worked example of each. Write a detailed answer of about 600 words."
MODELS = {
    "stq350": r"D:\models\muse-glimmer-1.5\Muse-Glimmer-1.5-30B-STQ-3.50bpw-Attn4.00.basalt",
    "nvfp4": r"D:\models\muse-glimmer-1.5\Muse-Glimmer-1.5-30B-NVFP4.basalt",
}


def wait_ready(log: Path, timeout=120):
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        if "did not load" in log.read_text(encoding="utf-8", errors="replace"):
            return False
        try:
            with urllib.request.urlopen("http://127.0.0.1:8080/v1/models", timeout=2) as r:
                if json.load(r)["data"][0].get("status", {}).get("value") == "loaded":
                    return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def post(payload):
    body = json.dumps(payload).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            res = json.load(r)
        return {"ok": True, "wall": time.monotonic() - t0, "usage": res.get("usage", {})}
    except Exception as e:
        return {"ok": False, "wall": time.monotonic() - t0, "error": str(e)}


def parse_log(log: Path):
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    done, totals, errs = [], [], []
    for l in lines:
        if "[server] s" in l and " done " in l:
            f = l.split()
            done.append({"slot": int(f[1].lstrip("s")), "toks": int(f[5].lstrip("tg=")),
                         "tps": float(f[6].rstrip("t/s")), "acc": int(f[7].lstrip("acc=").rstrip("%")),
                         "ttft": float(f[9].lstrip("ttft=").rstrip("s"))})
        mt = re.search(r"live \|.*?\| total ([\d.]+)t/s", l)
        if mt:
            totals.append(float(mt.group(1)))
        if "did not load" in l:
            errs.append(l.strip())
    done.sort(key=lambda x: x["slot"])
    return done, totals, errs


def run(tag, model, n):
    log = LOGDIR / f"cmp256_{tag}_{n}.log"
    cmd = [ENGINE, "serve", model, "--gpu", "0", "--kv", "nvfp4",
           "--max-context", "262144", "--spec", "16", "--vision", "dynamic",
           "--vram-reserve-mib", "256", "--max-running", str(n), "--port", "8080"]
    with open(log, "w", encoding="utf-8", errors="replace") as lf:
        p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT)
        try:
            if not wait_ready(log):
                return {"model": tag, "slots": n, "error": "did not load"}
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
                p.wait(timeout=20)
            except Exception:
                p.kill()
    done, totals, errs = parse_log(log)
    total_toks = sum(d["toks"] for d in done)
    return {
        "model": tag, "slots": n, "wall_s": round(wall, 2),
        "total_tokens": total_toks,
        "aggregate_tok_s": round(total_toks / wall, 1) if wall else None,
        "live_total_median_tok_s": round(statistics.median(totals), 1) if totals else None,
        "live_total_max_tok_s": max(totals) if totals else None,
        "slot_tps": [d["tps"] for d in done],
        "slot_acc": [d["acc"] for d in done],
        "ttft_s": [d["ttft"] for d in done],
    }


def main():
    results = []
    for tag, model in MODELS.items():
        for n in range(1, 9):
            r = run(tag, model, n)
            results.append(r)
            print(json.dumps(r, ensure_ascii=False), flush=True)
            OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2))
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
