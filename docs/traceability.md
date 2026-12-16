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
| FR-07 | Валідація відліків за моделлю типу | Валідатор `connection.validator : DataValidator` | `ValidationTest` — відліки поза діапазоном не змінюють стан і потрапляють у журнал | ЛР 2 |
| FR-08 | Ролі доступу | Наскрізні служби `security : SecurityServices` (політики Ditto, OIDC) | `AccessControlTest` — студент не бачить чужих друків, анонім отримує 401 | ЛР 3 |
| NFR-01 | Синхронізація ≤ 250 мс, p95 | З’єднання Ditto `connection : DittoConnection` (маршрут edge → broker → Ditto) | `SyncLatencyTest` — tAPI − tдж, вибірка 30 хв | ЛР 2 |
| NFR-02 | Наскрізна затримка ≤ 500 мс, p95 | Вебподання `web : WebView` (маршрут «датчик — подання») | `EndToEndLatencyTest` — порівняльний прогін Г-01 (опитування й push) | ЛР 4 |
| NFR-03 | 1 → 10 принтерів: p95 синхронізації + ≤ 30 % | Брокер `broker : MqttBroker` (масштабування тем і споживачів) | `LoadTest` — навантажувальний прогін із 10 емуляторами | ЛР 2 |
| NFR-04 | ≤ 1 ГБ на принтер на рік | InfluxDB `tsdb : TimeSeriesStore` | `StorageSizeTest` — розмір бази через 7 діб, екстраполяція | ЛР 2 |
| NFR-05 | ε ≤ 0,1 %, обрив 10 хв без втрат | Edge-агент `edge : EdgeGateway` (буфер SQLite, QoS 1) | `OutageTest` — розрив мережі на 10 хв, підрахунок seq | ЛР 2 |
| NFR-06 | TLS 1.2+, 0 анонімних з’єднань | Наскрізні служби `security : SecurityServices` | `SecurityScanTest` — nmap, спроба анонімного підключення до брокера та API | ЛР 3 |

## Покриття

Загальна кількість вимог |R| = 14 (8 FR + 6 NFR). Кожна вимога пов’язана щонайменше з одним
блоком моделі, тож |Rт| = 14. Для кожної визначено перевірку, тож |Rв| = 14.

- Cт = |Rт| / |R| · 100 % = 14 / 14 · 100 % = **100 %** (формула 5)
- Cв = |Rв| / |R| · 100 % = 14 / 14 · 100 % = **100 %** (формула 6), умова Cв ≤ Cт виконується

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
FR-07   lab.platform.connection.validator     ValidationTest
FR-08   lab.platform.security                 AccessControlTest
NFR-01  lab.platform.connection               SyncLatencyTest
NFR-02  lab.platform.web                      EndToEndLatencyTest
NFR-03  lab.platform.broker                   LoadTest
NFR-04  lab.platform.tsdb                     StorageSizeTest
NFR-05  lab.platform.edge                     OutageTest
NFR-06  lab.platform.security                 SecurityScanTest

|R| = 14; |Rт| = 14; |Rв| = 14
Cт = 14/14 · 100 % = 100 %
Cв = 14/14 · 100 % = 100 %
Ідентифікатори збігаються з requirements.md: так
```
