"""Firmware OFFICIEL Radtel (V3.18 et suivantes, testé sur V3.22 / CPS V2.07).

Carte mémoire et séquence d'écriture déterminées par analyse du logiciel
officiel « RT-4D CPS V2.07 » (interopérabilité). L'image est un miroir des
premiers 1 Mo de la flash SPI (mêmes adresses que la radio).

Régions écrites par le CPS officiel, dans cet ordre :
  0x90 réglages     0x002000   1 Ko
  0x91 canaux       0x004000  48 Ko   (1024 × 48 octets)
  0x92 VFO          0x01C000   1 Ko
  0x93 zones        0x01E000 128 Ko   (250 × 520 octets)
  0x94 contacts     0x05E000 208 Ko   (10000 × 21 octets)
  0x95 groupes RX   0x0C6000  20 Ko   (250 × 80 octets)
  0x96 chiffrement  0x0D0000  12 Ko
  0x97 SMS prédéf.  0x0D6000   4 Ko
  0x98 radio FM     0x0F0000   4 Ko
"""

from __future__ import annotations
from .i18n import N_, tr

import struct
from typing import Optional

from .codeplug import (Channel, Contact, GroupList, Settings, Zone, bcd_decode, bcd_encode,
                       fmt_mhz, get_name, put_name)

IMAGE_SIZE = 0x100000

A_CFG = 0x002000
A_CH = 0x004000
A_VFO = 0x01C000
A_ZONE = 0x01E000
A_CONTACT = 0x05E000
A_TGLIST = 0x0C6000
A_ENCRYPT = 0x0D0000
A_SMS = 0x0D6000
A_FM = 0x0F0000

# (région, adresse, nombre de blocs de 1 Ko, libellé) — ordre du CPS officiel
WRITE_REGIONS = [
    (0x90, A_CFG, 1, tr("Réglages")),
    (0x91, A_CH, 48, tr("Canaux")),
    (0x92, A_VFO, 1, "VFO"),
    (0x93, A_ZONE, 128, tr("Zones")),
    (0x94, A_CONTACT, 208, tr("Contacts")),
    (0x95, A_TGLIST, 20, tr("Groupes RX")),
    (0x96, A_ENCRYPT, 12, tr("Chiffrement")),
    (0x97, A_SMS, 4, tr("SMS prédéfinis")),
    (0x98, A_FM, 4, tr("Radio FM")),
]

# Régions acceptées en écriture par le firmware officiel (gestionnaire série du firmware V3.25,
# 0x080189EA) : code -> (adresse SPI, taille). Au premier bloc d'une région, le firmware efface
# toute la région (secteurs de 4 Ko), puis écrit les blocs de 1 Ko reçus.
# Les codes absents de cette liste (0x99, 0x9B, 0xA2…) ne sont PAS gérés par le firmware officiel :
# il réutiliserait alors l'adresse de la région précédente. Ne jamais les envoyer.
RESTORE_REGIONS = [
    (0x40, 0x000000, 0x001000, tr("Calibration")),
    (0x90, 0x002000, 0x001000, tr("Réglages")),
    (0x91, 0x004000, 0x00C000, tr("Canaux")),
    (0x92, 0x01C000, 0x001000, "VFO"),
    (0x93, 0x01E000, 0x020000, tr("Zones")),
    (0x94, 0x05E000, 0x034000, tr("Contacts")),
    (0x95, 0x0C6000, 0x005000, tr("Groupes RX")),
    (0x96, 0x0D0000, 0x003000, tr("Chiffrement")),
    (0x97, 0x0D6000, 0x001000, tr("SMS prédéfinis")),
    (0x98, 0x0F0000, 0x001000, tr("Radio FM")),
    (0x9A, 0x100000, 0x001000, tr("Logo de démarrage")),
    (0x9C, 0x14C000, 0x018000, tr("Table Unicode")),
    (0x9D, 0x164000, 0x024000, tr("Phonèmes")),
    (0x9E, 0x188000, 0x010000, tr("Tables 9E")),
    (0x9F, 0x198000, 0x004000, tr("Tables 9F")),
    (0xA0, 0x19C000, 0x002000, tr("Police ASCII")),
    (0xA1, 0x19E000, 0x0B4000, tr("Police GBK")),
    (0xA3, 0x352000, 0x09E000, tr("Voix")),
    (0xA5, 0x3F0000, 0x010000, tr("Table Unicode 2")),
]
FONT_REGION = 0xA0
FONT_ADDR, FONT_SIZE = 0x19C000, 0x2000


