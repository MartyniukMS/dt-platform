"""Навантажувальне тестування каналу телеметрії: ступінчасте зростання частоти.

Запуск з кореня репозиторію (історик має працювати):
    locust -f load/locustfile.py --headless --csv results/locust
Кожен користувач Locust — шлюз, що публікує RATE повідомлень за секунду;
кількість шлюзів зростає за STEPS. Кожне надіслане повідомлення
записується в results/sent.csv для підрахунку втрат.
ЛР 4: шлюз підключається з сертифікатом printer-1 і підписує повідомлення тегом HMAC.
"""
import csv
import itertools
import json
import os
import sys
import time

from locust import LoadTestShape, User, constant_throughput, task

sys.path.insert(0, "emulator")
from secure import connect, first_seq, load_key, sign  # noqa: E402

TOPIC = "pzks/printer-1/telemetry"
RATE = 5                                     # повідомлень за секунду на один шлюз
# кількість шлюзів на кожному ступені; STEPS=1 — стале навантаження
STEPS = [int(n) for n in os.getenv("STEPS", "1,2,5,10,20,40,80").split(",")]
STEP_TIME = int(os.getenv("STEP_TIME", "60"))   # тривалість ступеня, с
SEQ = itertools.count(first_seq() + 1)       # номери не повторюються (ЛР 4)
KEY = load_key("printer-1")
LOG_FILE = open("results/sent.csv", "w", newline="")
LOG = csv.writer(LOG_FILE)
LOG.writerow(["seq", "ts", "rate"])


class Gateway(User):
    wait_time = constant_throughput(RATE)

    def on_start(self):
        self.client = connect("printer-1")      # взаємний TLS (ЛР 4)

    def on_stop(self):
        self.client.loop_stop()
        self.client.disconnect()

    @task
    def publish(self):
        msg = sign(KEY, TOPIC, {
            "seq": next(SEQ), "ts": int(time.time() * 1000),
            "th": 210.0, "tb": 60.0, "tc": 34.0, "rh": 37.0,
            "x": 120.0, "y": 100.0, "z": 5.0, "v": 80.0, "vib": 2.4,
            "fr": 3.1, "fil": 1, "pw": 165.0, "st": 3, "ly": 24, "pr": 20.0})
        start = time.perf_counter()
        info = self.client.publish(TOPIC, json.dumps(msg), qos=1)
        info.wait_for_publish(timeout=5)
        rate = self.environment.runner.user_count * RATE
        LOG.writerow([msg["seq"], msg["ts"], rate])
        error = None if info.is_published() else TimeoutError("немає PUBACK")
        self.environment.events.request.fire(
            request_type="MQTT", name="publish", response_length=0,
            response_time=(time.perf_counter() - start) * 1000,
            exception=error)


class Steps(LoadTestShape):
    """Ступінчасте зростання кількості шлюзів; після останнього — стоп."""

    def tick(self):
        step = int(self.get_run_time() // STEP_TIME)
        if step >= len(STEPS):
            LOG_FILE.flush()
            return None
        return STEPS[step], 100   # кількість шлюзів, швидкість запуску
