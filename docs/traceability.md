# Матриця трасовності

Джерело зв’язків — модель `model/model.sysml`: пакети `Satisfaction` (`satisfy … by …`) і
`Verification` (`verification def … { objective { verify … } }`). Матрицю автоматично перевіряє
`python model/check_traceability.py`.

| Вимога | Зміст (скорочено) | Елемент архітектури (satisfy) | Перевірка (verify) | Де виконується |
|---|---|---|---|---|
| FR-01 | Приймання телеметрії S01–S10 з tдж і seq | Edge-агент `edge : EdgeGateway` | `TelemetryContractTest` — контрактний тест схеми повідомлень MQTT за моделлю типу | ЛР 2 |
| FR-02 | Повідомлений стан, мітка часу, ревізія | Служба двійників Ditto `twin : TwinService` | `StateRevisionTest` — запис відліку, перевірка значення й ревізії + 1 через API | ЛР 2 |
| FR-03 | Історія за рівнями гарячий / теплий / холодний | InfluxDB `tsdb : TimeSeriesStore` | `RetentionTest` — перевірка політик bucket і задачі агрегації | ЛР 2 |
| FR-04 | 3D-сцена, стан, прогрес, давність даних | Вебподання `web : WebView` | `ViewAcceptanceTest` — приймальний сценарій лаборанта, зупинка емулятора → показ давності > 2 с | ЛР 4 |
| FR-05 | Виявлення збоїв і сповіщення | Служба аналітики `analytics : AnalyticsService` | `FaultInjectionTest` — інжекція в емулятор: тепловий розгін, зупинка подачі, кінець філаменту, вібрація | ЛР 3 |
| FR-06 | Звіт друку, передача в журнал | Служба аналітики `analytics : AnalyticsService` | `ReportFormatTest` — перевірка полів і формату звіту, порівняння енергії з показами розетки | ЛР 4 |
| FR-07 | Валідація відліків за моделлю типу | Валідатор `dittoConn.validator : DataValidator` | `ValidationTest` — відліки поза діапазоном не змінюють стан і потрапляють у журнал | ЛР 2 |
| FR-08 | Ролі доступу | Наскрізні служби `security : SecurityServices` (політики Ditto, OIDC) | `AccessControlTest` — студент не бачить чужих друків, анонім отримує 401 | ЛР 3 |
| NFR-01 | Синхронізація ≤ 250 мс, p95 | З’єднання Ditto `dittoConn : DittoConnection` (маршрут edge → broker → Ditto) | `SyncLatencyTest` — tAPI − tдж, вибірка 30 хв | ЛР 2 |
| NFR-02 | Наскрізна затримка ≤ 500 мс, p95 | Вебподання `web : WebView` (маршрут «датчик — подання») | `EndToEndLatencyTest` — порівняльний прогін Г-01 (опитування й push) | ЛР 4 |
| NFR-03 | 1 → 10 принтерів: p95 синхронізації + ≤ 30 % | Брокер `broker : MqttBroker` (масштабування тем і споживачів) | `LoadTest` — навантажувальний прогін із 10 емуляторами | ЛР 2 |
| NFR-04 | ≤ 1 ГБ на принтер на рік | InfluxDB `tsdb : TimeSeriesStore` | `StorageSizeTest` — розмір бази через 7 діб, екстраполяція | ЛР 2 |
| NFR-05 | ε ≤ 0,1 %, обрив 10 хв без втрат | Edge-агент `edge : EdgeGateway` (буфер SQLite, QoS 1) | `OutageTest` — розрив мережі на 10 хв, підрахунок seq | ЛР 2 |
| NFR-06 | TLS 1.2+, 0 анонімних з’єднань | Наскрізні служби `security : SecurityServices` | `SecurityScanTest` — nmap, спроба анонімного підключення до брокера та API | ЛР 3 |
| NFR-07 | Цілісність: тег HMAC, номер, час | Наскрізні служби `security : SecurityServices` (перевіряльник `security/verifier.py`) | `IntegrityTest` — модульні тести умови прийому, тест підробки, атаки 4–6 | ЛР 4 |
| NFR-08 | Автентифікація пристроїв, права на топіки | Брокер `broker : MqttBroker` (mTLS, `platform/acl`) | `DeviceAuthTest` — атаки 1–2, журнал брокера | ЛР 4 |

