"""Рівні зберігання історії (FR-03) і оцінка обсягу на один принтер (NFR-04).

Запуск з кореня репозиторію:
    python sync/storage.py setup            # bucket twin_1m (12 міс.) і задача агрегації
    python sync/storage.py fill --days 7    # прискорений прогін: 7 діб стану принтера 1 Гц
    python sync/storage.py measure          # розмір bucket на диску, екстраполяція на рік

«7 діб прогону» (метод перевірки NFR-04 з ЛР 1) замінено прискореним заповненням:
відліки емулятора з мітками часу за останні 7 діб записуються в окремий bucket
у тому самому форматі, що й в історику (sync/historian.py).
"""
import argparse
import random
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from influxdb_client import BucketRetentionRules, InfluxDBClient, TaskCreateRequest
from influxdb_client.client.write_api import SYNCHRONOUS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "sync"), str(ROOT / "emulator")]
from consistency import FIELDS  # noqa: E402  відповідність полів пристрою моделі
from emulator import HEAT_TIME, LAYER_TIME, LAYERS, sample  # noqa: E402
from historian import to_point  # noqa: E402

INFLUX = {"url": "http://localhost:8086", "token": "dt-lab-token", "org": "pzks",
          "timeout": 120_000}
DAY = 86_400
NUMERIC = ["hotend", "bed", "chamberTemp", "chamberHumidity", "x", "y", "z", "speed",
           "vibration", "flowRate", "power", "layer", "progress", "sync_ms"]
TEST_HOT, TEST_WARM = "storage_test", "storage_test_1m"


def aggregate_flux(src, dst, start):
    """Flux: похвилинні середнє, мінімум і максимум числових полів (теплий рівень)."""
    fields = ", ".join(f'"{f}"' for f in NUMERIC)
    blocks = [f'''data = from(bucket: "{src}")
  |> range(start: {start})
  |> filter(fn: (r) => r._measurement == "twin_state")
  |> filter(fn: (r) => contains(value: r._field, set: [{fields}]))''']
    for fn in ("mean", "min", "max"):
        blocks.append(f'''data
  |> aggregateWindow(every: 1m, fn: {fn}, createEmpty: false)
  |> set(key: "_measurement", value: "twin_1m")
  |> set(key: "agg", value: "{fn}")
  |> to(bucket: "{dst}")''')
    return "\n".join(blocks)


def bucket(api, org_id, name, days):
    found = api.find_bucket_by_name(name)
    if found:
        return found
    rules = BucketRetentionRules(type="expire", every_seconds=days * DAY) if days else None
    return api.create_bucket(bucket_name=name, retention_rules=rules, org_id=org_id)


def setup(client):
    org_id = client.organizations_api().find_organizations(org="pzks")[0].id
    bucket(client.buckets_api(), org_id, "twin_1m", 365)
    tasks = client.tasks_api()
    for task in tasks.find_tasks(name="twin-1m"):
        tasks.delete_task(task.id)
    flux = 'option task = {name: "twin-1m", every: 1m, offset: 5s}\n\n' + \
        aggregate_flux("twin", "twin_1m", "-task.every")
    task = tasks.create_task(task_create_request=TaskCreateRequest(
        flux=flux, org_id=org_id, status="active", description="Теплий рівень FR-03"))
    print(f"bucket twin_1m (365 діб) і задача {task.name} ({task.id}) створені")


def fill(client, days):
    org_id = client.organizations_api().find_organizations(org="pzks")[0].id
    api = client.buckets_api()
    for name in (TEST_HOT, TEST_WARM):
        old = api.find_bucket_by_name(name)
        if old:
            api.delete_bucket(old)
        bucket(api, org_id, name, 0)
    job = HEAT_TIME + LAYER_TIME * LAYERS + 60            # завдання + хвилина простою
    start = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(days=days)
    t0 = int(start.timestamp())
    writer = client.write_api(write_options=SYNCHRONOUS)
    batch = []
    for k in range(days * DAY):
        dev = sample(k % job)
        props = {}
        for key, (feature, prop, conv) in FIELDS.items():
            props.setdefault(feature, {})[prop] = conv(dev[key])
        thing = {"thingId": "org.pzks:printer-1", "_revision": k + 1,
                 "features": {**{f: {"properties": p} for f, p in props.items()},
                              "sync": {"properties": {"seq": k + 1,
                                                      "ts": (t0 + k) * 1000}}}}
        batch.append(to_point(thing, (t0 + k) * 1000 + random.gauss(15, 3)))
        if len(batch) == 10_000:
            writer.write(bucket=TEST_HOT, record=batch)
            batch = []
            print(f"\r{k + 1} / {days * DAY}", end="", flush=True)
    writer.write(bucket=TEST_HOT, record=batch)
    print("\nАгрегація в теплий рівень…")
    client.query_api().query(aggregate_flux(TEST_HOT, TEST_WARM,
                                            start.strftime("%Y-%m-%dT%H:%M:%SZ")))
    print(f"Записано {days * DAY} станів за {days} діб")


