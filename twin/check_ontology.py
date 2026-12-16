"""Перевірка онтології міркувачем HermiT (той самий, що в Protégé).

Запуск з кореня репозиторію: python twin/check_ontology.py
1) онтологія несуперечлива; 2) виведено зворотний зв’язок partOf і транзитивний hasPart;
3) класи онтології збігаються з @type у моделях TM; 4) навмисна помилка (датчик, що є
й принтером) робить онтологію суперечливою.
"""
import json
import tempfile
from pathlib import Path

import rdflib
from owlready2 import (OwlReadyInconsistentOntologyError, World, sync_reasoner)

ROOT = Path(__file__).resolve().parent.parent
TTL = ROOT / "twin" / "ontology.ttl"
NS = "http://example.org/printer#"


def load(extra=""):
    g = rdflib.Graph()
    g.parse(data=TTL.read_text(encoding="utf-8") + extra, format="turtle")
    tmp = Path(tempfile.mkdtemp()) / "ontology.nt"
    g.serialize(tmp, format="nt", encoding="utf-8")
    world = World()
    onto = world.get_ontology("http://example.org/printer").load(fileobj=open(tmp, "rb"), format="ntriples")
    return world, onto, len(g)


def main():
    world, onto, triples = load()
    print(f"Трійок: {triples}; класів: {len(list(onto.classes()))}; "
          f"індивідів: {len(list(onto.individuals()))}")
    with onto:
        sync_reasoner(world, infer_property_values=True, debug=0)
    print("1. Онтологія несуперечлива: так (HermiT)")
    p = world[NS + "printer-1"]
    lab = world[NS + "lab-3d"]
    print(f"2. Виведено: printer-1 partOf {[x.name for x in p.partOf]}")
    print(f"   Виведено транзитивно: lab-3d hasPart "
          f"{sorted(x.name for x in lab.hasPart)}")

    tm_types = set()
    for f in (ROOT / "twin").glob("*.tm.jsonld"):
        d = json.loads(f.read_text(encoding="utf-8"))
        types = d.get("@type", [])
        types = types if isinstance(types, list) else [types]
        tm_types |= {t for t in types if t.startswith("prn:")}
        for prop in d.get("properties", {}).values():
            if str(prop.get("@type", "")).startswith("prn:"):
                tm_types.add(prop["@type"])
    classes = {c.name for c in onto.classes()}
    missing = sorted(t for t in tm_types if t[4:] not in classes)
    print(f"3. Значень @type у моделях TM: {len(tm_types)}; без класу в онтології: "
          f"{missing or 'немає'}")

    bad = f"\n<{NS}th-hotend> a <{NS}Printer3D> .\n"
    world2, onto2, _ = load(bad)
    try:
        with onto2:
            sync_reasoner(world2, debug=0)
        print("4. Навмисна помилка НЕ виявлена")
    except OwlReadyInconsistentOntologyError:
        print("4. Навмисна помилка «th-hotend a Printer3D» → онтологія суперечлива "
              "(Asset і Sensor не перетинаються): виявлено")


if __name__ == "__main__":
    main()