# Blocs lus par le CPS officiel (numéros de Ko) : 522 blocs
READ_BLOCKS = ([8] + list(range(16, 64)) + [112] + list(range(120, 248))
               + list(range(376, 584)) + list(range(792, 812)) + list(range(832, 844))
               + list(range(856, 956)) + list(range(960, 964)))

CH_SIZE, CH_MAX = 48, 1024
ZN_SIZE, ZN_MAX, ZN_CH_MAX = 520, 250, 250
CT_SIZE, CT_MAX = 21, 10000
GL_SIZE, GL_MAX, GL_IDS = 80, 250, 32

# Touches programmables (bloc VFO, réglages n°2 à 0x1C060) — d'après le CPS officiel
A_CFG2 = A_VFO + 0x60
KEY_SLOTS = [                       # (décalage dans A_CFG2, libellé)
    (31, tr("Touche latérale 1 — appui court")),
    (32, tr("Touche latérale 1 — appui long")),
    (33, tr("Touche latérale 2 — appui court")),
    (34, tr("Touche latérale 2 — appui long")),
    (35, tr("Touche alarme — appui court")),
    (36, tr("Touche alarme — appui long")),
] + [(37 + i, tr('Touche {0} — appui long').format(i)) for i in range(10)]

KEY_FUNCTIONS = [
    tr("Aucune fonction"), tr("Écoute analogique (monitor)"), tr("Puissance haute/basse"),
    tr("Double veille"), tr("Priorité émission"), tr("Balayage (scan)"), tr("Rétroéclairage marche/arrêt"),
    tr("Bip de fin d'émission (analogique)"), tr("Radio FM"), tr("Talkaround (sans relais)"),
    tr("Alarme d'urgence"), tr("Mesure de fréquence (fréquencemètre)"), tr("Recherche du sous-ton CTCSS/DCS reçu"),
    tr("Envoi d'un ton (tone)"), tr("Interrogation d'état"), tr("Menu F4JCF (firmware F4JCF ; sinon DMR : écoute à distance)"),
    tr("Balise F4JCF (firmware F4JCF ; sinon DMR : neutralisation à distance)"), tr("Spectre F4JCF (firmware F4JCF ; sinon DMR : destruction à distance)"),
    tr("Veille canaux (firmware F4JCF ; sinon DMR : réactivation à distance)"), tr("Infos terrain (firmware F4JCF ; sinon DMR : détection en ligne)"), tr("Affichage de l'appelé"),
    tr("Bascule AM/FM (réception)"), tr("Spectre analogique"), tr("Niveau de squelch"),
    tr("Pas de fréquence"), tr("Bascule analogique/DMR"), tr("Mode SATER (firmware F4JCF ; sinon canal météo NOAA)"),
    tr("Enregistrer le canal"), tr("Nouveau SMS"), tr("Menu SMS"), tr("Luminosité de l'écran"),
    tr("VOX analogique"), tr("Choix de la zone"), tr("Mode promiscuité (DMR)"),
    tr("Double slot marche/arrêt"), tr("Changement de slot"), tr("Changement de code couleur"),
    tr("Chiffrement DMR marche/arrêt"), tr("Choix du groupe RX"), tr("Aller aux contacts"),
    tr("Choix DTMF"),
]

