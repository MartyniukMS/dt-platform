# Інформаційна модель та онтологія двійника

Тип об’єкта описано моделями W3C WoT Thing Model у `twin/` (версія входить до назви файлу).
Примірник `org.pzks:printer-1` у Ditto посилається на модель через `definition`.

| Файл | Що описує | Відповідник у Ditto |
|---|---|---|
| `printer-fdm-1.0.0.tm.jsonld` | Тип «3D-принтер FDM» (`prn:Printer3D`): паспортні властивості, склад із 6 підмоделей, функції | `definition`, `attributes`, повідомлення inbox |
| `thermal-1.0.0.tm.jsonld` | Температури хотенда, столу, камери, вологість | feature `thermal` |
| `motion-1.0.0.tm.jsonld` | Положення X, Y, Z, швидкість, СКЗ вібрації | feature `motion` |
| `feeder-1.0.0.tm.jsonld` | Подача й наявність філаменту | feature `feeder` |
| `power-1.0.0.tm.jsonld` | Споживана потужність | feature `power` |
| `job-1.0.0.tm.jsonld` | Стан (перелік із 7 значень), шар, прогрес друку | feature `job` |
| `sync-1.0.0.tm.jsonld` | Номер повідомлення й час відліку на джерелі | feature `sync` |
| `policy.json`, `printer-1.json` | Політика і примірник: паспортні значення конкретного принтера | policy, thing |

Тип і примірник розділено за віссю «тип — екземпляр» RAMI 4.0. Склад, типи, одиниці (QUDT) і
діапазони задають моделі TM. Конкретні паспортні значення (`serialNo = PRN-2024-0031`,
`laboratory = org.pzks:lab-3d`) і поточний стан належать примірнику в Ditto.

## Відповідність реєстру сигналів

Двійник зберігає стан, а не сирі потоки. Edge-агент (ADR-0003) зводить сигнали до одного
повідомлення стану на секунду. Швидкі сигнали усереднює або агрегує, а повільні передає з
останнім відомим значенням. Тому всі властивості стану оновлюються з частотою 1 Гц.

| Сигнал ЛР 1 | Частота джерела | Елемент моделі | Тип | Одиниця (QUDT) | Діапазон | Частота в двійнику, агрегація |
|---|---|---|---|---|---|---|
| S01 Температура хотенда | 2 Гц | `thermal.hotend` | number | `qudt:DEG_C` | 0…300 | 1 Гц, середнє за 1 с |
| S02 Температура столу | 0,5 Гц | `thermal.bed` | number | `qudt:DEG_C` | 0…120 | 1 Гц, останнє значення |
| S03 Положення X, Y, Z | 10 Гц | `motion.x`, `motion.y`, `motion.z` | number ×3 | `qudt:MilliM` | 0…250, 0…210, 0…220 | 1 Гц, останнє значення у вікні |
| S04 Швидкість голівки | 10 Гц | `motion.speed` | number | `qudt:MilliM-PER-SEC` | 0…300 | 1 Гц, середнє за 1 с |
| S05 Подача філаменту | 2 Гц | `feeder.flowRate` | number | `qudt:MilliM-PER-SEC` | 0…15 | 1 Гц, середнє за 1 с |
| S06 Наявність філаменту | 1 Гц + подія | `feeder.filamentPresent` | boolean | — | true/false | 1 Гц (у пристрої 0/1, перетворює відображення) |
| S07 Вібрація (СКЗ, 3 осі) | 800 Гц | `motion.vibration` | number | `qudt:M-PER-SEC2` | 0…50 | 1 Гц, модуль СКЗ за 3 осями у вікні 1 с |
| S08 Температура й вологість у камері | 0,1 Гц | `thermal.chamberTemp`, `thermal.chamberHumidity` | number ×2 | `qudt:DEG_C`, `qudt:PERCENT` | 0…60, 0…100 | 1 Гц, останнє значення |
| S09 Потужність | 1 Гц | `power.power` | number | `qudt:W` | 0…400 | 1 Гц |
| S10 Стан і прогрес друку | 0,2 Гц + подія | `job.state`, `job.layer`, `job.progress` | string (enum), integer, number | —, —, `qudt:PERCENT` | 7 станів, 0…1100, 0…100 | 1 Гц, останнє значення (у пристрої код стану 0…6) |
| — (службові) | — | `sync.seq`, `sync.ts` | integer | —, мс | ≥ 0 | 1 Гц |

Разом у двійнику 15 властивостей стану і 2 службові.

## Словник понять

