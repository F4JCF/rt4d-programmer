"""Ajoute des traductions dans les fichiers lang : python tools/i18n_add.py fichier.json
(le fichier contient {"texte français": {"en": "...", "es": "...", ...}})."""
import json
import os
import sys

LANG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rt4dprog", "lang")
add = json.load(open(sys.argv[1], encoding="utf-8"))
for code in sorted({c for v in add.values() for c in v}):
    fn = os.path.join(LANG, code + ".json")
    d = json.load(open(fn, encoding="utf-8"))
    for fr, tr in add.items():
        if code in tr:
            d["strings"][fr] = tr[code]
    json.dump(d, open(fn, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