# Réglages « Menu démarrage » : (clé, zone, décalage, taille, choix ou (min, max), libellé, groupe)
_TIMER = [tr("Arrêt")] + [f"{(i * 5) if i <= 3 else (i - 2) * 15} s" for i in range(1, 43)]
_ONOFF = [tr("Non"), tr("Oui")]
STARTUP_FIELDS = [
    ("logo", "cfg", 16, 1, _ONOFF, tr("Logo au démarrage"), N_("Allumage")),
    ("tone", "cfg", 19, 1, _ONOFF, tr("Bip au démarrage"), N_("Allumage")),
    ("text", "cfg", 20, 1, _ONOFF, tr("Afficher le message d'accueil"), N_("Allumage")),
    ("line", "cfg", 23, 2, (0, 7), tr("Ligne du message (0 = en haut)"), N_("Allumage")),
    ("col", "cfg", 25, 2, (0, 127), tr("Colonne du message (en pixels)"), N_("Allumage")),
    ("work_a", "cfg2", 20, 1, [tr("Fréquence (VFO)"), tr("Canal"), tr("Zone")], tr("Mode de travail voie A"), N_("Au démarrage")),
    ("work_b", "cfg2", 21, 1, [tr("Fréquence (VFO)"), tr("Canal"), tr("Zone")], tr("Mode de travail voie B"), N_("Au démarrage")),
    ("zone_a", "cfg2", 24, 1, "zones", tr("Zone de la voie A"), N_("Au démarrage")),
    ("zone_b", "cfg2", 25, 1, "zones", tr("Zone de la voie B"), N_("Au démarrage")),
    ("disp_a", "cfg2", 22, 1, [tr("Numéro de canal"), tr("Fréquence"), tr("Nom")], tr("Affichage voie A"), N_("Affichage")),
    ("disp_b", "cfg2", 23, 1, [tr("Numéro de canal"), tr("Fréquence"), tr("Nom")], tr("Affichage voie B"), N_("Affichage")),
    ("digits", "cfg", 234, 1, [tr("6 chiffres"), tr("8 chiffres")], tr("Chiffres de la fréquence"), N_("Affichage")),
    ("light", "cfg", 97, 1, ["0", "1", "2", "3", "4"], tr("Luminosité de l'écran"), N_("Affichage")),
    ("light_t", "cfg", 98, 1, _TIMER, tr("Extinction du rétroéclairage"), N_("Affichage")),
    ("contrast", "cfg", 233, 1, (0, 10), tr("Contraste"), N_("Affichage")),
    ("menu_t", "cfg", 101, 1, _TIMER, tr("Sortie automatique des menus"), N_("Affichage")),
    ("grp_disp", "cfg", 404, 1, [tr("Ville de l'appelant"), tr("ID de l'appelant")], tr("Appel de groupe : afficher"), N_("Affichage")),
    ("voice", "cfg", 92, 1, _ONOFF, tr("Annonces vocales"), N_("Sons et voyants")),
    ("beep", "cfg", 93, 1, _ONOFF, tr("Bip des touches"), N_("Sons et voyants")),
    ("carrier", "cfg", 852, 1, _ONOFF, tr("Voyant de porteuse"), N_("Sons et voyants")),
]

# Limites de fréquences (réglages 0x2000, octets 142-161 ; lues par le firmware V3.25 en RAM 0x20002A49).
# 4 plages de 5 octets : type, début (u16, MHz), fin (u16, MHz), bornes incluses.
# Type 1 : émission interdite dans la plage. Type 2 : réception autorisée seulement dans les plages
# de type 2. En plus, le firmware refuse toujours l'émission de 108 à 136 MHz (bande aviation).
LIMIT_OFF = 142
LIMIT_N = 4
LIMIT_TYPES = [tr("Inactive"), tr("Émission interdite"), tr("Réception seulement dans cette plage")]
LIMIT_MHZ = (18, 1000)                 # plage de réception du poste (18-620 et 840-1000 MHz)
LIMIT_UNUSED = (0, 18, 1000)           # valeur d'usine d'une plage inactive
# Émission limitée aux bandes radioamateur 144-146 et 430-440 MHz
HAM_PRESET = [(1, 18, 144), (1, 146, 430), (1, 440, 1000), LIMIT_UNUSED]


