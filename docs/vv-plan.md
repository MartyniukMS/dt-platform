# План верифікації та валідації

## Стратегія

**Верифікація** відповідає на питання «чи правильно побудовано систему»: чи виконує платформа
вимоги `docs/requirements.md`. **Валідація** відповідає на питання «чи ту систему побудовано»:
чи допомагає двійник лаборанту й студенту стежити за друком, а для моделі — чи відповідає
двійник принтеру. Обидві спираються на ланцюг «вимога → блок моделі → перевірка → результат»
з `model/model.sysml` (`docs/traceability.md`).

Методи — за лекцією 13. Для кожної вимоги обрано найдешевший метод, що дає достатню
впевненість:

| Метод | Що перевіряє | Де в репозиторії |
|---|---|---|
| Огляд (inspection) | Документи й конфігурацію: ACL, профілі TLS, політики Ditto, строки зберігання | `platform/acl`, `platform/mosquitto.conf`, `docs/threat-model.md` |
| Аналіз (analysis) | Розрахунок замість вимірювання: обсяг сховища (вираз 7), пропускна здатність каналу, вікно компрометації | `docs/storage.md`, `docs/threat-model.md`, `docs/resources.md` |
| Демонстрація (demonstration) | Поведінка без числової цілі: подання показує давність даних, атаки відхиляються | `scene/tools/view-check.cjs`, `security/attack.py` |
| Випробування (test) | Числова ціль на стенді | `tests/` (pytest), `load/`, `experiment/`, `tests/outage.py` |

Рівні тестування:

1. **Модульні** (`tests/test_unit.py`, 13 тестів, < 1 с). Без стенда, перевіряють умову прийому (1)
   перевіряльника — тег, вікно номерів, давність — і функцію відображення `platform/mapping.js`
   (запуск через Node.js).
2. **Інтеграційні** (`tests/test_integration.py`, 5 тестів, ≈ 30 с). На запущеному стенді
   повідомлення проходить ланцюг «пристрій → брокер mTLS → перевіряльник → Ditto → історик»;
   перевіряються стан двійника, історія в InfluxDB і NFR-01.
3. **Безпеки** (`tests/test_security.py`, 5 тестів). Порти, анонімні з’єднання, автентифікація
   HTTP. Два тести позначено `xfail(strict=True)`: вони фіксують **відомі невиконані вимоги**
   (FR-08, NFR-06). Коли вимогу буде виконано, тест неочікувано пройде, і `strict` змусить
   зняти позначку. Невиконання не ховається за пропущеним тестом.
4. **Системні** — окремі сценарії поза pytest, бо зупиняють складники або тривають хвилини:
   навантаження (`load/multi_twin.py`), розрив зв’язку (`tests/outage.py`), давність даних у
   сцені (`scene/tools/view-check.cjs`), атаки (`security/attack.py`), експеримент Г-01
   (`experiment/`).

**Валідація.** Двійник валідовано за положенням і температурою, як у джерелі [1]
(Pantelidakis et al., 2022): значення в історії й у двійнику збігаються з відправленими
(`results/consistency.md`, 0 розбіжностей на 300 відліках), а сцена показує ті самі значення
(`results/view-check.json`). Валідацію зі справжнім принтером і користувачами (приймальний
сценарій лаборанта) заплановано на пілот (`docs/roadmap.md`, етап 2).

**Мутаційна перевірка тестів.** Якщо тести проходять, це ще не доводить, що вони щось ловлять.
Тому перевірку тегу у `security/verifier.py` навмисно вимкнено (умова завжди істинна) і тести
перезапущено. Результат — нижче.

## План перевірок

