"""4 concurrent slots, each with a real ~200K-token prompt, 700K max-context.

Flags: --spec 16 --kv nvfp4 --max-context 716800 --vision dynamic
       --vram-reserve-mib 256 --max-running 4 --kv-pool on (auto, max VRAM)
"""
import json
import re
import subprocess
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ENGINE = r"C:\Users\chenhua\Desktop\muse-glimmer-1.5-5090\basalt-v0.11.0-windows-x64\bin\basalt.exe"
LOGDIR = Path(r"D:\models\muse-glimmer-1.5\logs")
OUT = Path(r"D:\models\muse-glimmer-1.5\bench_200k4_results.json")
URL = "http://127.0.0.1:8080/v1/chat/completions"
MODELS = {
    "stq350": r"D:\models\muse-glimmer-1.5\Muse-Glimmer-1.5-30B-STQ-3.50bpw-Attn4.00.basalt",
    "nvfp4": r"D:\models\muse-glimmer-1.5\Muse-Glimmer-1.5-30B-NVFP4.basalt",
}
PARA = (
    "The architecture combines a 52-layer dense transformer with 39 sliding-window attention layers and 13 global layers. "
    "Each token passes a gated attention output and a SwiGLU feed-forward block. "
    "def verify(drafts, target):\n    accepted = []\n    for d in drafts:\n        if target.score(d) > threshold:\n"
    "            accepted.append(d)\n    return accepted\n\n"
)
REPEATS = 2687  # calibrated: ~200K tokens
SUFFIX = "Write a detailed answer of about 600 words based on the document."


def prompt_for(slot: int) -> str:
    rot = (slot * 137) % len(PARA)
    rotated = PARA[rot:] + PARA[:rot]
    return rotated * REPEATS + SUFFIX


def wait_ready(log: Path, timeout=180):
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
        time.sleep(1)
    return False


def post(payload):
    body = json.dumps(payload).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=3600) as r:
            res = json.load(r)
        return {"ok": True, "wall": time.monotonic() - t0, "usage": res.get("usage", {})}
    except Exception as e:
        return {"ok": False, "wall": time.monotonic() - t0, "error": str(e)}


def parse_log(log: Path):
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    done, totals, kv = [], [], []
    for l in lines:
        if "[server] s" in l and " done " in l:
            f = l.split()
            done.append({"slot": int(f[1].lstrip("s")), "prompt_tokens": int(f[3].lstrip("pp=").split("/")[0]),
                         "prefill_tps": float(f[5].rstrip("t/s")), "toks": int(f[6].lstrip("tg=")),
                         "tps": float(f[7].rstrip("t/s")), "acc": int(f[8].lstrip("acc=").rstrip("%")),
                         "ttft": float(f[10].lstrip("ttft=").rstrip("s"))})
        mt = re.search(r"live \|.*?\| total ([\d.]+)t/s", l)
        if mt:
            totals.append(float(mt.group(1)))
        if "KV pool:" in l or "did not load" in l or "slots " in l:
            kv.append(l.strip())
    done.sort(key=lambda x: x["slot"])
    return done, totals, kv[:6]


def run(tag, model):
    log = LOGDIR / f"b200k_{tag}.log"
    cmd = [ENGINE, "serve", model, "--gpu", "0", "--kv", "nvfp4",
           "--max-context", "716800", "--spec", "16", "--vision", "dynamic",
           "--vram-reserve-mib", "256", "--max-running", "4", "--kv-pool", "on", "--port", "8080"]
    with open(log, "w", encoding="utf-8", errors="replace") as lf:
        p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT)
        try:
            if not wait_ready(log):
                return {"model": tag, "error": "did not load", "log": str(log)}
            payload = {"model": Path(model).name,
                       "messages": [{"role": "user", "content": prompt_for(b)} for b in range(4)][0:1],
                       "max_tokens": 512, "temperature": 1.0, "top_p": 0.95, "top_k": 64}
            payloads = [dict(payload, messages=[{"role": "user", "content": prompt_for(b)}]) for b in range(4)]
            t0 = time.monotonic()
            with ThreadPoolExecutor(max_workers=4) as ex:
                resps = list(ex.map(post, payloads))
            wall = time.monotonic() - t0
        finally:
            p.terminate()
            try:
                p.wait(timeout=30)
            except Exception:
                p.kill()
    done, totals, kv = parse_log(log)
    eng_log = Path(r"C:\Users\chenhua\.cache\basalt")
    eng_kv = []
    for f in eng_log.glob("*/engine.log"):
        if "12-24 13:" in f.read_text(encoding="utf-8", errors="replace")[-4000:]:
            eng_kv += [l.strip() for l in f.read_text(encoding="utf-8", errors="replace").splitlines() if "KV pool:" in l or "VRAM free" in l][-2:]
    total_prompt = sum(d["prompt_tokens"] for d in done)
    total_out = sum(d["toks"] for d in done)
    return {
        "model": tag, "wall_s": round(wall, 2),
        "total_prompt_tokens": total_prompt, "total_output_tokens": total_out,
        "prefill_aggregate_tok_s": round(total_prompt / wall, 1) if wall else None,
        "output_aggregate_tok_s": round(total_out / wall, 1) if wall else None,
        "live_total_median_tok_s": sorted(totals)[len(totals)//2] if totals else None,
        "live_total_max_tok_s": max(totals) if totals else None,
        "per_slot": done,
        "server_lines": kv, "engine_kv": eng_kv[-4:],
        "ok": sum(1 for r in resps if r["ok"]),
    }


def main():
    results = []
    for tag, model in MODELS.items():
        print(f"=== {tag} 4x200K ===", flush=True)
        r = run(tag, model)
        results.append(r)
        print(json.dumps(r, ensure_ascii=False), flush=True)
        OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2))
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
