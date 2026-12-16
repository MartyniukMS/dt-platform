"""Часова діаграма запису Performance (трасування Chromium): кадри анімації на
головному потоці рендерера (T_ЦП) і завдання процесу ГП.

Запуск: python scene/tools/trace_plot.py trace-before.json trace-after.json docs/img/performance.png
Файли трасування записує DevTools (Performance → Save profile) або puppeteer page.tracing.
"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

WINDOW = 0.25  # с: фрагмент запису для діаграми


def tracks(path):
    ev = json.load(open(path, encoding="utf-8"))["traceEvents"]
    names = {(e["pid"], e["tid"]): e["args"]["name"] for e in ev if e.get("name") == "thread_name"}
    raf = [e for e in ev if e.get("name") == "FireAnimationFrame" and e.get("ph") == "X"]
    main = (raf[0]["pid"], raf[0]["tid"])
    gpu_tid = next(k for k, v in names.items() if v == "CrGpuMain")
    gpu = [e for e in ev if (e["pid"], e.get("tid")) == gpu_tid and e.get("name") == "GPUTask"
           and e.get("ph") == "X"]
    t0 = raf[len(raf) // 2]["ts"]                     # середина запису
    cut = lambda lst: [((e["ts"] - t0) / 1000, e.get("dur", 0) / 1000) for e in lst
                       if 0 <= e["ts"] - t0 <= WINDOW * 1e6]
    durs = sorted(e["dur"] / 1000 for e in raf)
    return cut(raf), cut(gpu), durs[len(durs) // 2], durs[int(0.99 * len(durs))], len(raf), main


fig, axes = plt.subplots(len(sys.argv) - 2, 1, figsize=(10, 2.2 * (len(sys.argv) - 2)), sharex=True)
for ax, path in zip(axes, sys.argv[1:-1]):
    raf, gpu, p50, p99, n, _ = tracks(path)
    ax.broken_barh(raf, (10, 8), color="#e6a23c")
    ax.broken_barh(gpu, (0, 8), color="#4c9be8")
    ax.set_yticks([4, 14], ["GPU (CrGpuMain)", "Main: Animation frame"])
    ax.set_title(f"{path.split('/')[-1].split(chr(92))[-1]}: кадрів анімації за 5 с — {n}, "
                 f"тривалість p50 {p50:.1f} мс, p99 {p99:.1f} мс", fontsize=10)
    ax.grid(axis="x", alpha=0.3)
axes[-1].set_xlabel("час від середини запису, мс")
fig.tight_layout()
fig.savefig(sys.argv[-1], dpi=130)
print("Збережено", sys.argv[-1])
