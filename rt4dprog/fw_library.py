"""Flashage depuis RT4D Programmer (idée n°31) : bibliothèque de firmwares, identification,
contrôles avant le flash et journal.

- La bibliothèque est un dossier de l'ordinateur (par défaut « firmwares » dans le dossier des
  sauvegardes) où l'on range les firmwares officiels Radtel et les versions F4JCF.
  Rien n'est téléchargé ni publié : les firmwares F4JCF contiennent le code Radtel.
- Chaque fichier est identifié par son empreinte SHA-256 (liste des versions connues ci-dessous)
  ou, à défaut, par son contenu.
- Chaque flash est noté dans « journal-firmware.txt » (dossier des sauvegardes).
"""

from __future__ import annotations
from .i18n import tr

import datetime
import hashlib
import os
import re
import shutil
from dataclasses import dataclass, field

from . import firmware_pkg as FW
from .protocol import FIRMWARE_MAX_SIZE, RadioError

FLASH_BASE = 0x08002800
FLASH_END = 0x08040000
FW_EXT = (".bin", ".zip", ".exe")

# Versions connues : empreinte SHA-256 de l'image flashée (246 Ko) → (nom, contenu)
KNOWN = {
    "228271fb25d6270065ad773b00c76f113319ea434f12fa3a3173bcf00867d221": (
        tr("F4JCF22 (V3.25, menus FR04)"),
        tr("Mode discret (Menu F4JCF 14) ; stations surveillées (double bip, liste écrite par RT4D Programmer) ; "
        "heure des relevés SATER et des derniers DMR (journal version 2). Menu Version : « F4JCF22 11/2026 ». "
        "Contient F4JCF21.")),
    "2920b897ac109638f464714af06da81bd44af63b81ca73558b4f0f6f7a7f9257": (
        tr("F4JCF21 (V3.25, menus FR04)"),
        tr("Enregistrer une fréquence dans un canal (touche * du Spectre et du Réglage BLU) ; "
        "messages encore en anglais traduits (lot 4). Menu Version : « F4JCF21 11/2026 ». Contient F4JCF20.")),
    "2bdc913496d3ce1214e485b0c97fccc5b777d688093d9321350f0643daadf20f": (
        tr("F4JCF20 (V3.25, menus FR04)"),
        tr("Écran d'appel DMR à 3 lignes fixes : indicatif et prénom, ville et pays, groupe et TG "
        "(plus de durée de parole ni de GID). Menu Version : « F4JCF20 11/2026 ». Contient F4JCF19.")),
    "0a32acfcd11f1832d961d2d45ce1188d310bfc0823119f7239a20397204f7b2c": (
        tr("F4JCF19 (V3.25, menus FR04)"),
        tr("Émission refusée sur 108-137 MHz, 243 MHz et 406 MHz. Menu F4JCF à 13 entrées : Autonomie, "
        "Aide, Réglage BLU, Analyse 121,5, Tonalité (CTCSS/DCS, aussi touche # du Spectre). Carnet SATER "
        "et derniers DMR gardés dans la flash (0x100800). Menu Version : « F4JCF19 11/2026 ». Contient F4JCF18.")),
    "6d6e76e067f3b1c538f1a51f1db653bec13d4dc73d288c85f656d885d892e8ef": (
        tr("F4JCF18 (V3.25, menus FR04)"),
        tr("Balise d'exercice : touche 4 = CW pure (porteuse coupée et rétablie, sans ton FM). "
        "Menu Version : « F4JCF18 11/2026 ». Contient F4JCF17.")),
    "d7674fec3bc9a07c5e3d638dad5426bca8c06379bb91a085d7c8e8502aa5b8c9": (
        tr("F4JCF17 (V3.25, menus FR04)"),
        tr("Écran d'appel DMR : si le groupe n'est pas dans les contacts, « TG 20899 » en 2e ligne au "
        "lieu du nom de l'appelant répété ; numéros de TG jusqu'à 7 chiffres. "
        "Menu Version : « F4JCF17 11/2026 ». Contient F4JCF16.")),
    "b6e13eaa0e8de5472b04d399cf3498315cf7b9ce007df88aa8405dc334bcb151": (
        tr("F4JCF16 (V3.25, menus FR04)"),
        tr("Écran d'appel DMR : l'appelant (Talker Alias, sinon indicatif et nom du carnet) en 1re ligne, "
        "le nom du groupe en 2e ligne, ensemble pendant tout l'appel ; l'ID passe dans la ligne qui "
        "alterne. Menu Version : « F4JCF16 11/2026 ». Contient F4JCF15.")),
    "b029f531289cc8dd2f9330e35117a6bd0e14cb49db568fdf970da0638c2ca6cb": (
        tr("F4JCF15 (V3.25, menus FR04)"),
        tr("Réglages des modes depuis RT4D Programmer (Radio → Réglages des modes F4JCF) : canaux "
        "SATER, valeurs de départ et indicatif de la balise, période du rappel d'indicatif. "
        "Menu Version : « F4JCF15 11/2026 ». Contient F4JCF14.")),
    "a4c0c02904cf7449ebaced9d06419466c26af621dce41d2cd97c59624f10cd56": (
        tr("F4JCF14 (V3.25, menus FR04)"),
        tr("Talker Alias et niveau du signal DMR sur l'écran d'appel, écran « Trames DMR » "
        "(Menu F4JCF 8). Contient aussi F4JCF10 à F4JCF13.")),
}


