"""Модель маршруту «датчик — подання» для двійника лабораторного 3D-принтера:
наскрізна затримка, частки ділянок, оцінка p95 та гіпотези Г-01."""

# Послідовні ділянки маршруту, мс (середні очікувані значення; паралельні гілки не входять)
BASE = {
    "Датчик → хост Klipper": 30,
    "Klipper → edge-агент": 50,
    "Edge-агент → брокер": 40,
    "Брокер → Ditto (стан)": 80,
    "Ditto → вебподання": 230,  # опитування API: період 400 мс → очікування 200 + запит 30
    "Рендеринг кадру": 20,
}
# Ділянки до API платформи — для NFR-01
SYNC = ["Датчик → хост Klipper", "Klipper → edge-агент",
        "Edge-агент → брокер", "Брокер → Ditto (стан)"]
TARGET_SYNC = 250  # NFR-01, мс
TARGET_E2E = 500   # NFR-02, мс

POLL_PERIOD = 400  # період опитування API вебподанням, мс
HTTP_REQUEST = 30  # тривалість запиту до API, мс

# Гіпотеза Г-01: push-сповіщення через WebSocket Ditto замість опитування API
HYPOTHESIS = {**BASE, "Ditto → вебподання": 40}


def status(value, target):
    return "виконано" if value <= target else "НЕ виконано"


def report(title, route):
    total = sum(route.values())
    sync = sum(route[name] for name in SYNC)
    print(title)
    for name, ms in route.items():
        print(f"  {name:<26}{ms:>5} мс {ms / total:>5.0%}")
    print(f"  {'Синхронізація (NFR-01)':<26}{sync:>5} мс  "
          f"ціль {TARGET_SYNC}: {status(sync, TARGET_SYNC)}")
    print(f"  {'Разом (NFR-02)':<26}{total:>5} мс  "
          f"ціль {TARGET_E2E}: {status(total, TARGET_E2E)}")
    return total


def p95_with_polling(route):
    """Оцінка p95: очікування опитування рівномірно розподілене на [0, POLL_PERIOD],
    його 95-й процентиль — 0,95·POLL_PERIOD; решту ділянок узято за середніми."""
    others = sum(ms for name, ms in route.items() if name != "Ditto → вебподання")
    return others + 0.95 * POLL_PERIOD + HTTP_REQUEST


if __name__ == "__main__":
    base = report("Базова конфігурація (опитування API)", BASE)
    print()
    hyp = report("Гіпотеза Г-01 (push через WebSocket)", HYPOTHESIS)
    print()
    worst = max(BASE, key=BASE.get)
    print(f"Найбільша частка: «{worst}» — {BASE[worst] / base:.0%}")
    p95 = p95_with_polling(BASE)
    print(f"Оцінка p95 базової конфігурації: {p95:.0f} мс "
          f"(ціль {TARGET_E2E}: {status(p95, TARGET_E2E)})")
    print(f"Очікуване зменшення наскрізної затримки: {1 - hyp / base:.0%}")
