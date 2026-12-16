# Платформа цифрового двійника: розгортання та порівняння

## Розгортання стенда

Стенд описано файлом `platform/docker-compose.yml`. Він підключає незмінену конфігурацію
Eclipse Ditto 3.9.7 (`platform/ditto`, у репозиторій не входить) через `include`, а зміни задає
файл доповнення `platform/ditto-override.yml`. До стенда додано Eclipse Mosquitto 2, InfluxDB 2.9,
Grafana 13 і вебсервер подання `web` (nginx).

```
$ cd platform && docker compose up -d && docker compose ps
SERVICE         STATUS
connectivity    Up 26 seconds (healthy)
ditto-ui        Up 27 seconds
gateway         Up 26 seconds (healthy)
grafana         Up 26 seconds
influxdb        Up 27 seconds
mongodb         Up 27 seconds
mosquitto       Up 27 seconds
nginx           Up 26 seconds
policies        Up 27 seconds (healthy)
swagger-ui      Up 27 seconds
things          Up 26 seconds (healthy)
things-search   Up 26 seconds (healthy)
web             Up 25 seconds
$ curl http://localhost:8080/health
{"status":"UP"}
```

Працюють 13 служб, і всі п’ять служб Ditto мають позначку `healthy`. Середовище: Docker Desktop
28.1.1, Compose v2.35.1, 15,6 ГБ пам’яті для Docker. Порти відкрито лише на `127.0.0.1`.

## Перевірка API

```
$ curl -i -u ditto:ditto -X PUT -H "Content-Type: application/json" -d '{"attributes": {"purpose": "перевірка"}}' http://localhost:8080/api/2/things/org.pzks:test-1
HTTP/1.1 201 Created
Content-Type: application/json
Location: http://localhost:8080/api/2/things/org.pzks:test-1
ditto-originator: nginx:ditto
entity-revision: 1

{"thingId":"org.pzks:test-1","policyId":"org.pzks:test-1","attributes":{"purpose":"перевірка"}}


$ curl -u ditto:ditto http://localhost:8080/api/2/things/org.pzks:test-1
{"thingId":"org.pzks:test-1","policyId":"org.pzks:test-1","attributes":{"purpose":"перевірка"}}

$ curl -u ditto:ditto http://localhost:8080/api/2/policies/org.pzks:test-1
{
    "policyId": "org.pzks:test-1",
    "imports": {},
    "entries": {
        "DEFAULT": {
            "subjects": {
                "nginx:ditto": {
                    "type": "generated"
                }
            },
            "resources": {
                "thing:/": {
                    "grant": [
                        "READ",
                        "WRITE"
                    ],
                    "revoke": []
                },
                "policy:/": {
                    "grant": [
                        "READ",
                        "WRITE"
                    ],
                    "revoke": []
                },
                "message:/": {
                    "grant": [
                        "READ",
                        "WRITE"
                    ],
                    "revoke": []
                }
            },
            "importable": "implicit"
        }
    }
}
```

Двійник створено з кодом `201 Created` і ревізією 1. Політику `DEFAULT` Ditto створила
автоматично: суб’єкт `nginx:ditto` (обліковий запис nginx-шлюзу) має права READ і WRITE на
двійник, політику й повідомлення. Вебконсоль `http://localhost:8080/ui/` і опис API
`http://localhost:8080/apidoc/` відповідають кодом 200.

## Структура двійника

Об’єкт — лабораторний 3D-принтер `org.pzks:printer-1`. Джерело для кожного елемента —
ідентифікатор сигналу з реєстру ЛР 1 (`docs/requirements.md`, розд. 4) або документ.

| Елемент | Вид | Ditto | Джерело |
|---|---|---|---|
| Виробник | паспорт | `attributes/manufacturer` | паспорт принтера |
| Модель принтера | паспорт | `attributes/model` | паспорт принтера |
| Заводський номер | паспорт | `attributes/serialNo` | паспорт принтера |
| Діаметр сопла | паспорт | `attributes/nozzleDiameter` | журнал обслуговування |
| Робоча зона | паспорт | `attributes/buildVolume` | паспорт принтера |
| Лабораторія | зв’язок partOf | `attributes/laboratory` (thingId `org.pzks:lab-3d`) | реєстр обладнання кафедри |
| Температура хотенда | стан | `features/thermal/properties/hotend` | S01 |
| Температура столу | стан | `features/thermal/properties/bed` | S02 |
| Температура й вологість у камері | стан | `features/thermal/properties/chamberTemp`, `…/chamberHumidity` | S08 |
| Положення голівки X, Y, Z | стан | `features/motion/properties/x`, `y`, `z` | S03 |
| Швидкість голівки | стан | `features/motion/properties/speed` | S04 |
| Вібрація (СКЗ) | стан | `features/motion/properties/vibration` | S07 |
| Швидкість подачі філаменту | стан | `features/feeder/properties/flowRate` | S05 |
| Наявність філаменту | стан | `features/feeder/properties/filamentPresent` | S06 |
| Споживана потужність | стан | `features/power/properties/power` | S09 |
| Стан, шар і прогрес друку | стан | `features/job/properties/state`, `layer`, `progress` | S10 |
| Номер повідомлення й час відліку | службові | `features/sync/properties/seq`, `ts` | edge-агент |
| Квитувати тривогу | функція | повідомлення `inbox/messages/acknowledge-alarm` | лаборант (FR-05) |
| Сформувати звіт друку | функція | повідомлення `inbox/messages/request-report` | студент, завідувач (FR-06) |