## Результати перевірок ЛР 2

Для вимог, перевірку яких заплановано в ЛР 2, нижче наведено виміряний результат. Подробиці —
у `docs/information-model.md`, `docs/telemetry.md`, `docs/sync.md` і `results/`.

| Вимога | Перевірка | Результат ЛР 2 | Статус |
|---|---|---|---|
| FR-01 | `TelemetryContractTest` | Схема повідомлення з 17 полями (S01–S10, `seq`, `ts`) описана в `telemetry.md`. З’єднання Ditto приймає `pzks/+/telemetry`: 300 з 300 відліків дійшли до двійника без розбіжностей значень (`results/consistency.md`) | виконано |
| FR-02 | `StateRevisionTest` | Стан двійника — 6 функціональних блоків; `sync.ts`, `sync.seq` і ревізія оновлюються з кожним відліком. Кінцевий стан = останній відлік; пропущених ревізій 0 у всіх прогонах (понад 100 000 оновлень) | виконано |
| FR-03 | `RetentionTest` | Гарячий рівень: кошик `twin` зі строком 7 діб. Теплий: кошик `twin_1m` (365 діб) і задача `twin-1m`, що щохвилини пише mean/min/max 14 полів; роботу перевірено на живих даних. Холодний архів друків не реалізовано (переходить до ЛР 4) | частково |
| FR-07 | `ValidationTest` | Ditto перевіряє кожну зміну за WoT TM: 6 невалідних змін відхилено з 400 (`information-model.md`). Навмисна помилка відображення: 197 з 300 оновлень відхилено моделлю, відмови видно в метриках з’єднання. Окремого журналу якості даних немає — є лише лічильники й логи з’єднання Ditto | частково |
| NFR-01 | `SyncLatencyTest` | Lс = tAPI − tдж: p50 = 14 мс, p95 = 19 мс на 10 Гц (ціль ≤ 250 мс). Ціль виконується до ≈ 220 повідомлень/с на двійник. Вибірка — 300 відліків, а не 30 хв | виконано |
| NFR-03 | `LoadTest` | 1 → 10 принтерів по 1 Гц: p95 12 → 11 мс (−8 %, ціль ≤ +30 %). 300 повідомлень/с на 10 двійників: p95 = 19 мс, втрат 0 | виконано |
| NFR-04 | `StorageSizeTest` | Прискорений прогін 7 діб × 1 Гц: гарячий рівень 46,1 МБ, теплий — 208,6 МБ на рік (екстраполяція з 7 діб), сталий індекс 64,3 МБ. Разом ≈ 319 МБ ≤ 1 ГБ | виконано |
| NFR-05 | `OutageTest` | ε = 0 на всіх ступенях до 220 повідомлень/с (понад 60 000 повідомлень). За перевантаження (≥ 260/с) ε до 40 % — втрати в черзі брокера. Обрив зв’язку на 10 хв не перевірявся: емулятор не має буфера SQLite edge-агента (перенесено до ЛР 4) | частково |

## Результат останнього прогону (ЛР 4)

Колонка «Результат» замикає цифрову нитку: вимога → блок моделі → перевірка → **результат**.
Дата всіх прогонів — 16.12.2026. Ревізія — `f093805` з файлами сесії 2 у робочому дереві;
вони ввійшли до комміту «ЛР4: верифікація, тести й експеримент». Подробиці —
`docs/vv-plan.md`.