| Вимога | Метод | Перевірка | Критерій проходження |
|---|---|---|---|
| FR-01 | Випробування | `test_genuine_message_reaches_twin_and_history`, `test_mapping_to_twin_model` | Повідомлення з усіма полями S01–S10, `seq`, `ts` дійшло до двійника з тими самими значеннями |
| FR-02 | Випробування | `test_genuine_message_reaches_twin_and_history`, `test_duplicate_is_applied_once` | Стан і `sync.seq` дорівнюють останньому відліку; дублікат не змінює ревізію двійника |
| FR-03 | Огляд + випробування | Строки кошиків `twin`/`twin_1m`, задача `twin-1m` (ЛР 2); холодний архів | 7 діб / 12 міс; архів друку створюється після завершення |
| FR-04 | Демонстрація | `scene/tools/view-check.cjs 25` під час `emulator --rate 1 --count 12` | Під час потоку давність ≤ 2 с і позначки «застаріло» немає; після зупинки потоку позначка з’являється не пізніше ніж за 3 с і тримається |
| FR-05 | Випробування | `FaultInjectionTest`: інжекція збоїв в емулятор | Сповіщення про кожен із 4 збоїв ≤ 5 с |
| FR-06 | Огляд + випробування | `ReportFormatTest` | Звіт має всі поля, енергія збігається з розеткою ± 5 % |
| FR-07 | Випробування | `test_out_of_range_rejected_by_model` (власний); журнал якості | Значення поза діапазоном моделі типу не змінює двійник **і** потрапляє в журнал якості |
| FR-08 | Випробування | `test_ditto_api_requires_authentication`, `test_view_requires_authentication` (xfail) | Анонімний запит до кожного HTTP-входу → 401 |
| NFR-01 | Випробування | `test_sync_latency_nfr01`: n = 300 при 10 Гц | Не більше kдоп = ⌊(1 − γ) · n⌋ = ⌊0,05 · 300⌋ = 15 відліків понад 250 мс (p95 ≤ 250 мс) і 0 втрат |
| NFR-02 | Випробування | Експеримент Г-01 (`docs/experiment.md`) | p95 ділянки «Ditto → подання» у кожному прогоні варіанта push разом з іншими ділянками ≤ 500 мс |
| NFR-03 | Випробування | `load/multi_twin.py --twins 10 --seconds 60` через захищений канал | Зростання p95 1 → 10 принтерів ≤ 30 %, 0 втрат |
| NFR-04 | Аналіз + випробування | Прискорений прогін 7 діб (ЛР 2), вираз (7) | ≤ 1 ГБ на принтер на рік |
| NFR-05 | Випробування | `tests/outage.py`: брокер зупинено на 60 с | 0 втрачених seq (ε ≤ 0,1 %) |
| NFR-06 | Огляд + випробування | `test_plain_mqtt_port_closed`, `test_http_channels_use_tls` (xfail) | Немає відкритих каналів без TLS |
| NFR-07 | Випробування | `test_unit.py` (умова прийому), `test_forged_message_does_not_change_twin`, атаки 4–6 | 0 прийнятих підробок, повторів і застарілих повідомлень |
| NFR-08 | Випробування + демонстрація | `test_broker_rejects_client_without_certificate`, атаки 1–2 | Клієнт без сертифіката не підключається; пристрій не пише в чужий топік |

**Обсяг вибірки для NFR-01.** Нульова кількість утрат у n повідомленнях підтверджує
ε < ln 20 / n з довірою 95 % («правило трьох»). Для n = 300 — ε < 1 %. Щоб підтвердити
ε ≤ 0,1 % (NFR-05), потрібно n ≈ 3000. Тому висновок NFR-05 про ε ≤ 0,1 % за 300 повідомлень не
робиться, і для нього потрібен окремий довший прогін.

## Результати тестів

Дата прогону: **16.12.2026, 23:22**; ревізія `f093805` (комміт сесії 1 ЛР 4; файли тестів
сесії 2 — у робочому дереві, увійшли до наступного комміту). Стенд: `docker compose up -d`
у `platform/`, перевіряльник і історик запущено. Повний вивід — `results/tests.xml` (JUnit).

