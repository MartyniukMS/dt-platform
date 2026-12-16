"""Експеримент Г-01: опитування API (варіант A) проти push-сповіщень (B).

Запуск з кореня репозиторію: python experiment/run.py
Перевіряльник має працювати, емулятор — ні. У кожному прогоні Locust
публікує телеметрію, а спостерігач на місці інтерфейсу фіксує вік стану
в момент, коли вперше його отримав: L = t_показу − t_дж. Метрика
прогону — медіана L, мс. Результат: results/experiment.csv.
"""
import csv
import json
import os
import random
import statistics
import subprocess
import sys
import time

import requests

API = "http://127.0.0.1:8090/api/2/things"   # не localhost: у Windows +2 с на спробу IPv6
THING = "org.pzks:printer-1"
RUNS = 8                  # прогонів на кожен варіант
WARMUP, RUN_TIME = 5, 30  # прогрів і вимірювання в одному прогоні, с
POLL_S = 0.4              # період опитування у варіанті A, с (Г-01, ЛР 1)
SEED = 2026               # початкове значення для порядку прогонів


def observe_poll(stop):
    """Варіант A: інтерфейс опитує стан з періодом POLL_S."""
    seen, samples = None, []
    url = f"{API}/{THING}/features/sync/properties"
    http = requests.Session()   # постійне з’єднання, як у браузері
    while time.time() < stop:
        tick = time.time()
        sync = http.get(url, timeout=5).json()
        now = time.time()
        if sync["seq"] != seen:
            seen = sync["seq"]
            samples.append((now, sync["seq"], now * 1000 - sync["ts"]))
        time.sleep(max(0.0, POLL_S - (time.time() - tick)))
    return samples


def observe_push(stop):
    """Варіант B: платформа сама надсилає зміни потоком подій SSE."""
    samples = []
    params = {"ids": THING, "fields": "features/sync"}
    headers = {"Accept": "text/event-stream"}
    with requests.get(API, params=params, headers=headers, stream=True,
                      timeout=(5, 10)) as r:
        r.raise_for_status()
        r.encoding = "utf-8"
        for line in r.iter_lines(chunk_size=None, decode_unicode=True):
            now = time.time()
            if now >= stop:
                break
            if line.startswith("data:") and len(line) > 5:
                sync = json.loads(line[5:])["features"]["sync"]["properties"]
                samples.append((now, sync["seq"], now * 1000 - sync["ts"]))
    return samples


def main():
    order = ["A"] * RUNS + ["B"] * RUNS
    random.Random(SEED).shuffle(order)          # рандомізований порядок
    env = {**os.environ, "STEPS": "1", "STEP_TIME": str(WARMUP + RUN_TIME + 5)}
    command = [sys.executable, "-m", "locust", "-f", "load/locustfile.py",
               "--headless", "--only-summary"]
    with open("results/experiment.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["run", "variant", "n", "shown_pct", "median_ms", "p95_ms"])
        for run, variant in enumerate(order, 1):
            load = subprocess.Popen(command, env=env, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL)
            start = time.time() + WARMUP
            observe = observe_poll if variant == "A" else observe_push
            samples = [s for s in observe(start + RUN_TIME) if s[0] >= start]
            load.wait()
            ages = sorted(s[2] for s in samples)
            passed = samples[-1][1] - samples[0][1] + 1   # станів пройшло
            row = [run, variant, len(ages),
                   round(100 * len(ages) / passed, 1),
                   round(statistics.median(ages), 1),
                   round(ages[max(0, round(0.95 * len(ages)) - 1)], 1)]
            out.writerow(row)
            f.flush()
            print(row, flush=True)


if __name__ == "__main__":
    main()