@dataclass
class FwInfo:
    path: str
    fw: FW.Firmware
    image: bytes                  # image réellement envoyée (complétée à 246 Ko si officielle)
    sha256: str
    kind: str                     # "officiel", "f4jcf", "autre"
    label: str
    details: str = ""
    warnings: list = field(default_factory=list)
    blocking: str = ""            # raison d'un refus (rien ne sera flashé)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _f4jcf_tag(image: bytes) -> str:
    m = re.search(rb"F4JCF ?(\d{2})", image)
    return f"F4JCF{m.group(1).decode()}" if m else ""


def inspect(path: str) -> FwInfo:
    """Charge un firmware et vérifie qu'il peut être flashé. Lève RadioError si illisible."""
    fw = FW.load_firmware(path)
    image = fw.image
    if fw.official and len(image) < FIRMWARE_MAX_SIZE:
        image = bytes(image) + b"\x00" * (FIRMWARE_MAX_SIZE - len(image))
    h = sha256(image)
    warn = []
    blocking = ""
    sp = int.from_bytes(image[0:4], "little")
    reset = int.from_bytes(image[4:8], "little")
    if not (0x20000000 <= sp <= 0x20020000):
        blocking = tr("Pointeur de pile 0x{0:08X} inattendu : ce n'est pas un firmware du RT-4D.").format(sp)
    elif not (FLASH_BASE <= reset < FLASH_END) or not reset & 1:
        blocking = (tr('Adresse de démarrage 0x{0:08X} hors de la zone du firmware (0x08002800-0x0803FFFF) : le poste ne démarrerait pas.').format(reset))
    if h in KNOWN:
        name, details = KNOWN[h]
        kind = "f4jcf" if name.startswith("F4JCF") else "officiel"
        label = tr('Firmware {0}').format(name)
    elif fw.official:
        kind, label, details = "officiel", fw.label, tr("Firmware d'origine Radtel, extrait du paquet officiel.")
    else:
        tag = _f4jcf_tag(image)
        if tag or b"F4JCF" in image:
            kind = "f4jcf"
            label = tr('Firmware {0} (version non répertoriée)').format(tag or 'F4JCF')
            details = tr("Version F4JCF dont l'empreinte n'est pas dans la liste du logiciel.")
            warn.append(tr("Vérifiez que c'est bien la version prévue (nom du fichier, empreinte)."))
        else:
            kind, label, details = "autre", fw.label, tr("Firmware non identifié (REFW ou autre).")
    if kind == "f4jcf" and len(image) != FIRMWARE_MAX_SIZE and not blocking:
        blocking = (tr('Une image F4JCF fait exactement {0} octets (246 Ko) ; celle-ci en fait {1} : fichier incomplet ou abîmé.').format(FIRMWARE_MAX_SIZE, len(image)))
    if kind == "autre" and len(image) < FIRMWARE_MAX_SIZE:
        warn.append(tr('Image de {0} octets : seule cette partie sera écrite (normal pour REFW).').format(len(image)))
    return FwInfo(path, fw, image, h, kind, label, details, warn, blocking)


# ───────────────────────────── bibliothèque ─────────────────────────────

def default_dir(backup_dir: str) -> str:
    return os.path.join(backup_dir, "firmwares")


def list_library(folder: str) -> list[str]:
    if not os.path.isdir(folder):
        return []
    out = [os.path.join(folder, n) for n in os.listdir(folder)
           if n.lower().endswith(FW_EXT) and os.path.isfile(os.path.join(folder, n))]
    return sorted(out, key=lambda p: os.path.getmtime(p), reverse=True)


def add_to_library(path: str, folder: str) -> str:
    os.makedirs(folder, exist_ok=True)
    dest = os.path.join(folder, os.path.basename(path))
    if os.path.abspath(dest) != os.path.abspath(path):
        if os.path.exists(dest):
            with open(dest, "rb") as a, open(path, "rb") as b:
                if a.read() != b.read():
                    raise RadioError(tr('Un autre fichier « {0} » existe déjà dans la bibliothèque.').format(os.path.basename(path)))
        else:
            shutil.copy2(path, dest)
    return dest


# ───────────────────────────── journal ─────────────────────────────

JOURNAL = "journal-firmware.txt"


def journal(folder: str, info: FwInfo, port: str, result: str) -> str:
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, JOURNAL)
    with open(path, "a", encoding="utf-8") as f:
        f.write(tr('{0:%Y-%m-%d %H:%M:%S}  {1}\n  fichier : {2}\n  firmware : {3}\n  SHA-256 : {4}\n  port : {5}\n\n').format(datetime.datetime.now(), result, info.path, info.label, info.sha256, port))
    return path


def last_full_backup(folder: str):
    """(chemin, âge en jours) de la dernière sauvegarde complète de la flash, ou None."""
    if not os.path.isdir(folder):
        return None
    files = [os.path.join(folder, n) for n in os.listdir(folder)
             if n.startswith(("RT4D-flash-complete-", "RT4D-flash-16Mo-")) and n.endswith(".bin")]
    if not files:
        return None
    p = max(files, key=os.path.getmtime)
    age = (datetime.datetime.now().timestamp() - os.path.getmtime(p)) / 86400
    return p, age
