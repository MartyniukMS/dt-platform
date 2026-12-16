"""NFR-03: затримка синхронізації для 1 і для N двійників за однакової сумарної частоти.

Запуск з кореня репозиторію:
    python load/multi_twin.py --twins 10 --seconds 60            # NFR-03: 1 і 10 принтерів по 1 Гц
    python load/multi_twin.py --twins 10 --rate 30 --same-total --out results/multi_twin_300.md
        # 300 повідомлень/с: на один двійник проти розподілу на 10
Створює двійники org.pzks:printer-2…N (політика й примірник з twin/), підписується на
зміни всіх через SSE і публікує стан кожного принтера раз на секунду. Порівнює p95
затримки для 1 і для N двійників; ціль NFR-03 — зростання не більш ніж на 30 %.
ЛР 4: кожен принтер публікує зі своїм сертифікатом і ключем HMAC (sh security/pki.sh),
перевіряльник має працювати.
"""
import argparse
import json
import statistics
import threading
import time
from pathlib import Path

import sys

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "emulator"))
from secure import connect, first_seq, load_key, sign  # noqa: E402

API = "http://localhost:8080/api/2"
AUTH = ("ditto", "ditto")
SSE = "http://localhost:8090/api/2/things"
ROOT = Path(__file__).resolve().parent.parent
MSG = {"th": 210.0, "tb": 60.0, "tc": 34.0, "rh": 37.0, "x": 120.0, "y": 100.0, "z": 5.0,
       "v": 80.0, "vib": 2.4, "fr": 3.1, "fil": 1, "pw": 165.0, "st": 3, "ly": 24, "pr": 20.0}


def ensure_twin(name):
    tid = f"org.pzks:{name}"
    policy = json.loads((ROOT / "twin/policy.json").read_text(encoding="utf-8"))
    thing = json.loads((ROOT / "twin/printer-1.json").read_text(encoding="utf-8"))
    thing["policyId"] = tid
    thing["attributes"]["serialNo"] = f"PRN-2024-{name.split('-')[1].zfill(4)}"
    requests.put(f"{API}/policies/{tid}", json=policy, auth=AUTH, timeout=30)
    requests.put(f"{API}/things/{tid}", json=thing, auth=AUTH, timeout=30)
    return tid


def run(names, seconds, rate=1.0):
    delays, ready = [], threading.Event()
    stop = threading.Event()

    def listen():
        params = {"ids": ",".join(f"org.pzks:{n}" for n in names), "fields": "thingId,features"}
        with requests.get(SSE, params=params, headers={"Accept": "text/event-stream"},
                          stream=True, timeout=(5, None)) as r:
            ready.set()
            for line in r.iter_lines(chunk_size=None, decode_unicode=True):
                if stop.is_set():
                    break
                if line.startswith("data:") and len(line) > 5:
                    now = time.time() * 1000
                    ts = json.loads(line[5:]).get("features", {}).get("sync", {}) \
                        .get("properties", {}).get("ts")
                    if ts:
                        delays.append(now - ts)

    threading.Thread(target=listen, daemon=True).start()
    ready.wait(10)
    time.sleep(1)
    clients = {n: (connect(n), load_key(n)) for n in names}   # пристрій — свій сертифікат
    first = seq = first_seq()
    t0 = time.time()
    period = 1 / rate
    for k in range(int(seconds * rate)):
        for i, n in enumerate(names):          # рівномірно розподілити в межах періоду
            target = t0 + k * period + period * i / len(names)
            time.sleep(max(0.0, target - time.time()))
            seq += 1
            msg = {"seq": seq, "ts": int(time.time() * 1000), **MSG}
            client, key = clients[n]
            topic = f"pzks/{n}/telemetry"
            client.publish(topic, json.dumps(sign(key, topic, msg)), qos=1)
    time.sleep(2)
    stop.set()
    for client, _ in clients.values():
        client.loop_stop()
        client.disconnect()
    seq -= first
    d = sorted(delays)
    return {"twins": len(names), "sent": seq, "received": len(d),
            "p50_ms": round(statistics.median(d)), "p95_ms": round(d[max(0, round(0.95 * len(d)) - 1)])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--twins", type=int, default=10)
    ap.add_argument("--seconds", type=int, default=60)
    ap.add_argument("--rate", type=float, default=1.0, help="повідомлень/с на один двійник")
    ap.add_argument("--same-total", action="store_true",
                    help="один двійник отримує ту саму сумарну частоту, що й N двійників")
    ap.add_argument("--out", default="results/multi_twin.md")
    args = ap.parse_args()
    names = [f"printer-{i}" for i in range(1, args.twins + 1)]
    for n in names[1:]:
        ensure_twin(n)
    one_rate = args.rate * args.twins if args.same_total else args.rate
    one = run(names[:1], args.seconds, one_rate)
    many = run(names, args.seconds, args.rate)
    growth = many["p95_ms"] / one["p95_ms"] - 1
    lines = ["| Конфігурація | Надіслано | Отримано | p50, мс | p95, мс |", "|---|---:|---:|---:|---:|"]
    for r, per in ((one, one_rate), (many, args.rate)):
        lines.append(f"| {r['twins']} двійн. × {per:g} Гц | {r['sent']} | {r['received']} | {r['p50_ms']} | {r['p95_ms']} |")
    lines.append("")
    if args.same_total:
        lines.append(f"Однакова сумарна частота: p95 {one['p95_ms']} мс на одному двійнику "
                     f"проти {many['p95_ms']} мс на {args.twins}; втрати "
                     f"{1 - one['received'] / one['sent']:.1%} проти "
                     f"{1 - many['received'] / many['sent']:.1%}")
    else:
        lines.append(f"Зростання p95: {growth:+.0%} (ціль NFR-03: ≤ +30 % — "
                     f"{'виконано' if growth <= 0.30 else 'НЕ виконано'})")
    report = "\n".join(lines)
    print(report)
    (ROOT / args.out).write_text(report + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