```
$ python -m pytest -v -rP --junitxml=results/tests.xml
tests/test_integration.py::test_genuine_message_reaches_twin_and_history PASSED [  4%]
tests/test_integration.py::test_forged_message_does_not_change_twin PASSED [  8%]
tests/test_integration.py::test_duplicate_is_applied_once PASSED         [ 13%]
tests/test_integration.py::test_out_of_range_rejected_by_model PASSED    [ 17%]
tests/test_integration.py::test_sync_latency_nfr01 PASSED                [ 21%]
tests/test_security.py::test_plain_mqtt_port_closed PASSED               [ 26%]
tests/test_security.py::test_broker_rejects_client_without_certificate PASSED [ 30%]
tests/test_security.py::test_ditto_api_requires_authentication PASSED    [ 34%]
tests/test_security.py::test_view_requires_authentication XFAIL (FR-...) [ 39%]
tests/test_security.py::test_http_channels_use_tls XFAIL (NFR-06: HT...) [ 43%]
tests/test_unit.py::test_genuine_message_accepted PASSED                 [ 47%]
tests/test_unit.py::test_changed_field_rejected[change0] PASSED          [ 52%]
tests/test_unit.py::test_changed_field_rejected[change1] PASSED          [ 56%]
tests/test_unit.py::test_changed_field_rejected[change2] PASSED          [ 60%]
tests/test_unit.py::test_changed_field_rejected[change3] PASSED          [ 65%]
tests/test_unit.py::test_other_topic_rejected PASSED                     [ 69%]
tests/test_unit.py::test_window_and_duplicates PASSED                    [ 73%]
tests/test_unit.py::test_stale_time_rejected PASSED                      [ 78%]
tests/test_unit.py::test_mapping_to_twin_model PASSED                    [ 82%]
tests/test_unit.py::test_mapping_codes_to_enum[0-off] PASSED             [ 86%]
tests/test_unit.py::test_mapping_codes_to_enum[2-heating] PASSED         [ 91%]
tests/test_unit.py::test_mapping_codes_to_enum[3-printing] PASSED        [ 95%]
tests/test_unit.py::test_mapping_codes_to_enum[6-error] PASSED           [100%]
=================================== PASSES ====================================
n=300 втрачено=0 понад 250 мс: 0, допустимо 15
======================= 21 passed, 2 xfailed in 38.87s ========================
```

Власні тести, яких немає в завданні: `test_mapping_codes_to_enum` (4 випадки, коди стану
Klipper → перелік моделі типу), `test_out_of_range_rejected_by_model` (FR-07: Ditto
відхиляє 400 °C), увесь `test_security.py`.

**Мутаційна перевірка** (16.12.2026, перевірку тегу у `verifier.py` вимкнено, NFR-01
не запускався):

```
FAILED tests/test_integration.py::test_forged_message_does_not_change_twin
FAILED tests/test_unit.py::test_changed_field_rejected[change0]
FAILED tests/test_unit.py::test_changed_field_rejected[change1]
FAILED tests/test_unit.py::test_changed_field_rejected[change2]
FAILED tests/test_unit.py::test_changed_field_rejected[change3]
FAILED tests/test_unit.py::test_other_topic_rejected
6 failed, 11 passed, 1 deselected in 30.13s
```

Тести ловлять вимкнену перевірку на обох рівнях: модульному (5) і інтеграційному (1). Решта 11
не залежать від тегу (вікно номерів, давність, відображення) і мають проходити. Після перевірки
`verifier.py` відновлено з git (`git checkout security/verifier.py`) і перезапущено.

**Системні перевірки:**

| Перевірка | Дата | Результат | Файл |
|---|---|---|---|
| Атаки 1–6 | 16.12.2026 | Атака 1: підключення відхилено («peer did not return a certificate»). Атака 2: ACL не пропустив запис у чужий топік, двійник не змінився. Атаки 4–6 відкинуто з причинами «тег», «дублікат», «час». Двійник лишився на справжньому значенні 210 °C | `docs/threat-model.md`, `results/rejected.csv` |
| Давність даних у сцені (FR-04) | 16.12.2026 | 49 відліків з кроком 0,5 с. Під час потоку 1 Гц — 22 відліки, давність ≤ 0,7 с, позначки «застаріло» 0. Після зупинки емулятора позначка з’явилася через 1,4 с (давність 2,4 с) і трималася в усіх 15 відліках після +2 с. Значення лишилося останнім отриманим. До запуску емулятора сцена показала «застаріло» з давністю 22,7 с | `results/view-check.json` |
| Навантаження 1 → 10 принтерів (NFR-03) через mTLS + HMAC | 16.12.2026 | p95 13 → 14 мс (+8 %, ціль ≤ +30 %); 600/600 отримано | `results/multi_twin_lr4.md` |
| Розрив зв’язку з брокером на 60 с (NFR-05) | 16.12.2026 | Надіслано 120, до історії дійшло 34 (seq 1–20 і 107–120), **втрачено 86** (ε = 71,7 %). Жодне не відкинуто перевіряльником — вони до нього не дійшли | `results/outage.md` |
| Експеримент Г-01 (NFR-02) | 16.12.2026 | Push: середня медіана 11,2 мс, найбільший p95 17,1 мс; опитування: 103,1 мс; зменшення 89 % | `docs/experiment.md`, `results/experiment.md` |

