"""Моделювання атак на канал телеметрії printer-1.

Запуск з кореня репозиторію: python security/attack.py
Перевіряльник має працювати. Після кожної атаки сценарій виводить стан
двійника: температура хотенда 285 °C (тепловий розгін, у межах діапазону
моделі 0…300 °C, тож Ditto її прийняв би) у ньому з’явитися не повинна.
"""
import json
import sys
import time
from pathlib import Path

import paho.mqtt.client as mqtt
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "emulator"))
from secure import BROKER, CERTS, PORT, connect, first_seq, load_key, sign  # noqa: E402

TOPIC = "pzks/printer-1/telemetry"
TWIN = "http://localhost:8090/api/2/things/org.pzks:printer-1/features"
FORGED = 285.0   # температура хотенда, яку намагається нав’язати порушник, °C


def message(seq, hotend):
    return {"seq": seq, "ts": int(time.time() * 1000),
            "th": hotend, "tb": 60.0, "tc": 34.0, "rh": 37.0,
            "x": 120.0, "y": 100.0, "z": 5.0, "v": 80.0, "vib": 2.4,
            "fr": 3.1, "fil": 1, "pw": 165.0, "st": 3, "ly": 24, "pr": 20.0}


def send(client, msg, title):
    client.publish(TOPIC, json.dumps(msg), qos=1).wait_for_publish(5)
    time.sleep(1)
    features = requests.get(TWIN, timeout=10).json()
    hotend = features["thermal"]["properties"]["hotend"]
    number = features["sync"]["properties"]["seq"]
    print(f"{title}: хотенд у двійнику {hotend} °C, seq {number}", flush=True)


seq, key = first_seq(), load_key("printer-1")

# 1. Клієнт без сертифіката: брокер розриває з’єднання
anon = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
anon.tls_set(ca_certs=str(CERTS / "ca.crt"))
try:
    anon.connect(BROKER, PORT)
    anon.loop_start()
    time.sleep(2)
    print("1. Без сертифіката: підключено =", anon.is_connected(), flush=True)
    anon.loop_stop()
except OSError as error:
    print("1. Без сертифіката: відмова —", error, flush=True)

# 2. Інший пристрій (printer-2) пише в чужий топік: забороняє файл прав
other = connect("printer-2")
send(other, message(seq + 1, FORGED), "2. Чужий сертифікат")

# 3. Справжнє повідомлення printer-1 (у моделі атаки — перехоплене раніше)
device = connect("printer-1")
genuine = sign(key, TOPIC, message(seq + 2, 210.0))
send(device, genuine, "3. Справжнє повідомлення")

# 4. Підміна: температуру змінено, тег лишився від справжнього повідомлення
send(device, {**genuine, "seq": seq + 3, "th": FORGED}, "4. Підміна температури")

# 5. Повторне відтворення справжнього повідомлення
send(device, genuine, "5. Повторне відтворення")

# 6. Відтворення через 6 с з новим номером, але старою міткою часу:
#    тег справжній (порушник має ключ лише в моделі «викрадений ключ» —
#    тут повідомлення підписано заново, щоб перевірити саме умову часу)
time.sleep(6)
stale = sign(key, TOPIC, {**message(seq + 4, FORGED), "ts": genuine["ts"]})
send(device, stale, "6. Застаріла мітка часу")

for c in (other, device):
    c.loop_stop()
    c.disconnect()