| Поняття | Означення | Онтологія (`prn:`) | Відповідник у моделі платформи |
|---|---|---|---|
| Актив | Фізичний об’єкт або його складова частина | клас `Asset` | thing або feature |
| Лабораторія | Приміщення з обладнанням адитивного виробництва | клас `Laboratory` ⊑ Asset | двійник `org.pzks:lab-3d` (на нього посилається атрибут) |
| 3D-принтер FDM | Верстат пошарової екструзії термопластичного філаменту | клас `Printer3D` ⊑ Asset | `@type` моделі `printer-fdm`, thing `org.pzks:printer-1` |
| Хотенд | Нагрівна зона екструдера з соплом | клас `Hotend` ⊑ Asset | feature `thermal` (властивість `hotend`) |
| Друкувальна голівка | Рухома частина з екструдером і хотендом | клас `Toolhead` ⊑ Asset | feature `motion` |
| Датчик | Пристрій або програмне джерело вимірювань | клас `Sensor` | джерело сигналу реєстру |
| Термістор | Датчик температури NTC 100k | клас `Thermistor` ⊑ Sensor | джерело S01, S02 |
| Акселерометр | Датчик прискорення ADXL345 на голівці | клас `Accelerometer` ⊑ Sensor | джерело S07 |
| Спостережувана величина | Фізична величина, яку вимірює датчик | клас `ObservableProperty` | властивість feature з `observable: true` |
| Температура хотенда | Температура нагрівного блока сопла, °C | клас `HotendTemperature` | `@type` властивості `thermal.hotend` |
| Вібрація (СКЗ) | Середньоквадратичне прискорення голівки за 1 с | клас `VibrationRMS` | `@type` властивості `motion.vibration` |
| Стан друку | Стан завдання з 7 значень | клас `PrintState` | `job.state` (enum) |
| має частину / є частиною | Відношення «ціле — частина», транзитивне; partOf обернене | `hasPart` (Transitive), `partOf` (inverseOf) | атрибут `laboratory` з thingId; features у складі thing |
| має датчик | Актив обладнано датчиком | `hasSensor` (Asset → Sensor) | — (знання поза платформою) |
| спостерігає | Датчик вимірює величину | `observes` (Sensor → ObservableProperty) | `@type` властивості в TM |
| заводський номер | Паспортний ідентифікатор активу | `serialNo` (Functional, xsd:string) | `attributes/serialNo` |
| частота опитування | Частота дискретизації датчика, Гц | `samplingRate` (xsd:decimal) | реєстр сигналів ЛР 1 |

Схема онтології — `docs/diagrams/ontology.mmd` (`ontology.svg`), сама онтологія —
`twin/ontology.ttl` (IRI `http://example.org/printer`). Класи верхнього рівня `Asset`, `Sensor`
і `ObservableProperty` взаємно не перетинаються.

**Перевірка міркувачем HermiT.** Онтологію збережено в синтаксисі Turtle. Перевірку запускає
`python twin/check_ontology.py`: HermiT 1.4 з owlready2 — той самий міркувач, що й у Protégé
5.6 (*Reasoner → HermiT → Start reasoner*).

```
$ python twin/check_ontology.py
Трійок: 253; класів: 28; індивідів: 26
1. Онтологія несуперечлива: так (HermiT)
2. Виведено: printer-1 partOf ['lab-3d']
   Виведено транзитивно: lab-3d hasPart ['bed-1', 'chamber-1', 'extruder-1', 'hotend-1', 'printer-1', 'toolhead-1']
3. Значень @type у моделях TM: 13; без класу в онтології: немає
4. Навмисна помилка «th-hotend a Printer3D» → онтологія суперечлива (Asset і Sensor не перетинаються): виявлено
```

Міркувач вивів зворотний зв’язок `printer-1 partOf lab-3d`, якого в онтології явно немає. З
транзитивності `hasPart` він також вивів, що лабораторія містить екструдер, хотенд та інші
частини принтера. Якщо датчику `th-hotend` додати тип `Printer3D`, онтологія стає суперечливою.
Після перевірки твердження видалено.

## Перевірка валідності

Політику й примірник створено командами:

