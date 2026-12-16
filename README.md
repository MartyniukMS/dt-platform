# Платформа цифрового двійника лабораторного 3D-принтера

Комплексна робота з дисципліни «Архітектури імерсивних систем та платформ цифрових двійників»
(ЛР 1–4). Цей репозиторій містить ЛР 1 — архітектурний опис і модель системи.

## Об’єкт

Лабораторний 3D-принтер FDM (Klipper + Moonraker на Raspberry Pi 4) з додатковими датчиками:
акселерометр ADXL345, датчик руху й наявності філаменту, SHT31 у камері, розумна розетка.
Платформа — **цифрова тінь**: дані надходять від принтера автоматично, а керування лишається
за лаборантом. Реєстр має 10 сигналів, ≈ 34 МБ телеметрії на добу. Стек: Eclipse Mosquitto,
Eclipse Ditto, InfluxDB, Grafana, вебподання three.js.

## Мова моделі

Модель побудовано мовою **SysML v2** (текстова нотація) для середовища **SysML v2 Pilot
Implementation**.

| Файл | Що містить |
|---|---|
| `model/model.sysml` | Повна модель: порти, блоки (part def) і їхні зв’язки, стани принтера, дія `ProcessSample`, вимоги FR/NFR за доменами ISO 23247, `satisfy`, `verify` |
| `model/model.ipynb` | Блокнот JupyterLab (ядро SysML) з моделлю та командами `%viz` |
| `model/check_traceability.py` | Перевірка ідентифікаторів вимог і покриття Cт, Cв |
| `model/export/model.html` | Виконаний блокнот Pilot, експортований у HTML (модель + діаграми `%viz`) |
| `model/export/pilot-*.svg` | Діаграми, згенеровані SysML v2 Pilot 0.64.0: `pilot-tree-structure` (BDD), `pilot-interconnection` (IBD), `pilot-states`, `pilot-action`, `pilot-requirements` |
| `model/export/*.svg` (інші) | Ті самі подання, відтворені в Mermaid для звіту |

## Як переглянути

1. **Документацію** — Markdown-файли в `docs/` (GitHub/VS Code показують таблиці), діаграми
   подань — `docs/diagrams/*.svg`.
2. **Модель у Pilot** — SysML v2 Pilot 0.64.0 (реліз 2026-10), Java 21+, conda-середовище
   `sysml`: `conda activate sysml`, потім `jupyter lab`, відкрийте `model/model.ipynb` і
   виконайте всі комірки. Модель компілюється без помилок. Діаграми генеруються командами
   `%viz --view=tree|interconnection|state|action`. Експорт —
   *File → Save and Export Notebook As → HTML* у `model/export/model.html`.
3. **Без Pilot** — відкрийте `model/export/model.html` або SVG у `model/export/`. Mermaid-копії
   перегенерувати:
   `cd model/export && for f in *.mmd; do npx -y @mermaid-js/mermaid-cli -i $f -o ${f%.mmd}.svg; done`
4. **Розрахунки** — `python docs/latency.py` (затримка й гіпотеза Г-01),
   `python model/check_traceability.py` (Cт = Cв = 100 %).

## Структура

```
dt-platform/
├── README.md
├── model/                 # SysML v2: model.sysml, model.ipynb, check_traceability.py
│   └── export/            # діаграми моделі (SVG)
└── docs/
    ├── requirements.md    # об’єкт, класифікація, сторони, реєстр сигналів, FR, NFR, подання
    ├── sources.md         # 6 наукових джерел (2021–2023) + порівняльна таблиця
    ├── iso23247-mapping.md# категорії OME, відповідність, покриття C = 89 %
    ├── latency.md         # ділянки, L = 450 мс, p95, гіпотеза Г-01
    ├── latency.py
    ├── traceability.md    # матриця, Cт = Cв = 100 %
    ├── adr/               # 0001 сховище, 0002 транспорт і платформа, 0003 периферія
    └── diagrams/          # context, components, deployment, dataflow (.mmd + .svg)
```

## Ключові результати

| Показник | Значення |
|---|---|
| Добовий обсяг телеметрії | V = 86 400 · 393,8 ≈ 34,0 МБ |
| Покриття ISO 23247 | C = 8/9 ≈ 89 % (не закрито: DCE «керування пристроями» — свідоме обмеження цифрової тіні) |
| Синхронізація (NFR-01) | 200 мс ≤ 250 мс |
| Наскрізна затримка (NFR-02) | 450 мс середня, ≈ 630 мс p95 > 500 мс → гіпотеза Г-01 |
| Гіпотеза Г-01 | push через WebSocket Ditto: 450 → 260 мс (−42 %) |
| Трасовність | Cт = Cв = 100 % (14 вимог) |
