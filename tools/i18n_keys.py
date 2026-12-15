"""Liste les textes à traduire (premier argument de tr(...)) trouvés dans le code.

    python tools/i18n_keys.py            # affiche le nombre de textes et ceux qui manquent par langue
    python tools/i18n_keys.py --update   # ajoute dans chaque rt4dprog/lang/*.json les textes manquants
                                         # (valeur = texte français, à traduire)
"""
import ast
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def keys() -> list[str]:
    out: dict[str, None] = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "rt4dprog", "*.py"))):
        for n in ast.walk(ast.parse(open(f, encoding="utf-8").read())):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("tr", "N_")
                    and n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)):
                out[n.args[0].value] = None
    sys.path.insert(0, ROOT)
    from rt4dprog.radio_menu import RADIO_FIELDS      # libellés du poste, traduits à l'affichage
    for _, _, label, _, _, choices in RADIO_FIELDS:
        for t in (label, *choices):
            if re.search("[A-Za-zÀ-ÿ]{2}", t) and not re.fullmatch(r"[0-9.: KMms-]+|[0-9A-Za-z .-]*MHz|DTMF-\d+", t):
                out[t] = None
    return list(out)


if __name__ == "__main__":
    ks = keys()
    print(len(ks), "textes")
    for fn in sorted(glob.glob(os.path.join(ROOT, "rt4dprog", "lang", "*.json"))):
        d = json.load(open(fn, encoding="utf-8"))
        st = d.setdefault("strings", {})
        miss = [k for k in ks if k not in st]
        print(os.path.basename(fn), "manquants :", len(miss) if st or not fn.endswith("fr.json") else "-")
        if "--update" in sys.argv and not fn.endswith("fr.json"):
            for k in miss:
                st[k] = k
            json.dump(d, open(fn, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
