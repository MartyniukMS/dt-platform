// Відображення «формат пристрою → модель двійника» (домен DCE → DTE)
// Пристрій (edge-агент принтера) надсилає короткі поля, код стану 0…6 і 0/1 для філаменту;
// перетворення на назви, типи й перелік моделі TM виконується тут, а не в пристрої.
var STATES = ["off", "idle", "heating", "printing", "paused", "finished", "error"];

function mapToDittoProtocolMsg(headers, textPayload, bytePayload, contentType) {
  var m = JSON.parse(textPayload);
  var name = headers["mqtt.topic"].split("/")[1];   // pzks/<name>/verified (ЛР 4: після перевіряльника)
  var features = {
    thermal: { properties: { hotend: m.th, bed: m.tb, chamberTemp: m.tc, chamberHumidity: m.rh } },
    motion:  { properties: { x: m.x, y: m.y, z: m.z, speed: m.v, vibration: m.vib } },
    feeder:  { properties: { flowRate: m.fr, filamentPresent: m.fil === 1 } },
    power:   { properties: { power: m.pw } },
    job:     { properties: { state: STATES[m.st], layer: m.ly, progress: m.pr } },
    sync:    { properties: { seq: m.seq, ts: m.ts } }
  };
  return Ditto.buildDittoProtocolMsg("org.pzks", name, "things", "twin",
    "commands", "merge", "/features",
    { "content-type": "application/merge-patch+json" }, features);
}
