"""Traduction de l'interface.

Les textes du code source sont en français ; ils servent de clé. Chaque langue est un
fichier JSON dans rt4dprog/lang/ (ex. « es.json ») :

    {"_name": "Español", "strings": {"Ouvrir…": "Abrir…", ...}}

Pour ajouter une langue : copier « en.json » en « xx.json », traduire les valeurs et changer
« _name » — elle apparaît toute seule dans le menu Langue. Un texte absent d'un fichier reste
en français. Le changement de langue prend effet au redémarrage du programme."""
from __future__ import annotations

import json
import locale
import os

LANG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lang")
DEFAULT = "fr"
FALLBACK = "en"          # langue choisie si celle du système n'est pas disponible

_strings: dict[str, str] = {}
_lang = DEFAULT


def available() -> dict[str, str]:
    """{code: nom de la langue} d'après les fichiers présents."""
    out = {}
    try:
        names = sorted(os.listdir(LANG_DIR))
    except OSError:
        names = []
    for fn in names:
        if fn.endswith(".json"):
            code = fn[:-5]
            try:
                with open(os.path.join(LANG_DIR, fn), encoding="utf-8") as f:
                    out[code] = json.load(f).get("_name", code)
            except (OSError, ValueError):
                pass
    return out


def _system_language(langs) -> str:
    try:
        code = (locale.getlocale()[0] or locale.getdefaultlocale()[0] or "")[:2].lower()
    except Exception:
        code = ""
    if code in langs:
        return code
    return FALLBACK if FALLBACK in langs else DEFAULT


def saved_language() -> str | None:
    try:
        from PySide6.QtCore import QSettings
        v = QSettings("F4JCF", "RT4D-Programmer").value("language", "")
        return str(v) or None
    except Exception:
        return None


def save_language(code: str) -> None:
    from PySide6.QtCore import QSettings
    QSettings("F4JCF", "RT4D-Programmer").setValue("language", code)


def load(code: str | None = None) -> str:
    global _strings, _lang
    langs = available()
    code = code or saved_language() or _system_language(langs)
    if code not in langs:
        code = DEFAULT
    _lang = code
    _strings = {}
    if code != DEFAULT:
        with open(os.path.join(LANG_DIR, code + ".json"), encoding="utf-8") as f:
            _strings = json.load(f).get("strings", {})
    return code


def current() -> str:
    return _lang


def N_(text: str) -> str:
    """Marque un texte à traduire plus tard (clé ou donnée) : renvoie le texte tel quel ;
    l'affichage passe par tr(). Sert aussi à tools/i18n_keys.py pour trouver le texte."""
    return text


def tr(text: str) -> str:
    return _strings.get(text, text)


load()
