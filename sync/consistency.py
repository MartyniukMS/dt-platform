"""Перевірка узгодженості стану двійника з джерелом даних.

Запуск з кореня репозиторію після сеансу емулятора, під час якого
працював історик: python sync/consistency.py [--out results/consistency.md]
Порівнює results/source.csv (що надіслало джерело) з історією станів
у InfluxDB і з поточним станом двійника в Ditto.
"""
import argparse
import csv
import statistics

import requests
from influxdb_client import InfluxDBClient

THING = "org.pzks:printer-1"
API = f"http://localhost:8090/api/2/things/{THING}"
INFLUX = {"url": "http://localhost:8086", "token": "dt-lab-token", "org": "pzks"}
TARGET_MS = 250   # NFR-01: затримка синхронізації, мс
STATES = ["off", "idle", "heating", "printing", "paused", "finished", "error"]

# поле пристрою → (feature, властивість моделі, перетворення значення джерела)
NUM = float
FIELDS = {
    "th": ("thermal", "hotend", NUM), "tb": ("thermal", "bed", NUM),
    "tc": ("thermal", "chamberTemp", NUM), "rh": ("thermal", "chamberHumidity", NUM),
    "x": ("motion", "x", NUM), "y": ("motion", "y", NUM), "z": ("motion", "z", NUM),
    "v": ("motion", "speed", NUM), "vib": ("motion", "vibration", NUM),
    "fr": ("feeder", "flowRate", NUM),
    "fil": ("feeder", "filamentPresent", lambda s: int(s) == 1),
    "pw": ("power", "power", NUM),
    "st": ("job", "state", lambda s: STATES[int(s)]),
    "ly": ("job", "layer", NUM), "pr": ("job", "progress", NUM),
}


def same(a, b):
    if isinstance(a, float) or isinstance(b, float):
        return abs(float(a) - float(b)) < 1e-9
    return a == b


def source():
    with open("results/source.csv", newline="") as f:
        return {int(row["seq"]): row for row in csv.DictReader(f)}


def history(start_ms, stop_ms):
    """Стани двійника з InfluxDB за інтервал часу джерела: {seq: запис}."""
    start, stop = start_ms * 1_000_000, (stop_ms + 1) * 1_000_000
    query = f'''from(bucket: "twin")
  |> range(start: time(v: {start}), stop: time(v: {stop}))
  |> filter(fn: (r) => r._measurement == "twin_state")
  |> filter(fn: (r) => r.thing == "{THING}")
  |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value")'''
    with InfluxDBClient(**INFLUX) as client:
        tables = client.query_api().query(query)
    return {int(r["seq"]): r.values for t in tables for r in t.records}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/consistency.md")
    args = ap.parse_args()

    src = source()
    stamps = [int(r["ts"]) for r in src.values()]
    hist = history(min(stamps), max(stamps))
    missing = sorted(set(src) - set(hist))
    wrong = [s for s in set(src) & set(hist)
             if any(not same(conv(src[s][k]), hist[s][prop])
                    for k, (_, prop, conv) in FIELDS.items())]
    order = sorted(hist.values(), key=lambda r: r["revision"])
    reordered = sum(1 for a, b in zip(order, order[1:]) if b["seq"] < a["seq"])
    revs = [int(r["revision"]) for r in order]
    gaps = revs[-1] - revs[0] + 1 - len(revs) if revs else 0
    twin = requests.get(API, timeout=10).json()["features"]
    last = src[max(src)]
    final_ok = all(same(conv(last[k]), twin[f]["properties"][p])
                   for k, (f, p, conv) in FIELDS.items())
    delays = sorted(r["sync_ms"] for r in hist.values())
    latency = "немає даних"
    if delays:
        p95 = delays[max(0, round(0.95 * len(delays)) - 1)]
        verdict = "виконано" if p95 <= TARGET_MS else "НЕ виконано"
        latency = (f"{statistics.median(delays):.0f} / {p95:.0f} "
                   f"(ціль ≤ {TARGET_MS}: {verdict})")
    report = "\n".join([
        "| Перевірка | Результат |",
        "|---|---|",
        f"| Надіслано джерелом | {len(src)} |",
        f"| Є в історії двійника | {len(hist)} ({len(hist) / len(src):.1%}) |",
        f"| Втрачено (номери) | {len(missing)} {missing[:10]} |",
        f"| Розбіжність значень | {len(wrong)} |",
        f"| Позачергові оновлення | {reordered} |",
        f"| Пропущені ревізії (не дійшли до історика) | {gaps} |",
        f"| Кінцевий стан = останній відлік | {'так' if final_ok else 'НІ'} |",
        f"| Затримка синхронізації p50 / p95, мс | {latency} |",
    ])
    print(report)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(report + "\n")


if __name__ == "__main__":
    main()