```
$ curl -u ditto:ditto -X PUT -H "Content-Type: application/json" --data @twin/policy.json $API/policies/org.pzks:printer-1
HTTP 201
$ curl -u ditto:ditto -X PUT -H "Content-Type: application/json" --data @twin/printer-1.json $API/things/org.pzks:printer-1
{"thingId":"org.pzks:printer-1","policyId":"org.pzks:printer-1","definition":"http://web/twin/printer-fdm-1.0.0.tm.jsonld","attributes":{"manufacturer":"Кафедральна майстерня","model":"FDM-250 (Klipper)","serialNo":"PRN-2024-0031","nozzleDiameter":0.4,"buildVolume":"250 × 210 × 220 мм","laboratory":"org.pzks:lab-3d"},"features":{"thermal":{"definition":["http://web/twin/thermal-1.0.0.tm.jsonld"],"properties":{"hotend":0.0,"bed":0.0,"chamberTemp":0.0,"chamberHumidity":0.0}},"motion":{"definition":["http://web/twin/motion-1.0.0.tm.jsonld"],"properties":{"x":0.0,"y":0.0,"z":0.0,"speed":0.0,"vibration":0.0}},"feeder":{"definition":["http://web/twin/feeder-1.0.0.tm.jsonld"],"properties":{"flowRate":0.0,"filamentPresent":false}},"power":{"definition":["http://web/twin/power-1.0.0.tm.jsonld"],"properties":{"power":0.0}},"job":{"definition":["http://web/twin/job-1.0.0.tm.jsonld"],"properties":{"state":"off","layer":0,"progress":0.0}},"sync":{"definition":["http://web/twin/sync-1.0.0.tm.jsonld"],"properties":{"seq":0,"ts":0}}}}
HTTP 201
```

Ditto побудувала каркас примірника з моделі: функціональні блоки `thermal`, `motion`, `feeder`,
`power`, `job`, `sync` із нульовими значеннями (`false` для булевих). Для `job.state`
використано значення `default: "off"` з моделі. Без нього перша спроба повернула 400: порожній
рядок не входить у перелік станів. Це перший приклад того, що модель працює як контракт.

Перевірка змін властивостей (`$API = http://localhost:8080/api/2/things/org.pzks:printer-1/features`):

```
$ curl -u ditto:ditto -X PUT -H "Content-Type: application/json" -d '210.5' $API/thermal/properties/hotend

HTTP 204

$ curl -u ditto:ditto -X PUT -H "Content-Type: application/json" -d '350' $API/thermal/properties/hotend
{"status":400,"error":"wot:payload.validation.error","message":"The provided payload did not conform to the specified WoT (Web of Things) model.","description":"The Feature <thermal>'s property </hotend> contained validation errors, check the validation details.","validationDetails":{"/features/thermal/properties/hotend":[": {maximum=must have a maximum value of 300}"]}}
HTTP 400

$ curl -u ditto:ditto -X PUT -H "Content-Type: application/json" -d '-5' $API/motion/properties/x
{"status":400,"error":"wot:payload.validation.error","message":"The provided payload did not conform to the specified WoT (Web of Things) model.","description":"The Feature <motion>'s property </x> contained validation errors, check the validation details.","validationDetails":{"/features/motion/properties/x":[": {minimum=must have a minimum value of 0}"]}}
HTTP 400

$ curl -u ditto:ditto -X PUT -H "Content-Type: application/json" -d '"printing-fast"' $API/job/properties/state
{"status":400,"error":"wot:payload.validation.error","message":"The provided payload did not conform to the specified WoT (Web of Things) model.","description":"The Feature <job>'s property </state> contained validation errors, check the validation details.","validationDetails":{"/features/job/properties/state":[": {enum=does not have a value in the enumeration [\"off\", \"idle\", \"heating\", \"printing\", \"paused\", \"finished\", \"error\"]}"]}}
HTTP 400

$ curl -u ditto:ditto -X PUT -H "Content-Type: application/json" -d '12.5' $API/job/properties/layer
{"status":400,"error":"wot:payload.validation.error","message":"The provided payload did not conform to the specified WoT (Web of Things) model.","description":"The Feature <job>'s property </layer> contained validation errors, check the validation details.","validationDetails":{"/features/job/properties/layer":[": {type=number found, integer expected}"]}}
HTTP 400

$ curl -u ditto:ditto -X PUT -H "Content-Type: application/json" -d '"yes"' $API/feeder/properties/filamentPresent
{"status":400,"error":"wot:payload.validation.error","message":"The provided payload did not conform to the specified WoT (Web of Things) model.","description":"The Feature <feeder>'s property </filamentPresent> contained validation errors, check the validation details.","validationDetails":{"/features/feeder/properties/filamentPresent":[": {type=string found, boolean expected}"]}}
HTTP 400

$ curl -u ditto:ditto -X PUT -H "Content-Type: application/json" -d '215' $API/thermal/properties/nozzle
{"status":400,"error":"wot:payload.validation.error","message":"The provided payload did not conform to the specified WoT (Web of Things) model.","description":"The Feature <thermal>'s properties contained JSON fields which were not defined in the model: [nozzle]"}
HTTP 400

$ curl -u ditto:ditto -X PUT -H "Content-Type: application/json" -d '20' $API/thermal/properties/hotend

HTTP 204

```