def tx_allowed(limits, f: int) -> bool:
    """Reproduit le contrôle d'émission du firmware V3.25 (fonction 0x08005F8C).
    f : fréquence d'émission en unités de 10 Hz (comme dans les canaux)."""
    if 10_800_000 <= f <= 13_600_000:
        return False
    return not any(t == 1 and a * 100_000 <= f <= b * 100_000 for t, a, b in limits)


CONNECT = bytes([0x34, 0x52, 0x05, 0x10, 0x9B])
END = bytes([0x34, 0x52, 0x05, 0xEE, 0x79])
ALL_CALL = bytes([0x02, 0xAA, 0xAA, 0xAA, 0xAA])


def looks_like_stock(contact_head: bytes) -> bool:
    """Signature : le contact n°0 « All Call » (02 AA AA AA AA) à 0x5E000."""
    return contact_head[:5] == ALL_CALL


def zone_default_name(i: int) -> str:
    return 'Zone-{0:03d}'.format(i + 1)


def group_default_name(i: int) -> str:
    return 'TG List-{0:03d}'.format(i + 1)


# Codes DTMF (réglages 0x2000, octet 522) : 20 fiches de 16 octets, 15 caractères ASCII
# (0-9, A-D, *, #) complétés par FF, puis la longueur. Fiches 0-15 = DTMF-01 à DTMF-16 (menu
# « Choix DTMF », envoi au début ou à la fin de l'émission) ; fiches 16-19 = codes de commande à
# distance, reconnus seulement si « Commande DTMF » est en marche (aiguillage 0x08019BA0, V3.25).
DTMF_OFF = 522
DTMF_N = 20
DTMF_LEN = 15
DTMF_CHARS = "0123456789ABCD*#"
DTMF_NAMES = [f"DTMF-{i:02d}" for i in range(1, 17)] + [
    tr("Blocage à distance (Remote Stun)"), tr("Mise hors service (Remote Kill)"),
    tr("Réveil (Wake Up)"), tr("4e commande (écoute à distance ? 60 s)")]


def dtmf_decode(rec: bytes) -> str:
    n = rec[DTMF_LEN]
    if not 0 < n <= DTMF_LEN:
        return ""
    return "".join(chr(c) for c in rec[:n] if chr(c) in DTMF_CHARS)


def dtmf_encode(code: str) -> bytes:
    code = dtmf_clean(code)
    return code.encode("ascii") + b"\xFF" * (DTMF_LEN - len(code)) + bytes([len(code)])


def dtmf_clean(code: str) -> str:
    """Majuscules, caractères DTMF seulement, 15 au plus. Lève ValueError sinon."""
    c = code.strip().upper().replace(" ", "")
    bad = sorted({ch for ch in c if ch not in DTMF_CHARS})
    if bad:
        raise ValueError(tr('caractère(s) non DTMF : {0} (autorisés : 0-9 A-D * #)').format(' '.join(bad)))
    if len(c) > DTMF_LEN:
        raise ValueError(tr('{0} caractères : 15 au plus').format(len(c)))
    return c


