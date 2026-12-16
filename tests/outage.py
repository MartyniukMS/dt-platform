"""OutageTest (NFR-05, скорочено): розрив зв’язку пристрою з брокером на 60 с.

Запуск з кореня репозиторію: python tests/outage.py
Платформа, перевіряльник та історик мають працювати, емулятор — ні.
Пристрій printer-1 публікує 1 повідомлення/с (QoS 1) протягом 120 с; на 20-й
секунді брокер зупиняється на 60 с. Бібліотека paho ставить повідомлення
QoS 1 у чергу й надсилає після перепідключення. Підрахунок за номерами seq:
скільки дійшло до історії двійника, скільки відкинув перевіряльник і чому.
Не є тестом pytest: зупиняє брокер і триває ≈ 3 хв.
"""
import csv
import json
import subprocess
import sys
import time
from pathlib import Path

from influxdb_client import InfluxDBClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "emulator"))
from secure import connect, first_seq, load_key, sign  # noqa: E402

TOPIC = "pzks/printer-1/telemetry"
INFLUX = {"url": "http://127.0.0.1:8086", "token": "dt-lab-token", "org": "pzks"}
TOTAL, STOP_AT, OUTAGE = 120, 20, 60   # с


def compose(*args):
    subprocess.run(["docker", "compose", *args], cwd=ROOT / "platform", check=True,
                   capture_output=True)


def history(first, last):
    query = f'''from(bucket: "twin") |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "twin_state" and r._field == "seq")
  |> filter(fn: (r) => r._value >= {first} and r._value <= {last})'''
    with InfluxDBClient(**INFLUX) as client:
        return {int(r.get_value()) for t in client.query_api().query(query) for r in t.records}


def main():
    client, key = connect("printer-1"), load_key("printer-1")
    seq = first = first_seq()
    start = time.time()
    events = []
    for k in range(TOTAL):
        if k == STOP_AT:
            compose("stop", "mosquitto")
            events.append(f"{k} с: брокер зупинено")
        if k == STOP_AT + OUTAGE:
            compose("start", "mosquitto")
            events.append(f"{k} с: брокер запущено")
        seq += 1
        msg = {"seq": seq, "ts": int(time.time() * 1000), "th": 210.0, "tb": 60.0,
               "tc": 34.0, "rh": 37.0, "x": 120.0, "y": 100.0, "z": 5.0, "v": 80.0,
               "vib": 2.4, "fr": 3.1, "fil": 1, "pw": 165.0, "st": 3, "ly": 24, "pr": 20.0}
        client.publish(TOPIC, json.dumps(sign(key, TOPIC, msg)), qos=1)
        time.sleep(max(0.0, start + k + 1 - time.time()))
    time.sleep(30)                         # черги, перепідключення Ditto, пакети історика
    client.loop_stop()
    client.disconnect()
    sent = set(range(first + 1, seq + 1))
    got = history(first + 1, seq)
    with open(ROOT / "results" / "rejected.csv", encoding="utf-8") as f:
        rejected = {}
        for row in csv.reader(f):
            if row and row[2].isdigit() and int(row[2]) in sent:
                rejected[int(row[2])] = row[3]
    window = set(range(first + 1 + STOP_AT, first + 1 + STOP_AT + OUTAGE))
    lost = sorted(sent - got)
    reasons = {}
    for s in lost:
        r = rejected.get(s, "не дійшло до перевіряльника або Ditto")
        reasons[r] = reasons.get(r, 0) + 1
    lines = ["| Показник | Значення |", "|---|---|",
             f"| Надіслано (1 повідомл./с, {TOTAL} с) | {len(sent)} |",
             f"| Під час розриву ({OUTAGE} с) | {len(window)} |",
             f"| Дійшло до історії двійника | {len(got)} |",
             f"| Втрачено | {len(lost)} (ε = {100 * len(lost) / len(sent):.1f} %) |",
             f"| з них надіслано під час розриву | {len(set(lost) & window)} |"]
    lines += [f"| причина: {r} | {n} |" for r, n in reasons.items()]
    lines += ["", *[f"- {e}" for e in events]]
    out = "\n".join(lines)
    print(out)
    (ROOT / "results" / "outage.md").write_text(out + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