| Вимога | Перевірка (реалізація) | Результат | Дата | Ревізія |
|---|---|---|---|---|
| FR-01 | `test_genuine_message_reaches_twin_and_history`, `test_mapping_to_twin_model` | пройдено | 16.12.2026 | f093805+ |
| FR-02 | `test_genuine_message_reaches_twin_and_history`, `test_duplicate_is_applied_once` | пройдено | 16.12.2026 | f093805+ |
| FR-03 | огляд кошиків і задачі `twin-1m` (ЛР 2) | **не пройдено**: немає холодного архіву | 16.12.2026 | f093805+ |
| FR-04 | `scene/tools/view-check.cjs` → `results/view-check.json` | пройдено: «застаріло» через 1,4 с після зупинки потоку | 16.12.2026 | f093805+ |
| FR-05 | `FaultInjectionTest` | лише заплановано: немає служби аналітики | — | — |
| FR-06 | `ReportFormatTest` | лише заплановано: немає служби аналітики | — | — |
| FR-07 | `test_out_of_range_rejected_by_model` | **не пройдено**: відхилення є, журналу якості немає | 16.12.2026 | f093805+ |
| FR-08 | `test_ditto_api_requires_authentication`, `test_view_requires_authentication` | **не пройдено**: 8080 → 401, але 8090 → 200 (xfail) | 16.12.2026 | f093805+ |
| NFR-01 | `test_sync_latency_nfr01` | пройдено: 0 з 300 понад 250 мс (допустимо 15), втрат 0 | 16.12.2026 | f093805+ |
| NFR-02 | експеримент Г-01 | пройдено: p95 «Ditto → подання» ≤ 17,1 мс | 16.12.2026 | f093805+ |
| NFR-03 | `load/multi_twin.py` → `results/multi_twin_lr4.md` | пройдено: p95 +8 % (≤ 30 %) | 16.12.2026 | f093805+ |
| NFR-04 | прискорений прогін 7 діб (ЛР 2) | пройдено: 319 МБ на рік | ЛР 2 | — |
| NFR-05 | `tests/outage.py` → `results/outage.md` | **не пройдено**: розрив 60 с, втрачено 86 з 120 | 16.12.2026 | f093805+ |
| NFR-06 | `test_plain_mqtt_port_closed`, `test_http_channels_use_tls` | **не пройдено**: MQTT — mTLS, HTTP без TLS (xfail) | 16.12.2026 | f093805+ |
| NFR-07 | `test_unit.py` (умова прийому), `test_forged_message_does_not_change_twin`, атаки 4–6 | пройдено: 0 прийнятих підробок | 16.12.2026 | f093805+ |
| NFR-08 | `test_broker_rejects_client_without_certificate`, атаки 1–2 | пройдено | 16.12.2026 | f093805+ |

Пройдено 9, не пройдено 5, лише заплановано 2; Cв = 16 / 16 = 100 %.

## Покриття

Загальна кількість вимог |R| = 16 (8 FR + 8 NFR, з ЛР 4 додано NFR-07 і NFR-08). Кожна вимога
пов’язана щонайменше з одним блоком моделі, тож |Rт| = 16. Для кожної визначено перевірку, тож |Rв| = 16.

- Cт = |Rт| / |R| · 100 % = 16 / 16 · 100 % = **100 %** (формула 5)
- Cв = |Rв| / |R| · 100 % = 16 / 16 · 100 % = **100 %** (формула 6), умова Cв ≤ Cт виконується

Покриття вимог показує, чи все обіцяне має втілення й перевірку. Покриття еталонної моделі
(C = 89 %, iso23247-mapping.md) показує інше: чи не забуто цілого класу функцій. Ланцюг
«зацікавлена сторона → вимога → блок моделі → перевірка → результат вимірювання в ЛР 2–4» і
є цифровою ниткою платформи.

Вивід перевірки:

```
$ python model/check_traceability.py
Вимога  satisfy by                            verify
FR-01   lab.platform.edge                     TelemetryContractTest
FR-02   lab.platform.twin                     StateRevisionTest
FR-03   lab.platform.tsdb                     RetentionTest
FR-04   lab.platform.web                      ViewAcceptanceTest
FR-05   lab.platform.analytics                FaultInjectionTest
FR-06   lab.platform.analytics                ReportFormatTest
FR-07   lab.platform.dittoConn.validator      ValidationTest
FR-08   lab.platform.security                 AccessControlTest
NFR-01  lab.platform.dittoConn                SyncLatencyTest
NFR-02  lab.platform.web                      EndToEndLatencyTest
NFR-03  lab.platform.broker                   LoadTest
NFR-04  lab.platform.tsdb                     StorageSizeTest
NFR-05  lab.platform.edge                     OutageTest
NFR-06  lab.platform.security                 SecurityScanTest
NFR-07  lab.platform.security                 IntegrityTest
NFR-08  lab.platform.broker                   DeviceAuthTest

|R| = 16; |Rт| = 16; |Rв| = 16
Cт = 16/16 · 100 % = 100 %
Cв = 16/16 · 100 % = 100 %
Ідентифікатори збігаються з requirements.md: так
```
