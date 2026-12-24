"""Probe startup KV pool capacity at 4 slots for several --max-context values."""
import json
import re
import subprocess
import time
import urllib.request
from pathlib import Path

ENGINE = r"C:\Users\chenhua\Desktop\muse-glimmer-1.5-5090\basalt-v0.11.0-windows-x64\bin\basalt.exe"
LOGDIR = Path(r"D:\models\muse-glimmer-1.5\logs")
MODELS = {
    "stq350": r"D:\models\muse-glimmer-1.5\Muse-Glimmer-1.5-30B-STQ-3.50bpw-Attn4.00.basalt",
    "nvfp4": r"D:\models\muse-glimmer-1.5\Muse-Glimmer-1.5-30B-NVFP4.basalt",
}
CTXS = [1048576, 786432, 524288, 393216, 262144]


def probe(tag, model, ctx):
    log = LOGDIR / f"probe_{tag}_{ctx}.log"
    cmd = [ENGINE, "serve", model, "--gpu", "0", "--kv", "nvfp4",
           "--max-context", str(ctx), "--spec", "16", "--vision", "dynamic",
           "--vram-reserve-mib", "256", "--max-running", "4", "--port", "8080"]
    with open(log, "w", encoding="utf-8", errors="replace") as lf:
        p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT)
        ok = False
        t0 = time.monotonic()
        while time.monotonic() - t0 < 90:
            txt = log.read_text(encoding="utf-8", errors="replace")
            if "did not load" in txt:
                break
            try:
                with urllib.request.urlopen("http://127.0.0.1:8080/v1/models", timeout=2) as r:
                    if json.load(r)["data"][0].get("status", {}).get("value") == "loaded":
                        ok = True
                        break
            except Exception:
                pass
            time.sleep(0.5)
        p.terminate()
        try:
            p.wait(timeout=20)
        except Exception:
            p.kill()
    txt = log.read_text(encoding="utf-8", errors="replace")
    kv = re.findall(r"basalt museglimmer: KV pool: ([^\n]+)", txt)
    free = re.findall(r"basalt serve: (\d+ MiB of VRAM free[^\n]*)", txt)
    err = re.findall(r"\[server\] error: ([^\n]+)", txt)
    slots = re.findall(r"\[server\] slots\s+([^\n]+)", txt)
    return {"model": tag, "ctx": ctx, "ok": ok, "kv_pool": kv[-1:] or [],
            "free": free[-1:] or [], "slots": slots[-1:] or [], "error": err[-1:] or []}


for tag, model in MODELS.items():
    for ctx in CTXS:
        r = probe(tag, model, ctx)
        print(json.dumps(r, ensure_ascii=False), flush=True)
print("DONE", flush=True)