def disk_bytes(bucket_id):
    """Розмір bucket у контейнері InfluxDB, байт: (TSM, WAL, індекс серій).

    Щойно записані дані лежать у WAL без стиснення; через 10 хв без записів
    InfluxDB переносить їх у стиснені файли TSM. Файл серій (_series) і індекс
    мають сталий попередньо виділений розмір (≈ 32 МБ на bucket), що не росте з часом.
    """
    root = f"/var/lib/influxdb2/engine"
    script = (f"tsm=$(find {root}/data/{bucket_id} -name '*.tsm' -exec cat {{}} + | wc -c); "
              f"all=$(du -sb {root}/data/{bucket_id} | cut -f1); "
              f"wal=$(du -sb {root}/wal/{bucket_id} 2>/dev/null | cut -f1); "
              f"echo $tsm ${{wal:-0}} $((all - tsm))")
    cmd = ["docker", "compose", "exec", "-T", "influxdb", "sh", "-c", script]
    out = subprocess.run(cmd, cwd=ROOT / "platform", capture_output=True, text=True).stdout
    return tuple(int(v) for v in out.split())


def count(client, name, measurement):
    rows = client.query_api().query(f'''from(bucket: "{name}") |> range(start: 0)
  |> filter(fn: (r) => r._measurement == "{measurement}") |> group() |> count()''')
    return sum(r.get_value() for t in rows for r in t.records)


def measure(client):
    api = client.buckets_api()
    hot, warm = api.find_bucket_by_name(TEST_HOT), api.find_bucket_by_name(TEST_WARM)
    first = client.query_api().query(f'''from(bucket: "{TEST_HOT}") |> range(start: 0)
  |> filter(fn: (r) => r._field == "seq") |> group() |> first()''')[0].records[0]
    last = client.query_api().query(f'''from(bucket: "{TEST_HOT}") |> range(start: 0)
  |> filter(fn: (r) => r._field == "seq") |> group() |> last()''')[0].records[0]
    days = (last.get_time() - first.get_time()).total_seconds() / DAY
    (hot_tsm, hot_wal, hot_idx), (warm_tsm, warm_wal, warm_idx) = \
        disk_bytes(hot.id), disk_bytes(warm.id)
    hot_b, warm_b = hot_tsm + hot_wal, warm_tsm + warm_wal      # дані без сталого індексу
    hot_v, warm_v = count(client, TEST_HOT, "twin_state"), count(client, TEST_WARM, "twin_1m")
    warm_year = warm_b / days * 365
    total = hot_b + warm_year + hot_idx + warm_idx
    mb = 1024 ** 2

    def num(n):
        return f"{n:,}".replace(",", " ")

    print("| Рівень | Значень полів | TSM + WAL | Байт на значення | Обсяг на 1 принтер |")
    print("|---|---:|---:|---:|---:|")
    print(f"| Гарячий: 7 діб, 1 Гц | {num(hot_v)} | {hot_tsm / mb:.1f} + {hot_wal / mb:.1f} МБ "
          f"| {hot_b / hot_v:.2f} | {hot_b / mb:.1f} МБ (вікно 7 діб) |")
    print(f"| Теплий: 1 хв, mean/min/max | {num(warm_v)} | {warm_tsm / mb:.1f} + "
          f"{warm_wal / mb:.1f} МБ | {warm_b / warm_v:.2f} | {warm_year / mb:.1f} МБ (12 міс.) |")
    print(f"| Індекс серій (сталий) | — | — | — | {(hot_idx + warm_idx) / mb:.1f} МБ |")
    print(f"| **Разом** | | | | **{total / mb:.0f} МБ** "
          f"({'≤' if total <= 1024 ** 3 else '>'} 1 ГБ) |")
    print(f"\nДовжина прогону: {days:.2f} діб")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["setup", "fill", "measure"])
    ap.add_argument("--days", type=int, default=7)
    args = ap.parse_args()
    with InfluxDBClient(**INFLUX) as client:
        {"setup": setup, "fill": lambda c: fill(c, args.days), "measure": measure}[
            args.command](client)


if __name__ == "__main__":
    main()