**Як виражено зв’язок.** Окремої сутності «зв’язок» у Ditto немає. Принтер посилається на
двійник лабораторії через атрибут `laboratory`, значення якого — thingId `org.pzks:lab-3d`.
Платформа зберігає лише рядок і не знає, що це «частина». Зміст зв’язку (`partOf`, обернений до
транзитивного `hasPart`) задає онтологія `twin/ontology.ttl` (заняття 2). Міркувач з неї
виводить, наприклад, що лабораторія містить двигун екструдера принтера.

**Функції без керування принтером.** Обидві функції — повідомлення до платформи, а не команди
обладнанню. Це узгоджено з класом «цифрова тінь» і незакритою свідомо сутністю DCE «керування
пристроями» з ЛР 1.

## Порівняння платформ

**Ваги критеріїв задано до огляду платформ** і зафіксовано окремо. Їх обґрунтовано вимогами ЛР 1:

| Критерій | w | Чому така вага |
|---|---:|---|
| Відкритість (ліцензія, формат моделі) | 0,25 | Навчальна й дослідницька платформа; ЛР 3–4 змінюють код і модель |
| Локальне розгортання | 0,20 | NFR-06 і ЗС-5: дані принтера не виходять за мережу кафедри; ADR-0002 |
| Вартість володіння | 0,20 | Бюджету на хмарні операції немає. При 1 Гц на 10 принтерів — ≈ 26 млн оновлень на місяць |
| Протоколи (приймання MQTT) | 0,15 | Транспорт уже обрано в ADR-0002 — MQTT |
| Масштабованість | 0,10 | NFR-03: до 10 принтерів. Масштаб невеликий, тож вага низька |
| Зрілість спільноти | 0,10 | Документація й підтримка під час навчального семестру |

Оцінки (1–5) з обґрунтуванням і посиланнями:

| Критерій | w | Eclipse Ditto | Eclipse BaSyx | Azure Digital Twins | AWS IoT TwinMaker |
|---|---:|---:|---:|---:|---:|
| Відкритість | 0,25 | 5 | 5 | 3 | 2 |
| Локальне розгортання | 0,20 | 5 | 5 | 1 | 1 |
| Вартість володіння | 0,20 | 5 | 5 | 3 | 3 |
| Протоколи | 0,15 | 5 | 3 | 2 | 3 |
| Масштабованість | 0,10 | 4 | 3 | 5 | 5 |
| Зрілість спільноти | 0,10 | 3 | 3 | 4 | 3 |
| **S за формулою (1)** | | **4,70** | **4,30** | **2,75** | **2,55** |

Обґрунтування оцінок:

- **Відкритість.** Ditto — EPL-2.0, моделі у відкритому форматі W3C WoT Thing Model
  ([eclipse.dev/ditto](https://eclipse.dev/ditto/basic-wot-integration.html)). BaSyx — EPL-2.0 і
  відкритий стандарт AAS ([eclipse.dev/basyx](https://eclipse.dev/basyx/)). Azure DT — відкрита
  специфікація DTDL, але закрита служба
  ([learn.microsoft.com](https://learn.microsoft.com/azure/digital-twins/concepts-models)).
  TwinMaker — власна модель сутностей і компонентів
  ([docs.aws.amazon.com](https://docs.aws.amazon.com/iot-twinmaker/latest/guide/twinmaker-gs-entity.html)).
- **Локальне розгортання.** Ditto і BaSyx мають офіційні образи Docker і конфігурації Compose
  ([інсталяція Ditto](https://eclipse.dev/ditto/installation-running.html),
  [basyx-java-server-sdk](https://github.com/eclipse-basyx/basyx-java-server-sdk)). Azure DT і
  TwinMaker — лише керовані хмарні служби.
- **Вартість володіння.** Ditto і BaSyx безкоштовні: потрібна лише VM кафедри. Azure DT
  тарифікує операції, повідомлення й запити
  ([ціни](https://azure.microsoft.com/pricing/details/digital-twins/)), а TwinMaker — запити й
  сутності ([ціни](https://aws.amazon.com/iot-twinmaker/pricing/)). Тому вартість зростає з
  частотою оновлень.
- **Протоколи.** У Ditto вбудовані з’єднання MQTT 3/5, AMQP, Kafka і HTTP з відображенням формату
  ([connectivity](https://eclipse.dev/ditto/connectivity-overview.html)). BaSyx приймає дані
  через REST, а MQTT — через окремий компонент DataBridge. Azure DT не приймає MQTT
  напряму: телеметрія йде через IoT Hub і функцію-обробник
  ([ingest](https://learn.microsoft.com/azure/digital-twins/how-to-ingest-iot-hub-data)).
  TwinMaker отримує дані через конектори до IoT SiteWise або Timestream.
- **Масштабованість.** Хмарні служби масштабуються постачальником (Azure: ліміти служби
  [reference-service-limits](https://learn.microsoft.com/azure/digital-twins/reference-service-limits)).
  Ditto — кластер Pekko з шардингом двійників між вузлами. BaSyx масштабується на рівні окремих
  серверів AAS.
- **Зрілість спільноти.** Azure має найбільшу документацію й спільноту. Спільноти Ditto, BaSyx і
  TwinMaker менші: проєкти активні, але відповідей на типові питання менше.

**Чутливість.** Якщо збільшувати вагу масштабованості, пропорційно зменшуючи решту, Ditto
лишається першою, поки ця вага не досягне ≈ 0,70. Отже, вибір стійкий для масштабу лабораторії
та змінився б лише тоді, коли масштабованість стане фактично єдиним критерієм (тисячі принтерів).

Рішення зафіксовано в `docs/adr/0004-vybir-platformy.md`.
