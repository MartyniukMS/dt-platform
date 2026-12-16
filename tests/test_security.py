"""Системні перевірки безпеки (NFR-06, NFR-08, FR-08): порти й анонімний доступ.

Потребують запущеної платформи. Запуск: pytest tests/test_security.py -v
Перевірки вимог, які в навчальній конфігурації свідомо не виконано, позначено
xfail(strict=True): тест «пройде», лише поки розрив є; щойно його усунуть,
strict-позначка змусить переглянути план (docs/vv-plan.md).
"""
import socket
import time

import paho.mqtt.client as mqtt
import pytest
import requests
from secure import BROKER, CERTS, PORT

THING = "org.pzks:printer-1"


def test_plain_mqtt_port_closed():            # NFR-06: немає слухача без TLS
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", 1883), timeout=3).close()


def test_broker_rejects_client_without_certificate():   # NFR-08, атака 1
    anon = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    anon.tls_set(ca_certs=str(CERTS / "ca.crt"))
    try:
        anon.connect(BROKER, PORT)
        anon.loop_start()
        time.sleep(2)
        assert not anon.is_connected()
    except OSError:
        pass                                   # з’єднання розірвано під час рукостискання
    finally:
        anon.loop_stop()


def test_ditto_api_requires_authentication():  # NFR-06, FR-08: шлюз Ditto
    r = requests.get(f"http://127.0.0.1:8080/api/2/things/{THING}", timeout=10)
    assert r.status_code == 401


@pytest.mark.xfail(strict=True, reason="FR-08: подання web (8090) читається анонімно")
def test_view_requires_authentication():
    r = requests.get(f"http://127.0.0.1:8090/api/2/things/{THING}", timeout=10)
    assert r.status_code == 401


@pytest.mark.xfail(strict=True, reason="NFR-06: HTTP-канали 8080, 8090, 8086 без TLS")
def test_http_channels_use_tls():
    for port in (8080, 8090, 8086):
        requests.get(f"https://127.0.0.1:{port}/", timeout=5, verify=False)
