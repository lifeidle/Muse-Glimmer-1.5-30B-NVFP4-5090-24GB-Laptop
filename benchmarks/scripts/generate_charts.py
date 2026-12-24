"""Generate the PNG charts used in README.md from the measured JSON results."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
CHARTS = ROOT / "charts"
CHARTS.mkdir(parents=True, exist_ok=True)

BG = (250, 251, 253)
WHITE = (255, 255, 255)
INK = (24, 32, 48)
MUTED = (100, 112, 132)
GRID = (224, 229, 238)
BLUE = (37, 99, 235)      # NVFP4 (chosen)
PURPLE = (124, 58, 237)   # STQ 3.50
TEAL = (13, 148, 136)
AMBER = (217, 119, 6)
GREEN = (22, 163, 74)
RED = (220, 38, 38)

FONT = "C:/Windows/Fonts/segoeui.ttf"
FONT_B = "C:/Windows/Fonts/segoeuib.ttf"


def f(size, bold=False):
    return ImageFont.truetype(FONT_B if bold else FONT, size)


def canvas(w, h, title, subtitle):
    im = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(im)
    d.text((48, 34), title, font=f(30, True), fill=INK)
    d.text((48, 76), subtitle, font=f(17), fill=MUTED)
    return im, d


def bar(d, x, y, w, h, color, label=None, right=None):
    if w > 0:
        d.rounded_rectangle([x, y, x + w, y + h], radius=5, fill=color)
    if label:
        d.text((x + w + 12, y + (h - 16) // 2), label, font=f(16, True), fill=INK)
    if right:
        d.text((x - 12, y + (h - 16) // 2), right, font=f(15), fill=MUTED, anchor="ra")


def legend(d, x, y, items):
    for i, (color, text) in enumerate(items):
        px = x + i * 330
        d.rounded_rectangle([px, y, px + 16, y + 16], radius=3, fill=color)
        d.text((px + 24, y - 2), text, font=f(16), fill=MUTED)


def save(im, name):
    path = CHARTS / name
    im.save(path, "PNG", optimize=True)
    print(path)


# 1. Quality (same-machine BF16 quality suite v2)
im, d = canvas(1200, 480, "BF16 Fidelity - Quality Suite v2",
               "417 conversations / 322,164 assistant tokens / Basalt 0.11.0 / RTX 5090 Laptop 175W / paired bootstrap 2000")
legend(d, 48, 122, [(PURPLE, "STQ 3.50bpw"), (BLUE, "NVFP4 (chosen)")])
rows = [
    ("STQ 3.50 + int8 KV", 0.03593, 94.23, PURPLE),
    ("STQ 3.50 + nvfp4 KV", 0.04391, 93.57, PURPLE),
    ("NVFP4 + nvfp4 KV", 0.05374, 92.75, BLUE),
]
d.text((48, 168), "Mean KLD vs BF16 (lower is better)", font=f(17, True), fill=MUTED)
for i, (name, kld, top1, color) in enumerate(rows):
    y = 205 + i * 78
    d.text((48, y + 6), name, font=f(18, True), fill=INK)
    bar(d, 360, y, int(kld / 0.06 * 560), 30, color,
        label=f"KLD {kld:.4f}   |   Top-1 {top1:.2f}%")
d.line([(48, 440), (1152, 440)], fill=GRID, width=1)
d.text((48, 448), "PPL ratio: 1.0396 (STQ+int8)  |  1.0471 (STQ+nvfp4)  |  1.0765 (NVFP4+nvfp4)",
       font=f(15), fill=MUTED)
save(im, "01-quality.png")

# 2. Concurrency 1..8 slots at 256K context (matched)
im, d = canvas(1200, 560, "Aggregate Decode Throughput - 1 to 8 Slots",
               "256K context / --spec 16 --kv nvfp4 --vision dynamic / 512 output tokens per slot / live total median")
legend(d, 48, 122, [(BLUE, "NVFP4 (chosen)"), (PURPLE, "STQ 3.50bpw")])
stq = [134.0, 169.5, 204.0, 283.0, 289.0, 307.0, 345.0, 386.0]
nv = [169.0, 195.0, 222.0, 288.0, 316.0, 337.0, 366.0, 386.0]
x0, y0, x1, y1 = 110, 170, 1120, 470
for v in (0, 100, 200, 300, 400):
    yy = y1 - int(v / 400 * (y1 - y0))
    d.line([(x0, yy), (x1, yy)], fill=GRID, width=1)
    d.text((x0 - 12, yy - 9), str(v), font=f(14), fill=MUTED, anchor="ra")
step = (x1 - x0) // 7
pts_n = [(x0 + i * step, y1 - int(v / 400 * (y1 - y0))) for i, v in enumerate(nv)]
pts_s = [(x0 + i * step, y1 - int(v / 400 * (y1 - y0))) for i, v in enumerate(stq)]
d.line(pts_n, fill=BLUE, width=4, joint="curve")
d.line(pts_s, fill=PURPLE, width=4, joint="curve")
for i, (pn, ps) in enumerate(zip(pts_n, pts_s)):
    d.ellipse([pn[0] - 5, pn[1] - 5, pn[0] + 5, pn[1] + 5], fill=BLUE)
    d.ellipse([ps[0] - 5, ps[1] - 5, ps[0] + 5, ps[1] + 5], fill=PURPLE)
    d.text((pn[0], y1 + 14), str(i + 1), font=f(16, True), fill=INK, anchor="ma")
    if i in (0, 3, 7):
        d.text((pn[0] + 6, pn[1] - 26), f"{nv[i]:.0f}", font=f(14, True), fill=BLUE)
        d.text((pn[0] + 6, ps[1] + 8), f"{stq[i]:.0f}", font=f(14, True), fill=PURPLE)
d.text(((x0 + x1) // 2, y1 + 46), "Concurrent slots", font=f(17, True), fill=MUTED, anchor="ma")
d.text((48, 532), "NVFP4 leads by 10-20% at 1-7 slots; both converge at 386 tok/s at 8 slots.",
       font=f(16), fill=MUTED)
save(im, "02-concurrency.png")

# 3. 4 slots x 200K real context - dual panel
im, d = canvas(1200, 650, "Real Long-Context Load: 4 Slots x 200K Tokens",
               "--max-context 716800 / --max-running 4 / --kv-pool on / 199,004 prompt tokens + 512 output per slot")
legend(d, 48, 122, [(BLUE, "NVFP4 (chosen)"), (PURPLE, "STQ 3.50bpw")])

def panel(y, title, nv_val, stq_val, mx, fmt):
    d.rounded_rectangle([48, y, 1152, y + 205], radius=10, fill=WHITE, outline=GRID, width=1)
    d.text((72, y + 16), title, font=f(19, True), fill=INK)
    d.text((72, y + 72), "NVFP4", font=f(16, True), fill=INK)
    d.text((72, y + 150), "STQ 3.50", font=f(16, True), fill=INK)
    bar(d, 250, y + 68, int(nv_val / mx * 720), 30, BLUE, label=fmt(nv_val))
    bar(d, 250, y + 146, int(stq_val / mx * 720), 30, PURPLE, label=fmt(stq_val))

panel(160, "Prefill throughput (tok/s, higher is better)", 2319.5, 1405.6, 2700, lambda v: f"{v:,.0f} tok/s")
panel(390, "4th slot time-to-first-token (seconds, lower is better)", 331.2, 553.9, 650, lambda v: f"{v:.0f} s")
d.text((48, 602), "NVFP4: 65% faster prefill, 40% lower last-slot TTFT, 343 s total wall vs 566 s for STQ.",
       font=f(16), fill=MUTED)
save(im, "03-4x200k.png")

# 4. KV pool & startup envelope at 4 slots
im, d = canvas(1200, 470, "KV Pool & Startup Envelope at 4 Slots",
               "--spec 16 --kv nvfp4 --vision dynamic --vram-reserve-mib 256 / RTX 5090 Laptop 24 GB")
d.text((48, 132), "Usable KV pool (GiB, higher is better)", font=f(18, True), fill=MUTED)
bar(d, 330, 168, int(6.64 / 8 * 620), 34, PURPLE, label="STQ 3.50   6.64 GiB / 1.90M positions")
bar(d, 330, 216, int(3.95 / 8 * 620), 34, BLUE, label="NVFP4   3.95 GiB / 1.13M positions")
d.text((48, 278), "Max --max-context that starts with 4 slots", font=f(18, True), fill=MUTED)
bar(d, 330, 314, 620, 34, PURPLE, label="STQ 3.50   1,048,576 (1M) OK")
bar(d, 330, 362, int(786432 / 1048576 * 620), 34, BLUE, label="NVFP4   786,432 (768K) OK - 1M refused")
d.line([(48, 424), (1152, 424)], fill=GRID, width=1)
d.text((48, 434), "4 x 200K needs 796K positions: fits both. 4 x 1M needs 4.19M positions: exceeds both pools.",
       font=f(15), fill=MUTED)
save(im, "04-kv-pool.png")
