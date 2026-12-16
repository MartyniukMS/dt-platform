"""Емулятор edge-агента лабораторного 3D-принтера: публікує стан за MQTT.

Запуск з кореня репозиторію: python emulator/emulator.py --rate 1
Емулює цикл «нагрівання → друк по шарах» і публікує відліки у форматі пристрою
(короткі назви полів, код стану, 0/1 для філаменту) в тему pzks/<ім’я>/telemetry з QoS 1.
ЛР 4: канал — взаємний TLS (сертифікат <ім’я>), кожне повідомлення має тег HMAC
(поле mac), а номери seq продовжуються між запусками (emulator/seq.txt).
Кожне повідомлення записується також у results/source.csv — «істина джерела»,
з якою порівнюють стан двійника.
"""
import argparse
import csv
import json
import math
import random
import time

from secure import connect, first_seq, load_key, sign

STATES = {"off": 0, "idle": 1, "heating": 2, "printing": 3,
          "paused": 4, "finished": 5, "error": 6}   # коди стану в пристрої
HOTEND_TARGET, BED_TARGET = 210.0, 60.0
LAYER_TIME = 30.0      # с на шар
LAYERS = 120           # шарів у завданні
HEAT_TIME = 20.0       # с нагрівання на початку сеансу (скорочено для лабораторії)
PERIMETER = [(40, 40), (210, 40), (210, 170), (40, 170)]  # контур шару, мм


def position(phase):
    """Точка на прямокутному контурі шару; phase ∈ [0, 1)."""
    seg = int(phase * 4) % 4
    k = phase * 4 - int(phase * 4)
    (x0, y0), (x1, y1) = PERIMETER[seg], PERIMETER[(seg + 1) % 4]
    return x0 + (x1 - x0) * k, y0 + (y1 - y0) * k


def sample(t):
    """Один відлік стану принтера через t с від початку сеансу (формат пристрою)."""
    g = random.gauss
    chamber = 32 + 6 * (1 - math.exp(-t / 900))
    if t < HEAT_TIME:                                   # нагрівання
        k = t / HEAT_TIME
        return {"th": round(25 + (HOTEND_TARGET - 25) * k + g(0, 0.3), 2),
                "tb": round(25 + (BED_TARGET - 25) * k + g(0, 0.2), 2),
                "tc": round(chamber + g(0, 0.05), 2), "rh": round(38 + g(0, 0.3), 1),
                "x": 0.0, "y": 0.0, "z": 5.0, "v": 0.0,
                "vib": round(abs(0.15 + g(0, 0.03)), 3), "fr": 0.0, "fil": 1,
                "pw": round(280 + g(0, 5), 1), "st": STATES["heating"],
                "ly": 0, "pr": 0.0}
    tp = t - HEAT_TIME                                   # друк
    layer = min(int(tp // LAYER_TIME), LAYERS - 1)
    x, y = position((tp % LAYER_TIME) / LAYER_TIME * 3)  # 3 обходи контуру за шар
    speed = 80 + g(0, 4)
    return {"th": round(HOTEND_TARGET + g(0, 0.6), 2),
            "tb": round(BED_TARGET + g(0, 0.2), 2),
            "tc": round(chamber + g(0, 0.05), 2), "rh": round(37 + g(0, 0.3), 1),
            "x": round(x, 2), "y": round(y, 2), "z": round(0.2 + 0.2 * layer, 2),
            "v": round(max(0.0, speed), 1),
            "vib": round(abs(2.4 + g(0, 0.25)), 3),
            "fr": round(max(0.0, 3.1 + g(0, 0.15)), 2), "fil": 1,
            "pw": round(165 + g(0, 8), 1), "st": STATES["printing"],
            "ly": layer + 1, "pr": round(min(100.0, 100 * tp / (LAYERS * LAYER_TIME)), 2)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="printer-1", help="ім’я двійника")
    ap.add_argument("--rate", type=float, default=1.0, help="повідомлень за секунду")
    ap.add_argument("--count", type=int, default=0,
                    help="кількість повідомлень; 0 — без обмеження")
    args = ap.parse_args()

    topic = f"pzks/{args.name}/telemetry"
    client, key = connect(args.name), load_key(args.name)
    print(f"Публікація в {topic}, {args.rate} повідомл./с. Ctrl+C — зупинка")

    period, start, info = 1 / args.rate, time.time(), None
    next_time = start
    first = seq = first_seq()
    with open("results/source.csv", "w", newline="") as f:
        log = csv.writer(f)
        log.writerow(["seq", "ts", *sample(0).keys()])
        try:
            while args.count == 0 or seq - first < args.count:
                seq += 1
                now = time.time()
                msg = {"seq": seq, "ts": int(now * 1000), **sample(now - start)}
                info = client.publish(topic, json.dumps(sign(key, topic, msg)), qos=1)
                log.writerow(msg.values())
                next_time += period
                time.sleep(max(0.0, next_time - time.time()))
        except KeyboardInterrupt:
            pass
    if info is not None:
        info.wait_for_publish(timeout=5)   # дочекатися PUBACK останнього повідомлення
    client.loop_stop()
    client.disconnect()
    print(f"Надіслано повідомлень: {seq - first}")

if __name__ == "__main__":
    main()
