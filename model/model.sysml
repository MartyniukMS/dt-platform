// Модель платформи цифрового двійника лабораторного 3D-принтера
// Мова: SysML v2 (текстова нотація), середовище: SysML v2 Pilot Implementation (JupyterLab)
// Блоки відповідають стовпцю «Блок SysML» у docs/iso23247-mapping.md
// і складникам docs/diagrams/components.mmd

package PrinterTwin {
    private import ScalarValues::*;

    // ------------------------------------------------------------------
    // Дані та порти
    // ------------------------------------------------------------------
    package Interfaces {
        item def Sample {
            doc /* Відлік сигналу реєстру S01–S10: id, значення, мітка часу tдж, номер seq */
            attribute signalId : String;
            attribute value : Real;
            attribute tSource : Real;   // мс від епохи
            attribute seq : Integer;
        }
        item def TwinState {
            doc /* Повідомлений стан двійника: значення ознак, ревізія, час оновлення */
            attribute revision : Integer;
            attribute tUpdated : Real;
        }

        item def PrintReport { doc /* Звіт друку FR-06 */ }

        port def KlipperApiPort  { out item status : Sample; }        // Moonraker WebSocket
        port def SensorBusPort   { out item raw : Sample; }           // I2C / SPI
        port def MqttPort        { out item telemetry : Sample; }     // MQTT 5 + TLS
        port def DittoProtocolPort { out item modify : TwinState; }   // Ditto Protocol
        port def TwinApiPort     { out item twinState : TwinState; }      // HTTP / WebSocket API
        port def HistoryPort     { out item series : Sample; }        // Flux-запити
        port def ReportPort      { out item report : PrintReport; }        // REST, звіт друку
    }

    // ------------------------------------------------------------------
    // Структура (BDD): блоки за доменами ISO 23247
    // ------------------------------------------------------------------
    package Structure {
        private import Interfaces::*;

        // OME — спостережуваний виробничий елемент
        part def Printer3D {
            doc /* FDM-принтер з Klipper/Moonraker; спостережуваний елемент OME */
            port api : KlipperApiPort;
            port sensors : SensorBusPort;
        }

        // DCE: збирання даних
        part def EdgeGateway {
            doc /* Edge-агент на Raspberry Pi: підписка Moonraker, СКЗ вібрації, мітка часу, буфер */
            port klipperIn : ~KlipperApiPort;
            port sensorIn : ~SensorBusPort;
            port mqttOut : MqttPort;
            attribute bufferSeconds : Real = 600;   // NFR-05
            attribute vibrationRateHz : Real = 800; // S07, ADR-0003
        }
        part def MqttBroker {
            doc /* Eclipse Mosquitto, TLS :8883, ACL */
            port mqttIn : ~MqttPort;
            port mqttOut : MqttPort;
        }

        // DTE: доступ до ресурсів та обмін; наскрізна: якість даних, взаємодійність
        part def DataValidator {
            doc /* Перевірка відліку за моделлю типу: тип, одиниці, діапазон */
        }
        part def DittoConnection {
            doc /* Ditto Connectivity: відображення MQTT -> Ditto Protocol */
            port mqttIn : ~MqttPort;
            port dittoOut : DittoProtocolPort;
            part validator : DataValidator;
        }
        part def TimeSeriesStore {
            doc /* InfluxDB 2 + Telegraf; buckets hot (7 діб) і warm (12 міс) */
            port mqttIn : ~MqttPort;
            port history : HistoryPort;
        }

        // DTE: функціонування та керування
        part def TwinService {
            doc /* Eclipse Ditto Things: стан двійника, ревізії, політики */
            port dittoIn : ~DittoProtocolPort;
            port api : TwinApiPort;
        }

        // DTE: застосунки та служби
        part def AnalyticsService {
            doc /* Правила збоїв FR-05, звіти друку FR-06 */
            port mqttIn : ~MqttPort;
            port historyIn : ~HistoryPort;
            port eventsOut : DittoProtocolPort;
            port reportOut : ReportPort;
        }

        // UE
        part def WebView {
            doc /* Вебподання three.js: 3D-сцена, стан, давність даних */
            port apiIn : ~TwinApiPort;
        }
        part def Dashboard {
            doc /* Панелі Grafana для завідувача й інженера */
            port historyIn : ~HistoryPort;
        }
        part def LabJournal {
            doc /* Суміжна система: лабораторний журнал друку */
            port reportIn : ~ReportPort;
        }

        // Наскрізна: захищеність
        part def SecurityServices {
            doc /* TLS, автентифікація пристроїв, ACL Mosquitto, політики Ditto, ролі OIDC */
        }

        part def TwinPlatform {
            doc /* Платформа цифрового двійника лабораторного 3D-принтера */
            part edge : EdgeGateway;
            part broker : MqttBroker;
            part dittoConn : DittoConnection;
            part twin : TwinService;
            part tsdb : TimeSeriesStore;
            part analytics : AnalyticsService;
            part web : WebView;
            part dashboard : Dashboard;
            part security : SecurityServices;

            connect edge.mqttOut to broker.mqttIn;
            connect broker.mqttOut to dittoConn.mqttIn;
            connect broker.mqttOut to tsdb.mqttIn;
            connect broker.mqttOut to analytics.mqttIn;
            connect dittoConn.dittoOut to twin.dittoIn;
            connect analytics.eventsOut to twin.dittoIn;
            connect tsdb.history to analytics.historyIn;
            connect tsdb.history to dashboard.historyIn;
            connect twin.api to web.apiIn;
        }

        part def LabSystem {
            doc /* Система верхнього рівня: принтер + платформа + суміжна система */
            part printer : Printer3D;
            part platform : TwinPlatform;
            part journal : LabJournal;

            connect printer.api to platform.edge.klipperIn;
            connect printer.sensors to platform.edge.sensorIn;
            connect platform.analytics.reportOut to journal.reportIn;
        }

        part lab : LabSystem;
    }

    // ------------------------------------------------------------------
    // Поведінка
    // ------------------------------------------------------------------
    package Behavior {
        private import Interfaces::*;

        attribute def PowerOn;
        attribute def HeatCommand;
        attribute def TargetReached;
        attribute def PauseCommand;
        attribute def ResumeCommand;
        attribute def PrintFinished;
        attribute def FaultDetected;
        attribute def Reset;

        // Стани фізичного об’єкта, які відтворює двійник (ознака S10)
        state def PrinterStates {
            entry; then off;
            state off;
            state idle;
            state heating;
            state printing;
            state paused;
            state finished;
            state error;

            transition first off accept PowerOn then idle;
            transition first idle accept HeatCommand then heating;
            transition first heating accept TargetReached then printing;
            transition first printing accept PauseCommand then paused;
            transition first paused accept ResumeCommand then printing;
            transition first printing accept PrintFinished then finished;
            transition first finished accept HeatCommand then heating;
            transition first heating accept FaultDetected then error;
            transition first printing accept FaultDetected then error;
            transition first paused accept FaultDetected then error;
            transition first error accept Reset then idle;
        }

        // Ключовий сценарій: надходження відліку — валідація — оновлення стану — сповіщення подання
        action def ProcessSample {
            in item sample : Sample;
            attribute isValid : Boolean;

            first start;
            then action receive { doc /* З’єднання Ditto отримує повідомлення MQTT */ }
            then action mapFormat { doc /* Відображення JSON -> Ditto Protocol */ }
            then action validate { doc /* DataValidator: тип, одиниці, діапазон (FR-07) */ }
            then decide;
                if isValid then checkOrder;
                if not isValid then logRejected;

            action checkOrder { doc /* Відкинути дублікат або застарілий відлік за seq (QoS 1) */ }
            then action updateState { doc /* TwinService: запис ознаки, ревізія + 1 (FR-02) */ }
            then action notifyView { doc /* Подія зміни стану -> WebView (Г-01: push через WebSocket) */ }
            then done;

            action logRejected { doc /* Журнал якості даних */ }
            then done;
        }
    }

    // ------------------------------------------------------------------
    // Вимоги, згруповані за доменами ISO 23247
    // ------------------------------------------------------------------
    package Requirements {
        package DCE_DataCollection {
            requirement <'FR-01'> telemetryIngest {
                doc /* Платформа приймає телеметрію S01–S10 з міткою часу джерела й номером seq */
            }
            requirement <'NFR-05'> channelReliability {
                doc /* Втрати ε ≤ 0,1 % за 24 год; обрив до 10 хв без втрат */
            }
        }
        package DTE_OperationManagement {
            requirement <'FR-02'> reportedState {
                doc /* Повідомлений стан двійника: значення, мітка часу оновлення, ревізія */
            }
            requirement <'NFR-01'> syncLatency {
                doc /* Затримка синхронізації стану ≤ 250 мс для 95 % оновлень */
            }
            requirement <'NFR-03'> scalability {
                doc /* 1 -> 10 принтерів (10 -> 100 сигналів): p95 синхронізації зростає ≤ 30 % */
            }
        }
        package DTE_ResourceAccess {
            requirement <'FR-03'> tieredHistory {
                doc /* Історія: гарячий 7 діб, теплий 12 міс агрегатів, холодний архів друків */
            }
            requirement <'NFR-04'> storageBudget {
                doc /* ≤ 1 ГБ на принтер на рік без холодного архіву */
            }
        }
        package DTE_ApplicationService {
            requirement <'FR-05'> faultDetection {
                doc /* Виявлення теплового розгону, зупинки подачі, кінця філаменту, вібрації; сповіщення */
            }
            requirement <'FR-06'> printReport {
                doc /* Звіт друку: тривалість, енергія, філамент, події; передача в журнал */
            }
        }
        package UE_User {
            requirement <'FR-04'> webView {
                doc /* 3D-сцена, температури, прогрес, стан, давність даних > 2 с */
            }
            requirement <'NFR-02'> endToEndLatency {
                doc /* Наскрізна затримка «датчик — подання» ≤ 500 мс для 95 % оновлень */
            }
        }
        package CrossCutting {
            requirement <'FR-07'> dataValidation {
                doc /* Валідація відліків за моделлю типу, журнал якості даних */
            }
            requirement <'FR-08'> roleAccess {
                doc /* Ролі: студент, лаборант, адміністратор */
            }
            requirement <'NFR-06'> channelSecurity {
                doc /* TLS 1.2+ на всіх каналах поза Pi, 0 анонімних з’єднань */
            }
            requirement <'NFR-07'> telemetryIntegrity {
                doc /* Тег HMAC-SHA-256, умова прийому: підроблене, повторене чи застаріле повідомлення не змінює стан (ЛР 4) */
            }
            requirement <'NFR-08'> deviceAuthentication {
                doc /* Взаємний TLS, CN сертифіката — ім’я MQTT, запис лише у власний топік (ЛР 4) */
            }
        }
    }

    // ------------------------------------------------------------------
    // Задоволення вимог (satisfy)
    // ------------------------------------------------------------------
    package Satisfaction {
        private import Structure::*;
        private import Requirements::**;

        satisfy telemetryIngest     by lab.platform.edge;
        satisfy channelReliability  by lab.platform.edge;
        satisfy reportedState       by lab.platform.twin;
        satisfy syncLatency         by lab.platform.dittoConn;
        satisfy scalability         by lab.platform.broker;
        satisfy tieredHistory       by lab.platform.tsdb;
        satisfy storageBudget       by lab.platform.tsdb;
        satisfy faultDetection      by lab.platform.analytics;
        satisfy printReport         by lab.platform.analytics;
        satisfy webView             by lab.platform.web;
        satisfy endToEndLatency     by lab.platform.web;
        satisfy dataValidation      by lab.platform.dittoConn.validator;
        satisfy roleAccess          by lab.platform.security;
        satisfy channelSecurity     by lab.platform.security;
        satisfy telemetryIntegrity  by lab.platform.security;
        satisfy deviceAuthentication by lab.platform.broker;
    }

    // ------------------------------------------------------------------
    // Перевірки (verify)
    // ------------------------------------------------------------------
    package Verification {
        private import Requirements::**;

        verification def TelemetryContractTest  { objective { verify telemetryIngest; } }
        verification def OutageTest             { objective { verify channelReliability; } }
        verification def StateRevisionTest      { objective { verify reportedState; } }
        verification def SyncLatencyTest        { objective { verify syncLatency; } }
        verification def LoadTest               { objective { verify scalability; } }
        verification def RetentionTest          { objective { verify tieredHistory; } }
        verification def StorageSizeTest        { objective { verify storageBudget; } }
        verification def FaultInjectionTest     { objective { verify faultDetection; } }
        verification def ReportFormatTest       { objective { verify printReport; } }
        verification def ViewAcceptanceTest     { objective { verify webView; } }
        verification def EndToEndLatencyTest    { objective { verify endToEndLatency; } }  // Г-01, ЛР 4
        verification def ValidationTest         { objective { verify dataValidation; } }
        verification def AccessControlTest      { objective { verify roleAccess; } }
        verification def SecurityScanTest       { objective { verify channelSecurity; } }
        verification def IntegrityTest          { objective { verify telemetryIntegrity; } }    // ЛР 4
        verification def DeviceAuthTest         { objective { verify deviceAuthentication; } }  // ЛР 4
    }
}