| № | Зміна | Код | Причина відхилення |
|---|---|---|---|
| 0 | `thermal.hotend = 210.5` (коректна) | 204 | — |
| 1 | `thermal.hotend = 350` | 400 | `maximum` 300 °C |
| 2 | `motion.x = -5` | 400 | `minimum` 0 мм |
| 3 | `job.state = "printing-fast"` | 400 | значення поза `enum` |
| 4 | `job.layer = 12.5` | 400 | `integer` очікується, `number` отримано |
| 5 | `feeder.filamentPresent = "yes"` | 400 | `boolean` очікується |
| 6 | `thermal.nozzle = 215` | 400 | властивості немає в моделі |

Позначка `readOnly` у паспортних властивостях запису не забороняє: права визначає політика
(`OWNER` має WRITE на `thing:/`, а `TELEMETRY` — лише на `thing:/features`).

Опис двійника (Thing Description) платформа згенерувала з моделі:
`curl -u ditto:ditto -H "Accept: application/td+json" …/things/org.pzks:printer-1`. Його
збережено в `results/printer-1.td.json`: `@type = [Thing, prn:Printer3D]`, 6 властивостей,
2 дії (`acknowledge-alarm`, `request-report`) і посилання `item` на 6 функціональних блоків.

## Рівні зберігання

Обсяг за формулою (2), розмір відліку s = 8 байт, N = 15 властивостей стану.

| Рівень | Що і де | Строк | Роздільність | Обсяг |
|---|---|---|---|---|
| Периферія | Сирий сигнал вібрації ADXL345, 800 Гц × 3 осі; кільцевий буфер SQLite на Raspberry Pi | 24 год | повна | 1,66 ГБ |
| Гарячий | Стан у Ditto (лише поточний) + відліки стану 1 Гц у InfluxDB, кошик `twin` | 7 діб | 1 с | 72,6 МБ |
| Теплий | Похвилинні мін./сер./макс. 15 властивостей; кошик InfluxDB `twin_1m` (задача `twin-1m`, `sync/storage.py`) | 1 рік | 1 хв | 189,2 МБ |
| Холодний | Архів відліків 1 Гц за друками, Parquet на файловому сховищі кафедри | 5 років | 1 с | ≤ 18,9 ГБ; ≈ 4,7 ГБ при завантаженні 25 % |

Розрахунки:
- периферія: V = 86 400 · 800 · 3 · 8 ≈ 1,66 ГБ;
- гарячий: V = 604 800 · 15 · 8 = 72 576 000 байт ≈ 72,6 МБ (службові поля seq,
  revision і sync_ms додають ще ≈ 14,5 МБ);
- теплий: V = 31 536 000 · 15 · 3 · 8 / 60 ≈ 189,2 МБ;
- холодний: V = 5 · 31 536 000 · 15 · 8 ≈ 18,9 ГБ за безперервної роботи. Архів
  пишеться лише під час друку, тож при завантаженні принтера 25 % це ≈ 4,7 ГБ.

Гарячий і теплий рівні разом займають ≈ 0,26 ГБ на рік, тобто NFR-04 (≤ 1 ГБ без холодного
архіву) виконано.

**Межі рівнів обґрунтовано сценаріями використання:**
- **Периферія, 24 год.** Інженер з обслуговування (ЗС-4) запитує сирий сигнал вібрації,
  коли помічає зростання СКЗ. Резонанс аналізують протягом доби після події, а далі сирий
  потік втрачає цінність (ADR-0003).
- **Гарячий, 7 діб.** Лаборант (ЗС-1) і студент (ЗС-2) за секунди переглядають поточний і
  недавні друки. Найдовший друк — до 2 діб, а 7 діб охоплюють тиждень занять. Строк уже задано
  на стенді: `DOCKER_INFLUXDB_INIT_RETENTION: 7d`.
- **Теплий, 1 рік.** Завідувач (ЗС-3) раз на місяць-семестр будує тренди енергії й
  завантаження, а інженер — тренди вібрації. Хвилинної роздільності для цього достатньо.
  Відповідь потрібна за секунди-хвилини.
- **Холодний, 5 років.** Дослідник (ЗС-6) звертається до архіву рідко: для повторного аналізу
  експериментів і звітів друку. Затримку відновлення в хвилини чи години можна прийняти.