**Аналіз розриву зв’язку.** Брокер повернувся на 80-й секунді. Пристрій і перевіряльник
перепідключилися лише через ≈ 26 с: так спрацювала затримка перепідключення paho, що
зростає з кожною невдалою спробою (журнал брокера: зупинка 23:27:19, старт 23:28:19, клієнти
`printer-1` і `verifier` — 23:28:45). Ditto перепідключився за 1 с. Утрати мають дві
причини, і обидві — в архітектурі прототипу, а не в брокері:

1. Перевіряльник підключається з чистим сеансом (clean session). Поки він не підписався,
   брокер не має для нього черги, тож повідомлення, які пристрій відправив з черги paho відразу
   після перепідключення, нікому доставити.
2. Навіть якби повідомлення дійшли, умова (1) з Tдоп = 5 с відкинула б усе, що старіше за 5 с,
   з причиною «час». Тобто захист від повторів і буферизація несумісні без окремого каналу.

Висновок для пілота: сталий сеанс перевіряльника (фіксований client id, `clean_session=False`),
буфер на edge-агенті й окремий топік дозавантаження `pzks/<CN>/backfill` з пом’якшеною
перевіркою давності, але тим самим тегом і вікном номерів. Також потрібна менша максимальна
затримка перепідключення. Це пакет 1.1 у `docs/resources.md`.

## Покриття вимог

|R| = 16 (8 FR + 8 NFR). Для кожної вимоги в моделі є `verify`, тож |Rв| = 16 і
**Cв = |Rв| / |R| = 16 / 16 = 100 %** (вираз (2) лекції 4; `python model/check_traceability.py`).
Покриття перевірками не означає, що вимоги виконано. Стан на 16.12.2026:

| Стан | Кількість | Вимоги |
|---|---:|---|
| Перевірено, пройдено | **9** | FR-01, FR-02, FR-04, NFR-01, NFR-02, NFR-03, NFR-04, NFR-07, NFR-08 |
| Перевірено, не пройдено | **5** | FR-03, FR-07, FR-08, NFR-05, NFR-06 |
| Лише заплановано | **2** | FR-05, FR-06 |

Причини:

- **FR-03** — гарячий і теплий рівні працюють (ЛР 2), а холодного архіву друків немає:
  служби аналітики, яка вивантажує друк, не реалізовано.
- **FR-07** — Ditto відхиляє значення поза моделлю типу (`test_out_of_range_rejected_by_model`
  пройдено), але окремого журналу якості даних немає. Відмову видно лише в лічильниках з’єднання
  Ditto, тому вимогу виконано лише частково.
- **FR-08** — шлюз Ditto (8080) вимагає автентифікації (401). Але вебподання `web` (8090)
  проксіює API з вбудованими обліковими даними, тож анонім читає двійник (200). Тест
  `test_view_requires_authentication` — xfail. Потрібні OIDC і ролі (`docs/roadmap.md`, Т7).
- **NFR-05** — розрив на 60 с: втрачено 86 з 120 (аналіз вище).
- **NFR-06** — MQTT захищено (mTLS 1.3, порт 1883 закрито), але HTTP-входи 8080, 8090, 8086,
  3000 працюють без TLS. Їх прив’язано до 127.0.0.1, що зменшує ризик на стенді, але не на
  сервері кафедри. Тест `test_http_channels_use_tls` — xfail.
- **FR-05, FR-06** — немає служби аналітики; перевірки `FaultInjectionTest` і
  `ReportFormatTest` визначено в моделі, але реалізувати їх нема на чому.

Частка пройдених — 9 / 16 = 56 %. Перехід до пілота вимагає закрити FR-05, FR-06, FR-08,
NFR-05 і NFR-06. Це точка рішення в `docs/roadmap.md`.
