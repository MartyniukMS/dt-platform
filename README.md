# Платформа цифрового двійника лабораторного 3D-принтера

Комплексна робота з дисципліни «Архітектури імерсивних систем та платформ цифрових двійників»
(ЛР 1–4): архітектурний опис і модель системи (ЛР 1), розгорнута платформа з каналом
телеметрії та історією (ЛР 2), 3D-подання і спільна сцена (ЛР 3), захищений канал,
верифікація, експеримент, оцінка ресурсів і дорожня карта (ЛР 4). Підсумок —
`docs/summary.md`; розгортання з нуля — розділ «Відтворення з нуля» наприкінці.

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
├── model/        # SysML v2: model.sysml, model.ipynb, check_traceability.py; export/ — діаграми
├── docs/         # звіти ЛР 1–4, adr/ (0001–0005), diagrams/
├── platform/     # docker-compose, Mosquitto (mTLS, ACL), з’єднання й відображення Ditto, nginx, Grafana
├── twin/         # модель типу (WoT TM), політика, примірник, онтологія
├── emulator/     # емулятор принтера, secure.py — mTLS і тег HMAC
├── security/     # pki.sh, verifier.py, attack.py
├── sync/         # історик, сховище, перевірка узгодженості
├── load/         # Locust, multi_twin
├── scene/        # 3D-сцена three.js, моделі, інструменти
├── session/      # сервер сеансу WebSocket, бот
├── ui/           # вебподання ЛР 2
├── tests/        # pytest: модульні, інтеграційні, безпеки; outage.py
├── experiment/   # експеримент Г-01
└── results/      # виміряні результати
```

## Ключові результати

| Показник | Значення |
|---|---|
| Добовий обсяг телеметрії | V = 86 400 · 393,8 ≈ 34,0 МБ |
| Покриття ISO 23247 | C = 8/9 ≈ 89 % (не закрито: DCE «керування пристроями» — свідоме обмеження цифрової тіні) |
| Синхронізація (NFR-01) | 200 мс ≤ 250 мс |
| Наскрізна затримка (NFR-02) | 450 мс середня, ≈ 630 мс p95 > 500 мс → гіпотеза Г-01 |
| Гіпотеза Г-01 | push через WebSocket Ditto: 450 → 260 мс (−42 %) |
| Трасовність | Cт = Cв = 100 % (16 вимог після ЛР 4) |

## ЛР 2: платформа цифрового двійника

Стенд: Eclipse Ditto 3.9.7, Mosquitto 2, InfluxDB 2, Grafana, nginx (`web`, порт 8090).

```
git clone --branch 3.9.7 --depth 1 https://github.com/eclipse-ditto/ditto.git platform/ditto
cd platform && docker compose up -d && cd ..
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # Windows
```

| Крок | Команда | Результат |
|---|---|---|
| Двійник | створення політики й примірника з `twin/` (див. `docs/information-model.md`) | `org.pzks:printer-1`, 6 функціональних блоків за WoT TM |
| Онтологія | `python twin/check_ontology.py` | HermiT: узгоджена, виведено `partOf` |
| Канал | `python platform/connection.py`, `python emulator/emulator.py --rate 1` | з’єднання `mqtt-telemetry`, стан у Ditto, подання http://localhost:8090/ui/ |
| Історія | `python sync/historian.py` (окремий термінал), `python sync/storage.py setup` | InfluxDB `twin` (7 діб) і `twin_1m` (12 міс.), дашборд Grafana http://localhost:3000 |
| Узгодженість | `python emulator/emulator.py --rate 10 --count 300`, `python sync/consistency.py` | 300/300, p95 = 19 мс |
| Навантаження | `locust -f load/locustfile.py --headless --csv results/locust --html results/locust.html`, `python load/analyze.py` | «коліно» ≈ 220…240 повідомлень/с на двійник |
| Масштабованість | `python load/multi_twin.py --twins 10` | 1 → 10 принтерів: p95 −8 % |
| Обсяг | `python sync/storage.py fill --days 7`, `python sync/storage.py measure` | ≈ 319 МБ на принтер ≤ 1 ГБ |

Звіти занять: `docs/platform.md`, `docs/information-model.md`, `docs/telemetry.md`,
`docs/sync.md`; рішення — `docs/adr/0004-vybir-platformy.md`; результати — `results/`.

## ЛР 3: 3D-подання і спільна сцена

Сцена three.js з LOD і 3D Tiles (`scene/`), бюджет продуктивності, сервер сеансу на WebSocket
(`session/`). Сцена: http://localhost:8090/scene/ (`?name=…` — учасник спільного сеансу).
Звіти — `docs/scene.md`, `docs/performance.md`, `docs/multiuser.md`, `docs/adr/0005-*.md`.

## ЛР 4: захист, верифікація, ресурси

| Що | Де |
|---|---|
| Модель загроз (DFD, STRIDE, зони, атаки, залишкові ризики) | `docs/threat-model.md` |
| Центр сертифікації, ACL, перевіряльник, атаки | `security/pki.sh`, `platform/acl`, `security/verifier.py`, `security/attack.py` |
| План V&V і результати тестів | `docs/vv-plan.md`, `tests/`, `results/tests.xml` |
| Експеримент Г-01 (опитування проти push) | `docs/experiment.md`, `experiment/`, `results/experiment.*` |
| Ресурси, TCO, ризики | `docs/resources.md` |
| Дорожня карта, TRL, кінець підтримки залежностей | `docs/roadmap.md` |
| Підсумок і план доповіді | `docs/summary.md` |

## Відтворення з нуля

Перевірено на Windows 10 + Git Bash, Docker Desktop 28, Python 3.12, Node.js 22, OpenSSL 3.
Команди виконуються з кореня репозиторію в Git Bash. У Linux замість `.venv/Scripts/` пишіть
`.venv/bin/`. Закриті ключі, ключі HMAC і `emulator/seq.txt` у репозиторії немає: їх
створюють кроки 2 і 9.

```sh
# 1. Код і Eclipse Ditto (конфігурація розгортання береться з репозиторію Ditto)
git clone <url-репозиторію> dt-platform && cd dt-platform
git clone --branch 3.9.7 --depth 1 https://github.com/eclipse-ditto/ditto.git platform/ditto

