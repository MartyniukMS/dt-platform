"""Перевірка трасовності моделі model.sysml: збіг ідентифікаторів вимог із
docs/requirements.md, покриття трасами Cт (5) і перевірками Cв (6)."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
model = (ROOT / "model" / "model.sysml").read_text(encoding="utf-8")
docs = (ROOT / "docs" / "requirements.md").read_text(encoding="utf-8")

reqs = dict(re.findall(r"requirement\s+<'([A-Z]+-\d+)'>\s+(\w+)", model))   # id -> ім’я
name_to_id = {name: rid for rid, name in reqs.items()}
satisfy = re.findall(r"satisfy\s+(\w+)\s+by\s+([\w.]+)\s*;", model)
verify = re.findall(r"verification def\s+(\w+)\s*\{\s*objective\s*\{\s*verify\s+(\w+)", model)
doc_ids = set(re.findall(r"^\| ((?:FR|NFR)-\d+) \|", docs, flags=re.M))

traced = {name_to_id[r]: by for r, by in satisfy if r in name_to_id}
verified = {name_to_id[r]: test for test, r in verify if r in name_to_id}

R = len(reqs)
ct = len(traced) / R * 100
cv = len(verified) / R * 100

print(f"{'Вимога':<8}{'satisfy by':<38}{'verify'}")
for rid in sorted(reqs, key=lambda x: (x.split('-')[0], int(x.split('-')[1]))):
    print(f"{rid:<8}{traced.get(rid, '—'):<38}{verified.get(rid, '—')}")
print()
print(f"|R| = {R}; |Rт| = {len(traced)}; |Rв| = {len(verified)}")
print(f"Cт = {len(traced)}/{R} · 100 % = {ct:.0f} %")
print(f"Cв = {len(verified)}/{R} · 100 % = {cv:.0f} %")
missing = doc_ids - set(reqs)
extra = set(reqs) - doc_ids
print(f"Ідентифікатори збігаються з requirements.md: {'так' if not missing and not extra else 'НІ'}"
      + (f" (немає в моделі: {sorted(missing)}; зайві: {sorted(extra)})" if missing or extra else ""))
sys.exit(0 if ct == cv == 100 and not missing and not extra else 1)
