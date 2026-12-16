"""Аналіз експерименту Г-01: інтервали, критерій Велча, розмір ефекту.

Запуск з кореня репозиторію: python experiment/analyze.py
Вхід: results/experiment.csv. Вихід: results/experiment.md.
"""
import csv
import math
import statistics

MIN_EFFECT = 0.30   # поріг практичної значущості з гіпотези Г-01 (ЛР 1): 30 %
P95_TARGET = 500    # NFR-02: p95 наскрізної затримки, мс — друга умова Г-01
# Квантилі t(0,975; ν) розподілу Стьюдента для ν = 1…30
T975 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262,
        2.228, 2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101,
        2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052,
        2.048, 2.045, 2.042]


def t975(nu):   # ν заокруглюємо вниз: інтервал виходить не вужчим
    return T975[min(30, max(1, math.floor(nu))) - 1]


runs = {"A": [], "B": []}
p95 = {"A": [], "B": []}
shown = {"A": [], "B": []}
with open("results/experiment.csv", newline="") as f:
    for row in csv.DictReader(f):
        runs[row["variant"]].append(float(row["median_ms"]))
        p95[row["variant"]].append(float(row["p95_ms"]))
        shown[row["variant"]].append(float(row["shown_pct"]))

lines = ["| Варіант | n | Середнє, мс | s, мс | Інтервал 95 %, мс | p95 найбільший, мс | Показано станів, % |",
         "|---|---|---|---|---|---|---|"]
stat = {}
for name, x in runs.items():
    n, mean, s = len(x), statistics.mean(x), statistics.stdev(x)
    half = t975(n - 1) * s / math.sqrt(n)              # (3)
    stat[name] = (n, mean, s)
    lines.append(f"| {name} | {n} | {mean:.1f} | {s:.2f} | "
                 f"{mean - half:.1f} … {mean + half:.1f} | {max(p95[name]):.1f} | "
                 f"{statistics.mean(shown[name]):.1f} |")

(na, ma, sa), (nb, mb, sb) = stat["A"], stat["B"]
va, vb = sa ** 2 / na, sb ** 2 / nb
diff = ma - mb
t = diff / math.sqrt(va + vb)                          # (4)
nu = (va + vb) ** 2 / (va ** 2 / (na - 1) + vb ** 2 / (nb - 1))
half = t975(nu) * math.sqrt(va + vb)
pooled = math.sqrt(((na - 1) * sa ** 2 + (nb - 1) * sb ** 2) / (na + nb - 2))
d = diff / pooled                                      # (5)
low = (diff - half) / ma           # нижня межа відносного зменшення
rejected = abs(t) > t975(nu)
verdict = "досягнуто" if rejected and low >= MIN_EFFECT else "не досягнуто"
p95_ok = max(p95["B"]) <= P95_TARGET
lines += [
    "",
    f"- Різниця A − B: {diff:.1f} мс, інтервал 95 %: "
    f"{diff - half:.1f} … {diff + half:.1f} мс",
    f"- Велч: t = {t:.2f}, ν = {nu:.1f}, критичне значення "
    f"{t975(nu):.3f} — H0 {'відхилено' if rejected else 'не відхилено'}",
    f"- Розмір ефекту d = {d:.2f}",
    f"- Зменшення: {diff / ma:.0%}, нижня межа {low:.0%}; "
    f"поріг {MIN_EFFECT:.0%} {verdict}",
    f"- p95 варіанта B у кожному прогоні ≤ {P95_TARGET} мс (NFR-02): "
    f"{'так' if p95_ok else 'ні'} (найбільший {max(p95['B']):.1f} мс)",
]
print("\n".join(lines))
with open("results/experiment.md", "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