# 2. Сертифікати (CA, брокер, printer-1..10, verifier, ditto) і ключі HMAC
sh security/pki.sh

# 3. Python-оточення і модульні тести (стенд не потрібен)
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt
.venv/Scripts/python -m pytest tests/test_unit.py          # 13 passed

# 4. Залежності сцени й сервера сеансу, тайли сцени
(cd scene && npm ci && node tools/make-tiles.mjs)
(cd session && npm ci)

# 5. Стенд (Ditto ≈ 2 хв до готовності; --profile session — сервер сеансу ЛР 3)
(cd platform && docker compose --profile session up -d)

# 6. Двійник: політика й примірник
API=http://127.0.0.1:8080/api/2
curl -u ditto:ditto -X PUT -H "Content-Type: application/json" --data @twin/policy.json $API/policies/org.pzks:printer-1
curl -u ditto:ditto -X PUT -H "Content-Type: application/json" --data @twin/printer-1.json $API/things/org.pzks:printer-1

# 7. З’єднання Ditto з брокером (mTLS) і сховище історії
.venv/Scripts/python platform/connection.py                # «Стан з’єднання: open»
.venv/Scripts/python sync/storage.py setup

# 8. Перевіряльник і історик — у двох окремих терміналах
.venv/Scripts/python security/verifier.py
.venv/Scripts/python sync/historian.py

# 9. Дані й перевірки
.venv/Scripts/python emulator/emulator.py --rate 10 --count 300
.venv/Scripts/python sync/consistency.py                   # 300/300, p95 ≈ 20–30 мс
.venv/Scripts/python security/attack.py                    # 6 атак, двійник не змінено
.venv/Scripts/python -m pytest -v -rP                       # 21 passed, 2 xfailed

# 10. Експеримент Г-01 (≈ 11 хв) і аналіз
.venv/Scripts/python experiment/run.py
.venv/Scripts/python experiment/analyze.py
```

**Перевірка відтворюваності (16.12.2026).** Кроки 1–9 виконано на свіжому клоні в
окремому каталозі, з новими сертифікатами й порожнім стенд-сховищем. Результат: 13
модульних тестів пройдено; «Стан з’єднання: open»; узгодженість 300/300, 0 утрат, p95 41 мс;
атаки 1–6 не змінили двійник; повний pytest — 21 passed, 2 xfailed за 39 с; сцена й тайли
віддаються (HTTP 200).

Подання: http://localhost:8090/ui/ (вебподання), http://localhost:8090/scene/ (3D-сцена),
http://localhost:3000 (Grafana). Системні перевірки, що тривають довше або зупиняють
складники: `python tests/outage.py` (зупиняє брокер на 60 с), `python load/multi_twin.py
--twins 10 --seconds 60`, `node scene/tools/view-check.cjs 25` (потрібен Puppeteer,
шлях — у змінній `PUP`). Подробиці й очікувані результати — `docs/vv-plan.md`.
