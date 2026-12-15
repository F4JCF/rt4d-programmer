import json
import os
import re

from rt4dprog import i18n

PLACEHOLDER = re.compile(r"\{[^{}]*\}|%[-+0-9.]*[sdrfgx]")
CODES = ("en", "es", "it", "de")


def _load(code):
    with open(os.path.join(i18n.LANG_DIR, code + ".json"), encoding="utf-8") as f:
        return json.load(f)


def test_languages_available():
    langs = i18n.available()
    assert set(langs) >= {"fr", "en", "es", "it", "de"}
    assert langs["es"] == "Español"


def test_placeholders_match_source():
    for code in CODES:
        for fr, t in _load(code)["strings"].items():
            assert sorted(PLACEHOLDER.findall(fr)) == sorted(PLACEHOLDER.findall(t)), (code, fr[:60])


def test_all_keys_translated():
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "tools"))
    import i18n_keys
    keys = i18n_keys.keys()
    for code in CODES:
        st = _load(code)["strings"]
        missing = [k for k in keys if k not in st
                   and re.search("[A-Za-zÀ-ÿ]{3}", re.sub(r"MHz|kHz|Hz|min|CSV|KML|GPX|[0-9]", "", k))
                   and not k.startswith(("<span", "[Desktop", "@echo", ":attente", "while ", "set ", "ping ",
                                         "Ctrl", "F4JCF", "VHF", "UHF", "Basic", "dd/MM", "RT4D"))]
        # les textes sans traduction sont des termes identiques dans toutes les langues
        assert len(missing) < 15, (code, missing)


def test_switch_and_fallback():
    try:
        assert i18n.load("es") == "es"
        assert i18n.tr("Ouvrir…") != "Ouvrir…"
        assert i18n.tr("texte inconnu") == "texte inconnu"
        assert i18n.load("xx") == "fr"                       # langue inexistante -> français
        assert i18n.tr("Ouvrir…") == "Ouvrir…"
    finally:
        i18n.load("fr")
