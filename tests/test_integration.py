"""Інтеграційні тести каналу даних і синхронізації стану двійника.

Потребують запущених платформи, перевіряльника й історика; емулятор
і навантаження мають бути зупинені. Запуск: pytest tests/test_integration.py
"""
import itertools
import json
import math
import time

import pytest
import requests
from influxdb_client import InfluxDBClient
from secure import connect, first_seq, load_key, sign

TOPIC = "pzks/printer-1/telemetry"
THING = "http://127.0.0.1:8090/api/2/things/org.pzks:printer-1"   # не localhost: +2 с у Windows
INFLUX = {"url": "http://127.0.0.1:8086", "token": "dt-lab-token", "org": "pzks"}
TARGET_MS, GAMMA, N = 250, 0.95, 300   # NFR-01 і обсяг вибірки


@pytest.fixture(scope="module")
def device():
    client = connect("printer-1")
    yield client
    client.loop_stop()
    client.disconnect()


@pytest.fixture(scope="module")
def numbers():
    return itertools.count(first_seq() + 1)


def signed(seq, th=210.0):
    msg = {"seq": seq, "ts": int(time.time() * 1000), "th": th, "tb": 60.0,
           "tc": 34.0, "rh": 37.0, "x": 120.0, "y": 100.0, "z": 5.0, "v": 80.0,
           "vib": 2.4, "fr": 3.1, "fil": 1, "pw": 165.0, "st": 3, "ly": 24, "pr": 20.0}
    return sign(load_key("printer-1"), TOPIC, msg)


def publish(client, msg):
    client.publish(TOPIC, json.dumps(msg), qos=1).wait_for_publish(5)


def twin():
    params = {"fields": "features,_revision"}
    return requests.get(THING, params=params, timeout=10).json()


def wait_seq(seq, timeout=5.0):
    """Стан двійника, коли в ньому з’явився номер seq; інакше None."""
    end = time.time() + timeout
    while time.time() < end:
        state = twin()
        if state["features"]["sync"]["properties"]["seq"] == seq:
            return state
        time.sleep(0.1)
    return None


def history():
    """Історія за останні 5 хв: {seq: затримка синхронізації, мс}."""
    query = '''from(bucket: "twin") |> range(start: -5m)
  |> filter(fn: (r) => r._measurement == "twin_state")
  |> filter(fn: (r) => r.thing == "org.pzks:printer-1")
  |> filter(fn: (r) => r._field == "seq" or r._field == "sync_ms")
  |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value")'''
    with InfluxDBClient(**INFLUX) as client:
        tables = client.query_api().query(query)
    return {int(r["seq"]): r["sync_ms"] for t in tables for r in t.records}


def test_genuine_message_reaches_twin_and_history(device, numbers):
    seq = next(numbers)
    publish(device, signed(seq, th=211.25))
    state = wait_seq(seq)
    assert state is not None, "стан двійника не оновився за 5 с"
    assert state["features"]["thermal"]["properties"]["hotend"] == 211.25
    time.sleep(2)                          # історик записує пакетами
    assert seq in history()


def test_forged_message_does_not_change_twin(device, numbers):
    before, seq = twin(), next(numbers)
    publish(device, {**signed(seq), "th": 285.0})    # тег не відповідає
    assert wait_seq(seq, timeout=2) is None
    assert twin()["_revision"] == before["_revision"]


def test_duplicate_is_applied_once(device, numbers):
    before, msg = twin(), signed(next(numbers))
    publish(device, msg)
    publish(device, msg)                   # повторна доставка, як за QoS 1
    assert wait_seq(msg["seq"]) is not None
    time.sleep(1)
    assert twin()["_revision"] == before["_revision"] + 1


def test_out_of_range_rejected_by_model(device, numbers):
    """Власний контрактний тест (FR-07): тег правильний, перевіряльник пропускає,
    але 400 °C поза діапазоном моделі thermal (0…300 °C) — Ditto не змінює стан."""
    before, seq = twin(), next(numbers)
    publish(device, signed(seq, th=400.0))
    assert wait_seq(seq, timeout=3) is None
    after = twin()
    assert after["_revision"] == before["_revision"]
    assert after["features"]["thermal"]["properties"]["hotend"] != 400.0


def test_sync_latency_nfr01(device, numbers):
    sent = [next(numbers) for _ in range(N)]
    for seq in sent:                       # 20 повідомлень за секунду
        publish(device, signed(seq))
        time.sleep(0.05)
    time.sleep(3)
    delays = history()
    lost = [seq for seq in sent if seq not in delays]
    over = sum(1 for seq in sent if delays.get(seq, 0) > TARGET_MS)
    k_max = math.floor((1 - GAMMA) * N)    # критерій (2)
    print(f"n={N} втрачено={len(lost)} понад {TARGET_MS} мс: {over}, "
          f"допустимо {k_max}")
    assert not lost
    assert over <= k_max
