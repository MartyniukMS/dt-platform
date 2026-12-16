"""Модульні тести: тег, умова прийому (1), відображення формату пристрою.

Працюють без мережі й без платформи: pytest tests/test_unit.py -v
"""
import json
import subprocess
from pathlib import Path

import pytest
from secure import sign
from verifier import T_MAX_MS, WINDOW, Checker

KEY, TOPIC, NOW = b"k" * 32, "pzks/printer-1/telemetry", 1_800_000_000_000
ROOT = Path(__file__).resolve().parent.parent
DEVICE = {"seq": 7, "ts": 1, "th": 210.5, "tb": 60.1, "tc": 34.0, "rh": 37.0,
          "x": 120.0, "y": 100.0, "z": 5.0, "v": 80.0, "vib": 2.4, "fr": 3.1,
          "fil": 1, "pw": 165.0, "st": 3, "ly": 24, "pr": 20.0}


def msg(seq, ts=NOW, th=210.0):
    return sign(KEY, TOPIC, {"seq": seq, "ts": ts, "th": th})


def test_genuine_message_accepted():
    assert Checker(KEY).check(TOPIC, msg(1), NOW) is None


@pytest.mark.parametrize("change", [{"th": 285.0}, {"seq": 2}, {"ts": NOW + 1},
                                    {"mac": ""}])
def test_changed_field_rejected(change):
    assert Checker(KEY).check(TOPIC, {**msg(1), **change}, NOW) == "тег"


def test_other_topic_rejected():   # повідомлення printer-1 у топіку printer-2
    assert Checker(KEY).check("pzks/printer-2/telemetry", msg(1), NOW) == "тег"


def test_window_and_duplicates():
    c = Checker(KEY)
    assert c.check(TOPIC, msg(100), NOW) is None
    assert c.check(TOPIC, msg(100), NOW) == "дублікат"
    assert c.check(TOPIC, msg(99), NOW) is None             # у межах вікна
    assert c.check(TOPIC, msg(100 - WINDOW), NOW) == "застарілий номер"


def test_stale_time_rejected():    # відтворення після перезапуску
    old = msg(5, ts=NOW - T_MAX_MS - 1)
    assert Checker(KEY).check(TOPIC, old, NOW) == "час"


def run_mapping(device, topic="pzks/printer-1/verified"):
    """Виконує platform/mapping.js у Node.js із заглушкою Ditto."""
    script = (ROOT / "platform" / "mapping.js").read_text(encoding="utf-8")
    script += f"""
var Ditto = {{ buildDittoProtocolMsg: function () {{
  return Array.prototype.slice.call(arguments); }} }};
console.log(JSON.stringify(mapToDittoProtocolMsg(
  {{ "mqtt.topic": "{topic}" }}, '{json.dumps(device)}')));"""
    out = subprocess.run(["node", "-e", script], check=True, capture_output=True,
                         text=True, encoding="utf-8").stdout
    return json.loads(out)


def test_mapping_to_twin_model():  # контракт «пристрій → модель двійника»
    out = run_mapping(DEVICE)
    assert out[1] == "printer-1" and out[6] == "/features"
    assert out[8]["thermal"]["properties"]["hotend"] == 210.5
    assert out[8]["sync"]["properties"] == {"seq": 7, "ts": 1}


@pytest.mark.parametrize("code, state", [(0, "off"), (2, "heating"), (3, "printing"),
                                         (6, "error")])
def test_mapping_codes_to_enum(code, state):   # власний тест: перелік і логічне поле
    out = run_mapping({**DEVICE, "st": code, "fil": 0})
    assert out[8]["job"]["properties"]["state"] == state
    assert out[8]["feeder"]["properties"]["filamentPresent"] is False