class StockCodeplug:
    kind = "stock"
    is_refw = False
    LIMITS = dict(channels=CH_MAX, contacts=CT_MAX, groups=GL_MAX, group_ids=GL_IDS,
                  zones=ZN_MAX, zone_channels=ZN_CH_MAX, zone_scan=False, contact0_fixed=True,
                  keys=True, startup=True, freq_limits=True, radio=True, dtmf=True)

    def __init__(self, image: bytes):
        if len(image) >= IMAGE_SIZE:
            image = bytes(image[:IMAGE_SIZE])
        if len(image) != IMAGE_SIZE or not looks_like_stock(image[A_CONTACT:A_CONTACT + 5]):
            raise ValueError(tr("Ce fichier n'est pas une image du firmware officiel Radtel V3.18+."))
        self.image = bytearray(image)
        self.parse()

    @property
    def has_settings(self) -> bool:
        return self.image[A_CFG + 12:A_CFG + 14] == b"\xCD\xAB"

    # ── lecture ──
    def parse(self):
        img = self.image
        self.channels: dict[int, Channel] = {}
        for i in range(CH_MAX):
            c = Channel.parse(img[A_CH + i * CH_SIZE:A_CH + (i + 1) * CH_SIZE])
            if c:
                if c.contact is not None and c.contact >= CT_MAX:
                    c.contact = None
                self.channels[i] = c
        self.contacts: dict[int, Contact] = {}
        for i in range(CT_MAX):
            r = img[A_CONTACT + i * CT_SIZE:A_CONTACT + (i + 1) * CT_SIZE]
            if r[0] > 2:
                break                      # liste contiguë : fin au premier vide
            dmr_id = 16777215 if i == 0 else bcd_decode(r[1:5])
            self.contacts[i] = Contact(name=get_name(r, 5, 16), ctype=r[0], dmr_id=dmr_id,
                                       raw=bytes(r))
        self.groups: dict[int, GroupList] = {}
        for i in range(GL_MAX):
            r = img[A_TGLIST + i * GL_SIZE:A_TGLIST + (i + 1) * GL_SIZE]
            name = get_name(r, 0, 16)
            ids = []
            for k in range(GL_IDS):
                v = struct.unpack_from("<H", r, 16 + 2 * k)[0]
                if v != 0xFFFF and v in self.contacts:
                    ids.append(v)
            if ids or (name and name != group_default_name(i)):
                self.groups[i] = GroupList(name=name or group_default_name(i), contacts=ids,
                                           raw=bytes(r))
        self.zones: dict[int, Zone] = {}
        for i in range(ZN_MAX):
            r = img[A_ZONE + i * ZN_SIZE:A_ZONE + (i + 1) * ZN_SIZE]
            name = get_name(r, 4, 16)
            chans = []
            for k in range(ZN_CH_MAX):
                v = struct.unpack_from("<H", r, 20 + 2 * k)[0]
                if v == 0xFFFF:
                    break
                if v in self.channels:
                    chans.append(v)
            if chans or (name and name != zone_default_name(i)):
                cur = (struct.unpack_from("<H", r, 0)[0], struct.unpack_from("<H", r, 2)[0])
                self.zones[i] = Zone(name=name or zone_default_name(i), channels=chans,
                                     scan=[True] * len(chans), cur=cur)
        self.keys = [img[A_CFG2 + off] for off, _ in KEY_SLOTS]
        self.startup = {}
        for key, area, off, size, *_ in STARTUP_FIELDS:
            base = A_CFG if area == "cfg" else A_CFG2
            self.startup[key] = int.from_bytes(img[base + off:base + off + size], "little")
        from .radio_menu import RADIO_FIELDS
        self.radio = {(area, off): img[(A_CFG if area == "cfg" else A_CFG2) + off]
                      for _, _, _, area, off, _ in RADIO_FIELDS}
        cfg = img[A_CFG:A_CFG + 0x400]
        self.dtmf = [dtmf_decode(cfg[DTMF_OFF + 16 * i:DTMF_OFF + 16 * (i + 1)]) for i in range(DTMF_N)]
        self.freq_limits = [list(struct.unpack_from("<BHH", cfg, LIMIT_OFF + 5 * i))
                            for i in range(LIMIT_N)]
        self.settings = Settings(radio_id=bcd_decode(cfg[384:388]),
                                 radio_name=get_name(cfg, 76, 16),
                                 startup_message=get_name(cfg, 44, 32))

    # ── écriture ──
    def _contact_order(self) -> list[int]:
        """Ordre des contacts après compactage ; le n°0 (All Call) reste en tête."""
        return sorted(self.contacts)

    def build(self) -> bytes:
        img = bytearray(self.image)
        order = self._contact_order()
        remap = {old: new for new, old in enumerate(order)}

        # contacts (liste contiguë)
        img[A_CONTACT:A_CONTACT + 208 * 1024] = b"\xFF" * (208 * 1024)
        for new, old in enumerate(order):
            c = self.contacts[old]
            r = bytearray(c.raw) if c.raw else bytearray(b"\xFF" * CT_SIZE)
            if new == 0:
                r[0:5] = ALL_CALL
            else:
                r[0] = c.ctype & 3
                r[1:5] = bcd_encode(c.dmr_id)
            put_name(r, 5, c.name, 16)
            img[A_CONTACT + new * CT_SIZE:A_CONTACT + (new + 1) * CT_SIZE] = r

        # canaux
        for i in range(CH_MAX):
            ch = self.channels.get(i)
            if ch is None:
                rec = b"\xFF" * CH_SIZE
            else:
                b = bytearray(ch.encode())
                struct.pack_into("<H", b, 0x11, remap.get(ch.contact, 0) if ch.contact is not None else 0)
                rec = bytes(b)
            img[A_CH + i * CH_SIZE:A_CH + (i + 1) * CH_SIZE] = rec

        # groupes RX
        for i in range(GL_MAX):
            g = self.groups.get(i)
            r = bytearray(g.raw) if g and g.raw else bytearray(b"\xFF" * GL_SIZE)
            r[16:GL_SIZE] = b"\xFF" * (GL_SIZE - 16)
            put_name(r, 0, g.name if g else group_default_name(i), 16)
            if g:
                ids = [remap[c] for c in g.contacts if c in remap][:GL_IDS]
                for k, v in enumerate(ids):
                    struct.pack_into("<H", r, 16 + 2 * k, v)
            img[A_TGLIST + i * GL_SIZE:A_TGLIST + (i + 1) * GL_SIZE] = r

        # zones
        for i in range(ZN_MAX):
            z = self.zones.get(i)
            r = bytearray(b"\xFF" * ZN_SIZE)
            if z and z.channels:
                chans = z.channels[:ZN_CH_MAX]
                ca = z.cur[0] if z.cur[0] in chans else chans[0]
                cb = z.cur[1] if z.cur[1] in chans else chans[0]
            else:
                chans, ca, cb = [], 0, 0
            struct.pack_into("<HH", r, 0, ca, cb)
            put_name(r, 4, z.name if z else zone_default_name(i), 16)
            for k, v in enumerate(chans):
                struct.pack_into("<H", r, 20 + 2 * k, v)
            img[A_ZONE + i * ZN_SIZE:A_ZONE + (i + 1) * ZN_SIZE] = r

        # menu démarrage / affichage
        for key, area, off, size, *_ in STARTUP_FIELDS:
            base = A_CFG if area == "cfg" else A_CFG2
            img[base + off:base + off + size] = int(self.startup[key]).to_bytes(size, "little")

        # réglages des menus du poste (onglet « Réglages radio »)
        for (area, off), val in self.radio.items():
            img[(A_CFG if area == "cfg" else A_CFG2) + off] = val & 0xFF

        # touches programmables
        for (off, _), val in zip(KEY_SLOTS, self.keys):
            img[A_CFG2 + off] = val & 0xFF

        # réglages (seuls les champs gérés sont modifiés)
        s = self.settings
        cfg = bytearray(img[A_CFG:A_CFG + 0x400])
        cfg[384:388] = bcd_encode(s.radio_id)
        put_name(cfg, 76, s.radio_name, 16)
        put_name(cfg, 44, s.startup_message, 32)
        for i, (t, a, b) in enumerate(self.freq_limits):
            struct.pack_into("<BHH", cfg, LIMIT_OFF + 5 * i, t & 0xFF, a & 0xFFFF, b & 0xFFFF)
        for i, code in enumerate(self.dtmf[:DTMF_N]):
            o = DTMF_OFF + 16 * i
            if dtmf_decode(cfg[o:o + 16]) != code:        # fiche inchangée : octets d'origine gardés
                cfg[o:o + 16] = dtmf_encode(code)
        img[A_CFG:A_CFG + 0x400] = cfg
        return bytes(img)

    def commit(self):
        self.image = bytearray(self.build())
        self.parse()

    def save(self, path: str):
        with open(path, "wb") as f:
            f.write(self.build())

    @classmethod
    def load(cls, path: str) -> "StockCodeplug":
        with open(path, "rb") as f:
            return cls(f.read())

    # ── gestion ──
    @staticmethod
    def free_slot(d: dict, maxn: int) -> Optional[int]:
        for i in range(maxn):
            if i not in d:
                return i
        return None

    def delete_channel(self, slot: int):
        self.channels.pop(slot, None)
        for z in self.zones.values():
            z.channels = [c for c in z.channels if c != slot]
            z.scan = [True] * len(z.channels)

    def delete_contact(self, slot: int):
        if slot == 0:
            return                      # « All Call » obligatoire
        self.contacts.pop(slot, None)
        for ch in self.channels.values():
            if ch.contact == slot:
                ch.contact = 0
        for g in self.groups.values():
            g.contacts = [c for c in g.contacts if c != slot]

    def delete_group(self, slot: int):
        self.groups.pop(slot, None)
        for ch in self.channels.values():
            if ch.group == slot:
                ch.group = None

    def delete_zone(self, slot: int):
        self.zones.pop(slot, None)

    def validate(self) -> list[str]:
        pb = []
        if 0 not in self.contacts:
            pb.append(tr("Le contact n°1 « All Call » est obligatoire."))
        for slot, ch in sorted(self.channels.items()):
            lab = tr('Canal {0} « {1} »').format(slot + 1, ch.name)
            for nm, f in (("RX", ch.rx), ("TX", ch.tx)):
                if f and not (1_800_000 <= f <= 100_000_000):
                    pb.append(tr('{0} : fréquence {1} {2} MHz hors plage.').format(lab, nm, fmt_mhz(f)))
            if not ch.rx:
                pb.append(tr('{0} : fréquence RX manquante.').format(lab))
            if ch.group is not None and ch.group >= GL_MAX:
                pb.append(tr('{0} : groupe RX invalide.').format(lab))
        for slot, c in self.contacts.items():
            if slot and not 0 < c.dmr_id <= 16_777_215:
                pb.append(tr('Contact « {0} » : ID DMR invalide ({1}).').format(c.name, c.dmr_id))
        for z in self.zones.values():
            if len(z.channels) > ZN_CH_MAX:
                pb.append(tr('Zone « {0} » : plus de {1} canaux.').format(z.name, ZN_CH_MAX))
        for g in self.groups.values():
            if len(g.contacts) > GL_IDS:
                pb.append(tr('Groupe « {0} » : plus de {1} contacts.').format(g.name, GL_IDS))
        for i, (t, a, b) in enumerate(self.freq_limits):
            if t in (1, 2) and not (LIMIT_MHZ[0] <= a <= b <= LIMIT_MHZ[1]):
                pb.append(tr('Limite de fréquences n°{0} : plage {1}-{2} MHz invalide (début ≤ fin, entre {3} et {4} MHz).').format(i + 1, a, b, LIMIT_MHZ[0], LIMIT_MHZ[1]))
        return pb
