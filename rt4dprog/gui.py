"""Fenêtre principale de RT4D Programmer."""

from __future__ import annotations
from . import i18n
from .i18n import N_, tr

import datetime
import os
import sys
import traceback

from PySide6.QtCore import (QAbstractTableModel, QModelIndex, QObject, QSettings, Qt, QThread,
                            QTimer, QUrl, Signal)
from PySide6.QtGui import QDesktopServices
from PySide6.QtGui import QAction, QActionGroup, QColor, QFont, QIcon, QKeySequence, QPainter
from PySide6.QtWidgets import (QApplication, QCheckBox, QMenuBar, QProgressDialog, QComboBox, QDialog, QDialogButtonBox,
                               QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QAbstractItemView, QSplitter,
                               QTableView,
                               QMainWindow, QMessageBox, QPlainTextEdit, QProgressBar,
                               QPushButton, QTabWidget, QToolBar, QVBoxLayout, QWidget)

from . import APP_NAME, __version__, csvio
from . import layout as L
from . import addressbook as AB
from . import firmware_pkg as FW
from . import legacy, linux_desktop, protocol, radio_ops, updater
from .codeplug import Codeplug
from .gui_tabs import (ChannelsTab, ContactsTab, DtmfTab, FreqLimitsTab, GroupsTab, KeysTab, RadioMenuTab, SettingsTab, StartupTab,
                       ZonesTab)
from .protocol import Cancelled, RadioError

HELP = tr("""
<h3>RT4D Programmer — mode d'emploi rapide</h3>
<p><b>Ce logiciel programme le Radtel RT-4D</b> avec le <b>firmware officiel Radtel
V3.18 ou plus récent</b> (testé avec les V3.22 et V3.25) ou avec le firmware communautaire
<b>REFW</b> (beta 41 ou plus). Le format est détecté automatiquement.</p>
<h4>Programmer la radio</h4>
<ol>
<li>Branchez le câble USB, allumez la radio <b>normalement</b>, choisissez le port.</li>
<li><b>Radio → Lire la radio</b> (environ 30 s).</li>
<li>Modifiez les canaux, contacts, groupes RX, zones et réglages.</li>
<li><b>Radio → Écrire dans la radio</b>. Le contenu actuel de la radio est d'abord
sauvegardé automatiquement dans le dossier indiqué.</li>
</ol>
<h4>Triangulation SATER (firmware F4JCF)</h4>
<p><b>Outils → Triangulation SATER</b> : recopiez les relevés du carnet du mode SATER (touche # de la
radio : position et azimut). Le point où les relèvements se croisent est calculé et affiché sur une
carte (fond OpenStreetMap si Internet est disponible), avec export KML pour Google Earth.</p>
<h4>Carnet d'adresses DMR</h4>
<p><b>Radio → Carnet d'adresses DMR</b> : téléchargez la base RadioID.net (ou ouvrez un CSV),
cochez les pays voulus puis envoyez. La radio affichera l'indicatif et le nom des stations
qui vous appellent.</p>
<h4>Limites de fréquences (firmware officiel)</h4>
<p>Onglet <b>Limites de fréquences</b> : jusqu'à 4 plages où l'émission est interdite.
Le bouton « Émission limitée aux bandes radioamateur » n'autorise l'émission que de 144 à 146
et de 430 à 440 MHz. Écrivez ensuite dans la radio. Hors de ces bandes, le poste affiche
« Prohibit TX » au lieu d'émettre. « Aucune limite » rétablit le réglage d'usine.</p>
<h4>Réglages radio et calibration (firmware officiel)</h4>
<p>Onglet <b>Réglages radio</b> : les réglages des menus Réglages, Analogique et Numérique du poste,
avec les mêmes choix que dans la radio. Écrivez ensuite dans la radio.</p>
<p><b>Radio → Calibration du poste</b> : lecture et consultation des tables d'usine (rien n'est écrit).
Pour modifier, « Autoriser la modification » demande l'indicatif de l'opérateur et une phrase à
recopier. L'état précédent est enregistré sur l'ordinateur avant chaque écriture, et
« Restaurer une calibration enregistrée » le remet. À ne faire qu'avec un wattmètre et une charge
fictive.</p>
<h4>Police avec accents (firmware officiel)</h4>
<p><b>Radio → Police avec accents</b> : redessine 7 caractères inutilisés de la police du poste en
é è ê à ç î É. L'ancienne police est enregistrée dans le dossier des sauvegardes, et le bouton
« Remettre une police enregistrée » la réinstalle.</p>
<h4>Changer de firmware (mise à jour ou retour arrière)</h4>
<ol>
<li>Faites d'abord une <b>sauvegarde complète</b> (Radio → Sauvegarde complète, environ 6 min).</li>
<li>Menu <b>Firmware → Flasher un firmware</b>. La <b>bibliothèque de firmwares</b> (dossier
« firmwares » des sauvegardes) liste vos firmwares : « Ajouter un firmware… » y range le paquet
officiel Radtel (« RT-4D Upgrade Vx_xx_xxxxxx.zip ») ou une version F4JCF (<code>.bin</code>).
Chaque fichier est identifié (version F4JCF, officiel, autre) avec son empreinte SHA-256 ; un
fichier incomplet ou qui ne démarrerait pas est refusé.</li>
<li>Éteignez la radio, câble branché, puis <b>rallumez-la en maintenant le PTT</b>
(mode bootloader : l'écran reste éteint).</li>
<li>Lancez le flash et ne touchez à rien jusqu'à la fin.</li>
</ol>
<p>Ce logiciel flashe le firmware principal (MCU). Il ne flashe pas le firmware
de la puce DMR. Le firmware est extrait du paquet officiel Radtel sans lancer l'outil Radtel.
Chaque flash est noté dans <code>journal-firmware.txt</code> (dossier des sauvegardes).</p>
<h4>Codes DTMF</h4>
<p>Onglet <b>Codes DTMF</b> : DTMF-01 à DTMF-16 (envoyés selon <i>Mode DTMF</i> et <i>Choix DTMF</i>,
onglet Réglages radio) et les codes de commande à distance, actifs seulement si <i>Commande DTMF</i>
est en marche. Le code de blocage ou de mise hors service reçu bloque le poste jusqu'au code de réveil :
laissez-les vides si vous ne vous en servez pas.</p>
<h4>Réglages des modes F4JCF</h4>
<p><b>Radio → Réglages des modes F4JCF</b> (firmware F4JCF15 ou plus récent) : canaux des touches 1 à 4
du SATER, valeurs de départ et indicatif de la balise, période du rappel d'indicatif. Lisez la radio,
modifiez, écrivez, puis éteignez et rallumez le poste. Le logo de démarrage est conservé.</p>
<h4>Logo de démarrage</h4>
<p><b>Radio → Logo de démarrage</b> : lisez la radio, ouvrez une image (PNG, JPG…), réglez la mise en
place, le contraste, le tramage, ajoutez un texte (« F4JCF ADRASEC 06 »), vérifiez l'aperçu puis écrivez.
L'ancien logo est enregistré sur l'ordinateur avant l'écriture ; les réglages des modes F4JCF sont
conservés. L'affichage se règle dans l'onglet Menu démarrage (« Logo au démarrage »).</p>
<h4>Importer un plan de fréquences</h4>
<p><b>Fichier → Importer un plan de fréquences</b> : un export de CHIRP, une liste de relais ou un
tableur enregistré en CSV (colonne Fréquence, et si vous voulez Nom, TX ou Décalage, Sous-ton…),
ou un simple texte (« 145,500 S20 » par ligne). L'aperçu montre ce qui sera ajouté. Les canaux vont
dans les emplacements libres à partir du numéro choisi, avec une zone si vous lui donnez un nom.
Les fréquences déjà présentes sont sautées, et les canaux hors des bandes radioamateur sont mis en
« RX seul ».</p>
<h4>Sauvegarde Nextcloud</h4>
<p><b>Fichier → Sauvegarde Nextcloud</b> : adresse de votre Nextcloud, utilisateur et
<b>mot de passe d'application</b> (Nextcloud : Paramètres → Sécurité). Le dossier des
sauvegardes (sauvegardes complètes, état de la radio avant chaque écriture, polices), le
codeplug ouvert et les réglages sont envoyés une fois par jour et après chaque nouvelle
sauvegarde. Seuls les nouveaux fichiers partent ; rien n'est effacé sur le serveur.</p>
<h4>Linux</h4>
<p>Si le port est refusé : <code>sudo usermod -aG dialout $USER</code>, puis fermez et rouvrez la session.</p>
""")


# ───────────────────────────── tâches en arrière-plan ─────────────────────────────

class Worker(QObject):
    progress = Signal(int, int, str)
    log = Signal(str)
    done = Signal(bool, object)

    def __init__(self, fn, *args, **kw):
        super().__init__()
        self.fn, self.args, self.kw = fn, args, kw
        self.cancelled = False

    def run(self):
        try:
            res = self.fn(*self.args, progress=lambda a, b, c: self.progress.emit(a, b, c),
                          cancel=lambda: self.cancelled, log=self.log.emit, **self.kw)
            self.done.emit(True, res)
        except (RadioError, Cancelled) as e:
            self.done.emit(False, str(e))
        except Exception as e:
            self.done.emit(False, tr('Erreur inattendue : {0}\n\n{1}').format(e, traceback.format_exc()))


class TaskDialog(QDialog):
    """Fenêtre de progression modale pour une opération radio."""

    def __init__(self, parent, title, fn, *args, cancellable=True, **kw):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(520)
        self.setWindowFlag(Qt.WindowCloseButtonHint, False)
        v = QVBoxLayout(self)
        self.label = QLabel(tr("Démarrage…"))
        self.label.setWordWrap(True)
        v.addWidget(self.label)
        self.bar = QProgressBar()
        v.addWidget(self.bar)
        self.logbox = QPlainTextEdit(readOnly=True)
        self.logbox.setMaximumHeight(140)
        v.addWidget(self.logbox)
        self.btn = QPushButton(tr("Annuler") if cancellable else tr("Patientez…"))
        self.btn.setEnabled(cancellable)
        self.btn.clicked.connect(self.on_btn)
        v.addWidget(self.btn, alignment=Qt.AlignRight)
        self.ok = False
        self.result_value = None
        self.finished_ = False
        self.thread = QThread(self)
        self.worker = Worker(fn, *args, **kw)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self.on_progress)
        self.worker.log.connect(self.on_log)
        self.worker.done.connect(self.on_done)
        self.thread.start()

    def on_progress(self, a, b, label):
        self.bar.setMaximum(max(b, 1))
        self.bar.setValue(a)
        self.label.setText(f"{label} : {a} / {b}")

    def on_log(self, msg):
        self.logbox.appendPlainText(msg)
        if self.parent() and hasattr(self.parent(), "log"):
            self.parent().log(msg)

    def on_done(self, ok, res):
        self.ok, self.result_value, self.finished_ = ok, res, True
        self.thread.quit()
        self.thread.wait()
        self.accept()

    def on_btn(self):
        self.worker.cancelled = True
        self.btn.setEnabled(False)
        self.btn.setText(tr("Annulation…"))

    def reject(self):          # touche Échap
        if not self.finished_:
            self.on_btn()
            return
        super().reject()

    @classmethod
    def run(cls, parent, title, fn, *args, **kw):
        dlg = cls(parent, title, fn, *args, **kw)
        dlg.exec()
        if not dlg.ok:
            QMessageBox.critical(parent, title, str(dlg.result_value))
        return dlg.ok, dlg.result_value


# ───────────────────────────── dialogues ─────────────────────────────

class WriteDialog(QDialog):
    def __init__(self, parent, cp: Codeplug, backup_dir: str):
        super().__init__(parent)
        self.setWindowTitle(tr("Écrire dans la radio"))
        v = QVBoxLayout(self)
        self.checks = {}
        if getattr(cp, "kind", "refw") in ("stock", "legacy"):
            lab = QLabel(tr("Firmware officiel Radtel : comme le logiciel officiel, tout le codeplug "
                         "est écrit (réglages, canaux, zones, contacts, groupes RX…). Les parties "
                         "non gérées ici sont réécrites telles qu'elles ont été lues."))
            lab.setWordWrap(True)
            v.addWidget(lab)
        else:
            v.addWidget(QLabel(tr("Parties à écrire dans la radio :")))
        for s in (L.EDITABLE_SECTIONS if getattr(cp, "kind", "refw") == "refw" else []):
            cb = QCheckBox(L.SECTION_LABELS[s])
            cb.setChecked(True)
            if s == "settings" and not (cp.has_settings and cp.is_refw):
                cb.setChecked(False)
                cb.setEnabled(False)
                cb.setText(cb.text() + tr(" (indisponible : pas de réglages REFW dans ce codeplug)"))
            self.checks[s] = cb
            v.addWidget(cb)
        f = QFormLayout()
        row = QHBoxLayout()
        self.dir = QLineEdit(backup_dir)
        b = QPushButton("…")
        b.clicked.connect(self.pick)
        row.addWidget(self.dir, 1)
        row.addWidget(b)
        f.addRow(tr("Sauvegarde automatique dans"), row)
        v.addLayout(f)
        info = QLabel(tr("Avant d'écrire, le logiciel relit la radio et enregistre son contenu "
                      "actuel (fichier .4rdmf) : vous pourrez toujours revenir en arrière."))
        info.setWordWrap(True)
        v.addWidget(info)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(tr("Écrire"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    def pick(self):
        d = QFileDialog.getExistingDirectory(self, tr("Dossier de sauvegarde"), self.dir.text())
        if d:
            self.dir.setText(d)

    def sections(self):
        if not self.checks:
            return ["all"]
        return [s for s, cb in self.checks.items() if cb.isChecked()]


class FirmwareDialog(QDialog):
    """Flash du firmware : bibliothèque de firmwares, identification et contrôles (idée n°31)."""

    def __init__(self, parent, port: str, last_dir: str, backup_dir: str, settings):
        super().__init__(parent)
        from . import fw_library as FL
        self.FL = FL
        self.setWindowTitle(tr("Flasher un firmware (mise à jour / retour arrière)"))
        self.resize(720, 640)
        self.info = None
        self.last_dir = last_dir
        self.backup_dir = backup_dir
        self.settings = settings
        self.lib_dir = settings.value("fw_library", FL.default_dir(backup_dir))
        v = QVBoxLayout(self)
        warn = QLabel(
            tr("<b>Attention : cette opération remplace le firmware de la radio.</b> "
            "Faites d'abord une sauvegarde complète (menu Radio).<br>"
            "<b>Procédure :</b> 1. éteignez la radio, câble USB branché ; 2. <b>maintenez le PTT</b> "
            "et rallumez-la : l'écran reste éteint (mode bootloader) ; 3. cliquez sur « Flasher » "
            "et ne débranchez rien avant la fin ; 4. éteignez puis rallumez la radio normalement.<br>"
            "Seul le firmware principal (MCU) est flashé, pas celui de la puce DMR."))
        warn.setWordWrap(True)
        warn.setTextFormat(Qt.RichText)
        v.addWidget(warn)
        f = QFormLayout()
        self.port = QComboBox()
        for dev, desc in protocol.list_ports():
            self.port.addItem(f"{dev}  {desc}".strip(), dev)
        i = self.port.findData(port)
        if i >= 0:
            self.port.setCurrentIndex(i)
        f.addRow(tr("Port"), self.port)
        v.addLayout(f)
        v.addWidget(QLabel(tr("<b>Bibliothèque de firmwares</b> (dossier de votre ordinateur) :")))
        self.lib = QListWidget()
        self.lib.currentItemChanged.connect(lambda cur, _old: cur and self.load(cur.data(Qt.UserRole)))
        v.addWidget(self.lib, 1)
        row = QHBoxLayout()
        for text, fn, tip in (
                (tr("Ajouter un firmware…"), self.add_file,
                 tr("Copie un .bin, le zip ou le .exe officiel Radtel dans la bibliothèque")),
                (tr("Flasher un autre fichier…"), self.pick, tr("Choisir un fichier sans l'ajouter")),
                (tr("Ouvrir le dossier"), self.open_dir, self.lib_dir),
                (tr("Site Radtel…"), lambda: QDesktopServices.openUrl(QUrl(FW.RADTEL_DOWNLOAD_PAGE)),
                 FW.RADTEL_DOWNLOAD_PAGE)):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            row.addWidget(b)
        v.addLayout(row)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.RichText)
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        v.addWidget(self.status)
        self.context = QLabel()
        self.context.setWordWrap(True)
        self.context.setTextFormat(Qt.RichText)
        v.addWidget(self.context)
        self.confirm = QCheckBox(tr("J'ai fait une sauvegarde et je comprends le risque."))
        self.confirm.toggled.connect(self.update_ok)
        v.addWidget(self.confirm)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.okbtn = bb.button(QDialogButtonBox.Ok)
        self.okbtn.setText(tr("Flasher"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.show_context()
        self.fill_library()
        self.update_ok()

    @property
    def data(self):
        return self.info.image if self.info and not self.info.blocking else None

    def fill_library(self, select: str = ""):
        self.lib.blockSignals(True)
        self.lib.clear()
        for p in self.FL.list_library(self.lib_dir):
            try:
                inf = self.FL.inspect(p)
                text = f"{inf.label}   —   {os.path.basename(p)}"
            except Exception as e:
                text = tr('{0}   —   illisible : {1}').format(os.path.basename(p), e)
            it = QListWidgetItem(text)
            it.setData(Qt.UserRole, p)
            self.lib.addItem(it)
            if select and os.path.abspath(p) == os.path.abspath(select):
                self.lib.setCurrentItem(it)
        if not self.lib.count():
            it = QListWidgetItem(tr("(vide : cliquez sur « Ajouter un firmware… »)"))
            it.setFlags(Qt.NoItemFlags)
            self.lib.addItem(it)
        elif self.lib.currentItem() is None:
            self.lib.setCurrentRow(0)
        self.lib.blockSignals(False)
        cur = self.lib.currentItem()
        if cur and cur.data(Qt.UserRole):
            self.load(cur.data(Qt.UserRole))

    def show_context(self):
        lines = []
        bk = self.FL.last_full_backup(self.backup_dir)
        if not bk:
            lines.append(tr("<span style='color:#c0392b'>Aucune sauvegarde complète de la flash dans le "
                         "dossier des sauvegardes : faites-en une avant de flasher "
                         "(Radio → Sauvegarde complète).</span>"))
        else:
            p, age = bk
            col = "#27ae60" if age <= 7 else "#b9770e"
            lines.append(tr("<span style='color:{0}'>Dernière sauvegarde complète : {1} (il y a {2:.0f} jour(s)).</span>").format(col, os.path.basename(p), age))
        last = self.settings.value("fw_last_flashed", "")
        if last:
            lines.append(tr('Dernier firmware flashé depuis cet ordinateur : {0}').format(last))
        self.context.setText("<br>".join(lines))

    def add_file(self):
        path = self._ask_file()
        if not path:
            return
        try:
            self.FL.inspect(path)
            dest = self.FL.add_to_library(path, self.lib_dir)
        except Exception as e:
            QMessageBox.warning(self, tr("Bibliothèque de firmwares"), str(e))
            return
        self.fill_library(select=dest)

    def _ask_file(self) -> str:
        path, _ = QFileDialog.getOpenFileName(
            self, tr("Firmware RT-4D"), self.last_dir,
            tr("Firmware RT-4D (*.zip *.exe *.bin *.rar);;Tous les fichiers (*)"))
        if path:
            self.last_dir = os.path.dirname(path)
        return path

    def pick(self):
        path = self._ask_file()
        if path:
            self.lib.clearSelection()
            self.load(path)

    def open_dir(self):
        os.makedirs(self.lib_dir, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.lib_dir))

    def load(self, path: str):
        try:
            self.info = inf = self.FL.inspect(path)
        except Exception as e:
            self.info = None
            self.status.setText(tr("<span style='color:#c0392b'>{0} : {1}</span>").format(os.path.basename(path), e))
            self.update_ok()
            return
        col = "#c0392b" if inf.blocking else "#27ae60"
        txt = (tr("<span style='color:{0}'><b>{1}</b></span> — {2} Ko de code<br>{3}<br>Fichier : {4}<br>SHA-256 : <code>{5}</code>").format(col, inf.label, inf.fw.used_bytes // 1024, inf.details, os.path.basename(path), inf.sha256))
        for w in inf.warnings:
            txt += tr("<br><span style='color:#b9770e'>{0}</span>").format(w)
        if inf.blocking:
            txt += tr("<br><span style='color:#c0392b'><b>Flash refusé :</b> {0}</span>").format(inf.blocking)
        self.status.setText(txt)
        self.update_ok()

    def update_ok(self):
        self.okbtn.setEnabled(bool(self.data) and self.confirm.isChecked() and self.port.count() > 0)


class RestoreDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(tr("Restaurer une sauvegarde complète"))
        v = QVBoxLayout(self)
        lab = QLabel(tr("La sauvegarde de 4 Mo va être réécrite dans la radio (allumée normalement) : "
                     "codeplug, réglages, journal, logo, polices, voix…"))
        lab.setWordWrap(True)
        v.addWidget(lab)
        self.calib = QCheckBox(tr("Restaurer aussi la CALIBRATION (déconseillé, sauf si elle est "
                               "corrompue et que la sauvegarde vient de CETTE radio)"))
        v.addWidget(self.calib)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(tr("Restaurer"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)


class EntriesModel(QAbstractTableModel):
    HEAD = ["ID DMR", tr("Indicatif"), tr("Nom"), tr("Ville"), tr("Région"), tr("Pays")]

    def __init__(self):
        super().__init__()
        self.rows = []

    def set_rows(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 6

    def data(self, index, role=Qt.DisplayRole):
        if role != Qt.DisplayRole or not index.isValid():
            return None
        e = self.rows[index.row()]
        return (e.dmr_id, e.callsign, e.name, e.city, e.state, e.country)[index.column()]

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return self.HEAD[section]
        return None


class AddressBookTab(QWidget):
    """Onglet « Carnet adresse DMR » : base RadioID.net gardée sur le PC, choix des pays, envoi."""

    PRESETS = {
        N_("France seulement"): {"France"},
        N_("France et pays voisins"): {"France", "Italy", "Monaco", "Switzerland", "Belgium",
                                       "Spain", "Germany", "Luxembourg", "Andorra"},
    }

    def __init__(self, main):
        super().__init__()
        self.main = main
        self.entries: list = []
        self.payload = b""
        v = QVBoxLayout(self)
        intro = QLabel(tr("La radio affiche l'indicatif et le nom de la station qui vous appelle en DMR, "
                       "grâce à la base mondiale des identifiants (RadioID.net). Mettez la liste à jour, "
                       "cochez les pays voulus puis envoyez-la à la radio."))
        intro.setWordWrap(True)
        v.addWidget(intro)
        row = QHBoxLayout()
        b = QPushButton(tr("⟳  Mettre à jour la liste (RadioID.net)"))
        b.clicked.connect(self.download)
        row.addWidget(b)
        b = QPushButton(tr("Ouvrir un CSV…"))
        b.clicked.connect(self.open_csv)
        row.addWidget(b)
        row.addStretch()
        self.btn_send = QPushButton(tr("Envoyer à la radio"))
        self.btn_send.setStyleSheet("font-weight: bold;")
        self.btn_send.clicked.connect(self.send)
        row.addWidget(self.btn_send)
        v.addLayout(row)
        self.src = QLabel()
        v.addWidget(self.src)
        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.addWidget(QLabel(tr("Pays à inclure :")))
        prow = QHBoxLayout()
        for name in list(self.PRESETS) + [N_("Tous"), N_("Aucun")]:
            pb = QPushButton(tr(name))
            pb.clicked.connect(lambda _=False, n=name: self.preset(n))
            prow.addWidget(pb)
        lv.addLayout(prow)
        self.cfilter = QLineEdit(placeholderText=tr("Filtrer la liste des pays…"))
        self.cfilter.textChanged.connect(self.filter_countries)
        lv.addWidget(self.cfilter)
        self.list = QListWidget()
        self.list.itemChanged.connect(self.selection_changed)
        lv.addWidget(self.list, 1)
        split.addWidget(left)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        self.search = QLineEdit(placeholderText=tr("Rechercher un indicatif, un nom, un ID ou une ville "
                                                "(parmi les pays cochés)…"))
        self.search.textChanged.connect(lambda: self._search_timer.start(300))
        rv.addWidget(self.search)
        self.model = EntriesModel()
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(True)
        rv.addWidget(self.table, 1)
        split.addWidget(right)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 3)
        v.addWidget(split, 1)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        v.addWidget(self.summary)
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.timeout.connect(self.refresh_table)
        self._loaded = False

    def showEvent(self, e):
        super().showEvent(e)
        if not self._loaded:
            self._loaded = True
            cached = AB.load_cache()
            if cached:
                import datetime
                d = datetime.datetime.fromtimestamp(cached[1]).strftime("%d/%m/%Y à %H:%M")
                self._load(cached[0], tr('Liste RadioID.net mise à jour le {0}').format(d))
            else:
                self.src.setText(tr("Aucune liste sur ce PC : cliquez sur « Mettre à jour la liste »."))
                self.update_summary()

    def _saved_countries(self):
        val = self.main.settings.value("ab_countries", "France")
        return set(v for v in str(val).split("|") if v)

    def _load(self, entries, label):
        self.entries = entries
        nb = f"{len(entries):,}".replace(",", " ")
        self.src.setText(tr('{0} : {1} identifiants.').format(label, nb))
        keep = self._saved_countries()
        self.list.blockSignals(True)
        self.list.clear()
        for name, n in AB.countries(entries):
            it = QListWidgetItem(f"{name}  ({n})")
            it.setData(Qt.UserRole, name)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if name in keep else Qt.Unchecked)
            self.list.addItem(it)
        self.list.blockSignals(False)
        self.selection_changed()

    def download(self):
        ok, res = TaskDialog.run(self.main, tr("Mise à jour de la liste RadioID.net"), AB.download_radioid)
        if ok:
            import datetime
            self._load(res, tr("Liste RadioID.net mise à jour le ")
                       + datetime.datetime.now().strftime("%d/%m/%Y à %H:%M"))
            self.main.log(tr('Liste RadioID.net mise à jour : {0} identifiants.').format(len(res)))

    def open_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Base d'identifiants DMR"), self.main.last_dir(),
                                              tr("CSV (*.csv *.txt);;Tous les fichiers (*)"))
        if not path:
            return
        try:
            self._load(AB.load_csv(path), os.path.basename(path))
        except Exception as e:
            QMessageBox.critical(self, "CSV", str(e))

    def preset(self, name):
        keep = self.PRESETS.get(name)
        self.list.blockSignals(True)
        for i in range(self.list.count()):
            it = self.list.item(i)
            on = name == "Tous" or (keep is not None and it.data(Qt.UserRole) in keep)
            it.setCheckState(Qt.Checked if on else Qt.Unchecked)
        self.list.blockSignals(False)
        self.selection_changed()

    def filter_countries(self, text):
        q = text.strip().lower()
        for i in range(self.list.count()):
            it = self.list.item(i)
            it.setHidden(bool(q) and q not in it.text().lower())

    def checked_countries(self) -> set:
        return {self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())
                if self.list.item(i).checkState() == Qt.Checked}

    def selected(self) -> list:
        keep = self.checked_countries()
        return [e for e in self.entries if (e.country or "(inconnu)") in keep]

    def selection_changed(self, *_):
        if self.entries:
            self.main.settings.setValue("ab_countries", "|".join(sorted(self.checked_countries())))
        self.refresh_table()
        self.update_summary()

    def refresh_table(self):
        rows = self.selected() if self.entries else []
        q = self.search.text().strip().lower()
        if q:
            rows = [e for e in rows if q in e.callsign.lower() or q in e.name.lower()
                    or q in e.city.lower() or q in str(e.dmr_id)]
        self.model.set_rows(rows[:200000])

    def update_summary(self):
        sel = self.selected() if self.entries else []
        self.payload = b""
        if not sel:
            self.summary.setText(tr("Sélectionnez au moins un pays."))
            self.btn_send.setEnabled(False)
            return
        try:
            self.payload = AB.build_payload(sel)
        except RadioError as e:
            self.summary.setText(str(e))
            self.btn_send.setEnabled(False)
            return
        n, minutes = AB.estimate(len(self.payload))
        nb = f"{len(sel):,}".replace(",", " ")
        ko = f"{len(self.payload) // 1024:,}".replace(",", " ")
        self.summary.setText(tr('<b>{0} identifiants</b> à envoyer, {1} Ko — envoi estimé : environ {2} min. Le carnet actuel de la radio sera remplacé.').format(nb, ko, max(1, round(minutes))))
        self.btn_send.setEnabled(True)

    def send(self):
        port = self.main.port_name()
        if not port or not self.payload:
            return
        if QMessageBox.question(self, tr("Carnet d'adresses"),
                                tr("Envoyer ce carnet à la radio ? (radio allumée normalement)")) != QMessageBox.Yes:
            return
        self.main.settings.setValue("port", port)
        ok, _ = TaskDialog.run(self.main, tr("Envoi du carnet d'adresses"), AB.write_addressbook, port,
                               self.payload)
        if ok:
            QMessageBox.information(self, tr("Carnet d'adresses"),
                                    tr("Carnet d'adresses envoyé. Redémarrez la radio si les noms "
                                    "n'apparaissent pas tout de suite."))


class UpdateMenuBar(QMenuBar):
    """Barre de menus : le titre « Mise à jour » passe en orange (gras) quand une version est disponible."""
    ORANGE = QColor("#ff8c1a")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.highlight_menu = None

    def paintEvent(self, e):
        super().paintEvent(e)
        menu = self.highlight_menu
        if menu is None:
            return
        act = menu.menuAction()
        r = self.actionGeometry(act)
        if r.isEmpty():
            return
        p = QPainter(self)
        active = self.activeAction() is act
        p.fillRect(r, QColor(255, 140, 26, 70) if active else self.palette().color(self.backgroundRole()))
        f = QFont(self.font())
        f.setBold(True)
        p.setFont(f)
        p.setPen(self.ORANGE)
        p.drawText(r, Qt.AlignCenter, menu.title().replace("&", ""))
        p.end()


# ───────────────────────────── fenêtre principale ─────────────────────────────

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = QSettings("F4JCF", "RT4D-Programmer")
        self.setMenuBar(UpdateMenuBar(self))
        self.cp = Codeplug()
        self.path: str | None = None
        self.dirty = False
        self.resize(1250, 760)

        tb = QToolBar(tr("Principal"))
        tb.setMovable(False)
        self.addToolBar(tb)
        tb.addWidget(QLabel(tr(" Port : ")))
        self.port = QComboBox()
        self.port.setMinimumWidth(220)
        tb.addWidget(self.port)
        b = QPushButton("↻")
        b.setToolTip(tr("Actualiser la liste des ports"))
        b.clicked.connect(self.refresh_ports)
        tb.addWidget(b)
        tb.addSeparator()
        self.toolbar = tb

        self.tabs = QTabWidget()
        self.t_ch = ChannelsTab()
        self.t_ct = ContactsTab()
        self.t_gl = GroupsTab()
        self.t_zn = ZonesTab()
        self.t_st = SettingsTab()
        self.t_keys = KeysTab()
        self.t_start = StartupTab()
        self.t_lim = FreqLimitsTab()
        self.t_radio = RadioMenuTab()
        self.t_dtmf = DtmfTab()
        self.t_ab = AddressBookTab(self)
        self.logbox = QPlainTextEdit(readOnly=True)
        self.logbox.setFont(QFont("Monospace", 9))
        for t, name in ((self.t_ch, tr("Canaux")), (self.t_ct, tr("Contacts")), (self.t_gl, tr("Groupes RX")),
                        (self.t_zn, tr("Zones")), (self.t_st, "ID DMR"),
                        (self.t_keys, tr("Réglages touches")), (self.t_start, tr("Menu démarrage")),
                        (self.t_radio, tr("Réglages radio")), (self.t_dtmf, tr("Codes DTMF")),
                        (self.t_lim, tr("Limites de fréquences"))):
            self.tabs.addTab(t, name)
            t.changed.connect(self.mark_dirty)
        self.tabs.addTab(self.t_ab, tr("Carnet adresse DMR"))
        self.tabs.addTab(self.logbox, tr("Journal"))
        self.tabs.currentChanged.connect(self.on_tab)

        central = QWidget()
        cv = QVBoxLayout(central)
        cv.setContentsMargins(4, 4, 4, 4)
        self.banner = QLabel()
        self.banner.setWordWrap(True)
        cv.addWidget(self.banner)
        cv.addWidget(self.tabs, 1)
        self.setCentralWidget(central)

        self._menus(tb)
        updater.cleanup_old()
        self.upd = updater.Updater()
        self.upd.checked.connect(self.on_update_checked)
        self.upd.progress.connect(self.on_update_progress)
        self.upd.downloaded.connect(self.on_update_downloaded)
        self._upd_dialog = None
        self._silent_check = False
        if self.act_upd_start.isChecked():
            QTimer.singleShot(4000, lambda: self.upd.check(manual=False))
        # vérification discrète toutes les 6 heures : « Mise à jour » passe en orange sans fenêtre
        self._upd_timer = QTimer(self)
        self._upd_timer.timeout.connect(self._periodic_update_check)
        self._upd_timer.start(6 * 3600 * 1000)
        from .backup import Backup
        self.backup = Backup(self)
        self.backup.status.connect(self.on_backup_status)
        self.refresh_ports()
        self.load_codeplug(self.cp, None)
        self.log(tr('{0} {1} prêt.').format(APP_NAME, __version__))

    # -- menus --
    def _act(self, menu, text, fn, shortcut=None, tb=None):
        a = QAction(text, self)
        a.triggered.connect(fn)
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
        menu.addAction(a)
        if tb is not None:
            tb.addAction(a)
        return a

    def triangulation(self):
        from .triangulation import TriangulationDialog
        if getattr(self, "_tri", None) is None:
            self._tri = TriangulationDialog(self, self.settings)
        self._tri.show()
        self._tri.raise_()

    def _menus(self, tb):
        m = self.menuBar().addMenu(tr("&Fichier"))
        self._act(m, tr("Nouveau codeplug vide"), self.new_file)
        self._act(m, tr("Ouvrir…"), self.open_file, tr("Ctrl+O"))
        self._act(m, tr("Enregistrer"), self.save_file, tr("Ctrl+S"))
        self._act(m, tr("Enregistrer sous…"), self.save_as)
        m.addSeparator()
        self._act(m, tr("Importer des canaux (CSV)…"), lambda: self.import_csv("channels"))
        self._act(m, tr("Exporter les canaux (CSV)…"), lambda: self.export_csv("channels"))
        self._act(m, tr("Importer des contacts (CSV)…"), lambda: self.import_csv("contacts"))
        self._act(m, tr("Exporter les contacts (CSV)…"), lambda: self.export_csv("contacts"))
        self._act(m, tr("Importer un plan de fréquences (CHIRP, liste de relais, texte)…"),
                  self.import_plan)
        m.addSeparator()
        self._act(m, tr("Importer un codeplug d'ancien firmware (V3.17 ou plus ancien)…"),
                  self.import_legacy)
        m.addSeparator()
        self._act(m, tr("Sauvegarde Nextcloud…"), self.backup_dialog)
        self._act(m, tr("Ouvrir le dossier des sauvegardes"), self.open_backup_dir)
        m.addSeparator()
        self._act(m, tr("Quitter"), self.close, tr("Ctrl+Q"))

        m = self.menuBar().addMenu(tr("&Radio"))
        self._act(m, tr("Tester la connexion"), self.test_link, tb=tb)
        self._act(m, tr("Lire la radio"), self.read_radio, tr("Ctrl+R"), tb=tb)
        self._act(m, tr("Écrire dans la radio…"), self.write_radio, tr("Ctrl+W"), tb=tb)
        m.addSeparator()
        self._act(m, tr("Carnet d'adresses DMR (noms des correspondants)…"), self.address_book)
        m.addSeparator()
        self._act(m, tr("Sauvegarde complète de la flash (4 Mo)…"), self.backup_full)
        self._act(m, tr("Sauvegarde de toute la mémoire (16 Mo, environ 25 min)…"), self.backup_full16)
        self._act(m, tr("Restaurer une sauvegarde complète…"), self.restore_full)
        m.addSeparator()
        self._act(m, tr("Calibration du poste (consultation, modification encadrée)…"), self.calibration)
        self._act(m, tr("Réglages des modes F4JCF (SATER, Balise, rappel)…"), self.f4set)
        self._act(m, tr("Logo de démarrage (image de l'allumage)…"), self.logo)
        self._act(m, tr("Journal F4JCF (carnet SATER, derniers DMR)…"), self.journal)
        self._act(m, tr("Stations surveillées (double bip DMR)…"), self.watch)
        m.addSeparator()
        self._act(m, tr("Police avec accents (é è ê à ç î É)…"), self.font_accents)
        self.act_accents = QAction(tr("Accents dans les noms (police avec accents installée)"), self,
                                   checkable=True)
        self.act_accents.setChecked(self.settings.value("accent_names", False, type=bool))
        from . import codeplug as C
        C.ACCENTS = self.act_accents.isChecked()
        self.act_accents.toggled.connect(self.toggle_accents)
        m.addAction(self.act_accents)

        m = self.menuBar().addMenu(tr("F&irmware"))
        self._act(m, tr("Flasher un firmware (mise à jour / retour arrière)…"), self.flash_fw)

        m = self.menuBar().addMenu(tr("&Outils"))
        self._act(m, tr("Triangulation SATER (relevés du carnet, carte)…"), self.triangulation)

        m = self.menuBar().addMenu(tr("&Aide"))
        self._act(m, tr("Mode d'emploi"), self.show_help, "F1")
        m.addSeparator()
        lm = m.addMenu(tr("Langue") + " / Language")
        grp = QActionGroup(self)
        for code, name in i18n.available().items():
            a = lm.addAction(name)
            a.setCheckable(True)
            a.setChecked(code == i18n.current())
            grp.addAction(a)
            a.triggered.connect(lambda _=False, c=code: self.set_language(c))
        m.addSeparator()
        if sys.platform.startswith("linux") and getattr(sys, "frozen", False):
            self._act(m, tr("Ajouter l'icône sur le bureau"), self.linux_shortcut)
            m.addSeparator()
        self._act(m, tr("À propos"), self.about)

        # Mise à jour, à côté de « Aide » (comme CAT Pilot)
        self.menu_upd = self.menuBar().addMenu(tr("Mise à jour"))
        self._act(self.menu_upd, tr("Vérifier les mises à jour…"), lambda: self.upd.check(manual=True))
        self.act_upd_start = QAction(tr("Vérifier au démarrage"), self, checkable=True)
        self.act_upd_start.setChecked(self.settings.value("update_check", "true") == "true")
        self.act_upd_start.toggled.connect(
            lambda on: self.settings.setValue("update_check", "true" if on else "false"))
        self.menu_upd.addAction(self.act_upd_start)
        self._act(self.menu_upd, tr("Voir toutes les versions sur GitHub"), self.open_releases_page)

    def linux_shortcut(self):
        linux_desktop.install(desktop_shortcut=True)
        QMessageBox.information(
            self, tr("Icône"), tr("L'icône RT4D Programmer a été ajoutée sur le bureau et dans le menu "
            "des applications.\n\nSur certains bureaux (GNOME), faites un clic droit sur l'icône "
            "puis « Autoriser le lancement » la première fois."))

    # -- utilitaires --
    def log(self, msg: str):
        self.logbox.appendPlainText(msg)

    def port_name(self) -> str | None:
        p = self.port.currentData()
        if not p:
            QMessageBox.warning(self, tr("Port"), tr("Aucun port série sélectionné. Branchez le câble "
                                "et cliquez sur ↻."))
        return p

    def refresh_ports(self):
        cur = self.port.currentData() or self.settings.value("port", "")
        self.port.clear()
        for dev, desc in protocol.list_ports():
            self.port.addItem(f"{dev}  {desc}".strip(), dev)
        i = self.port.findData(cur)
        if i >= 0:
            self.port.setCurrentIndex(i)

    def backup_dir(self) -> str:
        return self.settings.value("backup_dir",
                                   os.path.join(os.path.expanduser("~"), "RT4D-sauvegardes"))

    def last_dir(self) -> str:
        return self.settings.value("last_dir", os.path.expanduser("~"))

    def set_last_dir(self, path: str):
        self.settings.setValue("last_dir", os.path.dirname(path))

    def mark_dirty(self):
        if getattr(self.cp, "read_only", False):
            return
        self.dirty = True
        self.update_title()

    def update_title(self):
        name = os.path.basename(self.path) if self.path else tr("sans titre")
        self.setWindowTitle(f"{'● ' if self.dirty else ''}{name} — {APP_NAME} {__version__}")

    def update_banner(self):
        cp = self.cp
        if getattr(cp, "kind", "refw") == "stock":
            txt, col = (tr("Firmware officiel Radtel (V3.18 ou plus récent) : lecture et écriture "
                        "disponibles.")), "#1e7e34"
        elif getattr(cp, "kind", "refw") == "legacy":
            txt, col = (tr("Ancien firmware officiel Radtel (V3.17 ou plus ancien) : lecture et "
                        "écriture disponibles, comme avec le logiciel Radtel CPS V1.19.")), "#1e7e34"
        elif not cp.has_settings:
            txt, col = (tr("Codeplug sans réglages radio : vous pouvez préparer canaux, contacts et "
                        "zones, puis les écrire (les réglages de la radio seront conservés).")), "#2c3e50"
        elif cp.is_refw:
            txt, col = tr("Format REFW reconnu : lecture et écriture disponibles."), "#1e7e34"
        else:
            txt, col = (tr("Format REFW NON reconnu (firmware officiel ou REFW ancien) : les données "
                        "affichées peuvent être incohérentes et l'écriture est bloquée. "
                        "Flashez le firmware REFW (menu Firmware).")), "#b03a2e"
        self.banner.setText(txt)
        self.banner.setStyleSheet(f"color: white; background: {col}; padding: 6px; border-radius: 4px;")

    def load_codeplug(self, cp: Codeplug, path):
        self.cp = cp
        self.path = path
        self.dirty = False
        for t in (self.t_ch, self.t_ct, self.t_gl, self.t_zn, self.t_st, self.t_keys, self.t_start,
                  self.t_radio, self.t_dtmf, self.t_lim):
            t.set_codeplug(cp)
        self.update_banner()
        self.update_title()

    def on_tab(self, i):
        w = self.tabs.widget(i)
        if hasattr(w, "refresh"):
            w.refresh()

    def confirm_discard(self) -> bool:
        if not self.dirty:
            return True
        r = QMessageBox.question(self, tr("Modifications non enregistrées"),
                                 tr("Le codeplug a été modifié. Enregistrer avant de continuer ?"),
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        if r == QMessageBox.Save:
            return self.save_file()
        return r == QMessageBox.Discard

    # -- fichiers --
    def new_file(self):
        if self.confirm_discard():
            self.load_codeplug(Codeplug(), None)

    def open_file(self):
        if not self.confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(
            self, tr("Ouvrir un codeplug"), self.last_dir(),
            tr("Codeplugs RT-4D (*.rt4d *.4rdmf *.bin);;Firmware officiel (*.rt4d);;"
            "REFW (*.4rdmf);;Sauvegarde complète (*.bin);;Tous les fichiers (*)"))
        if not path:
            return
        try:
            cp = radio_ops.load_any(path)
            if path.lower().endswith(".bin"):
                path = None          # ne jamais réécrire une sauvegarde complète
        except Exception as e:
            QMessageBox.critical(self, tr("Ouverture"), str(e))
            return
        self.load_codeplug(cp, path)
        self.log(tr('Fichier ouvert : {0}').format(path or 'sauvegarde complète (lecture)'))

    def save_file(self) -> bool:
        if not self.path:
            return self.save_as()
        try:
            self.cp.commit()
            self.cp.save(self.path)
        except Exception as e:
            QMessageBox.critical(self, tr("Enregistrement"), str(e))
            return False
        self.dirty = False
        self.update_title()
        self.log(tr('Enregistré : {0}').format(self.path))
        return True

    def save_as(self) -> bool:
        ext = ".rt4d" if getattr(self.cp, "kind", "refw") in ("stock", "legacy") else ".4rdmf"
        label = tr("Codeplug firmware officiel (*.rt4d)") if ext == ".rt4d" else tr("Codeplug REFW (*.4rdmf)")
        path, _ = QFileDialog.getSaveFileName(self, tr("Enregistrer le codeplug"),
                                              os.path.join(self.last_dir(), "RT4D" + ext), label)
        if not path:
            return False
        if not path.lower().endswith(ext):
            path += ext
        self.path = path
        self.set_last_dir(path)
        return self.save_file()

    def import_csv(self, what):
        path, _ = QFileDialog.getOpenFileName(self, tr("Importer un CSV"), self.last_dir(),
                                              tr("CSV (*.csv *.txt);;Tous les fichiers (*)"))
        if not path:
            return
        r = QMessageBox.question(self, tr("Import CSV"),
                                 tr("Remplacer les éléments existants ?\n\n"
                                 "Oui = remplacer tout, Non = ajouter à la suite."),
                                 QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
        if r == QMessageBox.Cancel:
            return
        try:
            fn = csvio.import_channels if what == "channels" else csvio.import_contacts
            n, warn = fn(self.cp, path, replace=(r == QMessageBox.Yes))
        except Exception as e:
            QMessageBox.critical(self, tr("Import CSV"), str(e))
            return
        self.set_last_dir(path)
        self.load_codeplug(self.cp, self.path)
        self.mark_dirty()
        msg = tr('{0} élément(s) importé(s).').format(n)
        if warn:
            msg += tr("\n\nAvertissements :\n") + "\n".join(warn[:20])
        QMessageBox.information(self, tr("Import CSV"), msg)

    def import_plan(self):
        from . import freqplan
        from .plan_dialog import PlanImportDialog
        dlg = PlanImportDialog(self, self.cp, self.last_dir())
        if dlg.exec() != QDialog.Accepted or not dlg.plan:
            return
        slots, notes = freqplan.apply_plan(self.cp, dlg.plan.entries, dlg.options())
        if hasattr(self.cp, "commit"):
            self.cp.commit()
        self.set_last_dir(dlg.file.text())
        self.load_codeplug(self.cp, self.path)
        self.mark_dirty()
        self.log(tr('Plan de fréquences importé : {0} ({1} canaux)').format(dlg.file.text(), len(slots)))
        msg = tr('{0} canal(aux) ajouté(s)').format(len(slots))
        if slots:
            msg += f" (n° {slots[0] + 1} à {slots[-1] + 1})"
        msg += tr(".\n\nVérifiez les canaux, puis écrivez dans la radio.")
        if notes:
            msg += tr("\n\nRemarques :\n• ") + "\n• ".join(notes[:15])
        QMessageBox.information(self, tr("Plan de fréquences"), msg)

    def set_language(self, code):
        """Enregistre la langue puis relance le programme pour l'appliquer."""
        if code == i18n.current():
            return
        r = QMessageBox.question(
            self, tr("Langue"),
            tr("Le programme doit redémarrer pour appliquer la nouvelle langue. Redémarrer maintenant ?"))
        if r != QMessageBox.Yes:
            i18n.save_language(code)             # appliquée au prochain démarrage
            return
        if not self.confirm_discard():
            return
        i18n.save_language(code)
        self.dirty = False
        import subprocess
        args = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, sys.argv[0]]
        subprocess.Popen(args + sys.argv[1:])
        QApplication.quit()

    def import_legacy(self):
        if getattr(self.cp, "kind", "refw") != "stock":
            QMessageBox.information(
                self, tr("Importer un ancien codeplug"),
                tr("Lisez d'abord la radio mise à jour (firmware officiel V3.18 ou plus récent) : "
                "l'ancien codeplug sera copié dans ce qui a été lu, puis vous pourrez l'écrire."))
            return
        path, _ = QFileDialog.getOpenFileName(
            self, tr("Codeplug d'ancien firmware"), self.last_dir(),
            tr("Codeplug ou sauvegarde (*.rt4d *.bin);;Tous les fichiers (*)"))
        if not path:
            return
        try:
            old = radio_ops.load_any(path)
        except Exception as e:
            QMessageBox.critical(self, tr("Importer un ancien codeplug"), str(e))
            return
        if getattr(old, "kind", "") != "legacy":
            QMessageBox.warning(self, tr("Importer un ancien codeplug"),
                                tr("Ce fichier ne vient pas d'un ancien firmware Radtel "
                                "(V3.17 ou plus ancien). Ouvrez-le avec Fichier > Ouvrir."))
            return
        r = QMessageBox.question(
            self, tr("Importer un ancien codeplug"),
            tr("{0} canaux, {1} contacts, {2} groupes RX et {3} zones vont REMPLACER ceux du codeplug affiché, avec l'ID DMR et le nom de la radio.\n\nLes autres réglages de la radio sont conservés. Continuer ?").format(len(old.channels), len(old.contacts), len(old.groups), len(old.zones)))
        if r != QMessageBox.Yes:
            return
        notes = legacy.convert_into(old, self.cp)
        self.cp.commit()
        self.set_last_dir(path)
        self.load_codeplug(self.cp, self.path)
        self.mark_dirty()
        self.log(tr('Ancien codeplug importé : {0}').format(path))
        for n in notes:
            self.log("  " + n)
        msg = (tr("Import terminé.\n\nVérifiez surtout, canal par canal, la puissance, la largeur de "
               "bande et le balayage : ces réglages de l'ancien firmware ont été convertis au "
               "mieux. Écrivez ensuite dans la radio."))
        if notes:
            msg += tr("\n\nRemarques :\n• ") + "\n• ".join(notes[:15])
        QMessageBox.information(self, tr("Importer un ancien codeplug"), msg)

    def export_csv(self, what):
        default = "canaux.csv" if what == "channels" else "contacts.csv"
        path, _ = QFileDialog.getSaveFileName(self, tr("Exporter en CSV"),
                                              os.path.join(self.last_dir(), default), tr("CSV (*.csv)"))
        if not path:
            return
        (csvio.export_channels if what == "channels" else csvio.export_contacts)(self.cp, path)
        self.set_last_dir(path)
        self.log(tr('Exporté : {0}').format(path))

    # -- radio --
    def test_link(self):
        port = self.port_name()
        if not port:
            return
        self.settings.setValue("port", port)

        def job(progress=None, cancel=None, log=None):
            return radio_ops.identify(port, log=log)
        ok, res = TaskDialog.run(self, tr("Test de connexion"), job)
        if ok:
            self.log(res)
            QMessageBox.information(self, tr("Test de connexion"), res)

    def read_radio(self):
        port = self.port_name()
        if not port or not self.confirm_discard():
            return
        self.settings.setValue("port", port)
        ok, cp = TaskDialog.run(self, tr("Lecture de la radio"), radio_ops.read_codeplug, port)
        if ok:
            self.load_codeplug(cp, None)
            self.dirty = True
            self.update_title()
            self.log(tr('Lecture terminée : {0} canaux, {1} contacts, {2} groupes RX, {3} zones.').format(len(cp.channels), len(cp.contacts), len(cp.groups), len(cp.zones)))
            if getattr(cp, "kind", "refw") == "refw" and not cp.is_refw:
                QMessageBox.warning(self, tr("Format non reconnu"),
                                    tr("Le format de cette radio n'est pas reconnu (firmware ancien ?). "
                                    "Les données affichées peuvent être fausses et l'écriture est "
                                    "bloquée.\n\nPensez à enregistrer ce fichier comme sauvegarde."))

    def write_radio(self):
        port = self.port_name()
        if not port:
            return
        problems = self.cp.validate()
        if problems:
            QMessageBox.warning(self, tr("Codeplug à corriger"),
                                tr("Corrigez d'abord :\n\n• ") + "\n• ".join(problems[:20]))
            return
        dlg = WriteDialog(self, self.cp, self.backup_dir())
        if dlg.exec() != QDialog.Accepted or not dlg.sections():
            return
        self.settings.setValue("backup_dir", dlg.dir.text())
        self.settings.setValue("port", port)
        self.cp.commit()
        ok, res = TaskDialog.run(self, tr("Écriture dans la radio"), radio_ops.write_codeplug,
                                 port, self.cp, dlg.sections(), dlg.dir.text())
        if ok:
            QMessageBox.information(self, tr("Écriture terminée"),
                                    tr("Programmation réussie.\n\nSauvegarde de l'état précédent :\n{0}").format(res))
            self.backup.after_backup()
        self.load_codeplug(self.cp, self.path)
        self.dirty = True
        self.update_title()

    def address_book(self):
        self.tabs.setCurrentWidget(self.t_ab)

    def backup_full16(self):
        if QMessageBox.question(
                self, tr("Sauvegarde de toute la mémoire (16 Mo)"),
                tr("La radio va être lue entièrement (16 Mo), sans rien y écrire. Cela prend environ "
                "25 minutes : laissez la radio allumée et branchée jusqu'à la fin.\n\n"
                "Le fichier obtenu sert aussi de sauvegarde complète ordinaire : Restaurer et "
                "Police avec accents en utilisent les 4 premiers Mo.\n\nContinuer ?")) != QMessageBox.Yes:
            return
        self._backup(16)

    def backup_full(self):
        self._backup(4)

    def _backup(self, mb: int):
        port = self.port_name()
        if not port:
            return
        name = "RT4D-flash-16Mo-" if mb == 16 else "RT4D-flash-complete-"
        path, _ = QFileDialog.getSaveFileName(self, tr('Sauvegarde complète ({0} Mo)').format(mb),
                                              os.path.join(self.backup_dir(), name +
                                                           f"{datetime.datetime.now():%Y-%m-%d}.bin"),
                                              tr("Image binaire (*.bin)"))
        if not path:
            return
        os.makedirs(os.path.dirname(path), exist_ok=True)
        from .protocol import SPI_FULL_KB, SPI_SIZE_KB
        ok, _ = TaskDialog.run(self, tr("Sauvegarde complète (environ %d minutes)") % (25 if mb == 16 else 6),
                               radio_ops.backup_spi, port, path,
                               size_kb=SPI_FULL_KB if mb == 16 else SPI_SIZE_KB)
        if ok:
            QMessageBox.information(self, tr("Sauvegarde"), tr('Sauvegarde complète enregistrée :\n{0}').format(path))
            if os.path.normcase(os.path.abspath(path)).startswith(
                    os.path.normcase(os.path.abspath(self.backup_dir())) + os.sep):
                self.backup.after_backup()
            elif self.backup.configured():
                self.log(tr("Sauvegarde Nextcloud : ce fichier n'est pas dans le dossier des sauvegardes, "
                         "il ne sera pas envoyé."))

    def restore_full(self):
        port = self.port_name()
        if not port:
            return
        path, _ = QFileDialog.getOpenFileName(self, tr("Sauvegarde complète à restaurer"),
                                              self.backup_dir(), tr("Image binaire (*.bin)"))
        if not path:
            return
        with open(path, "rb") as f:
            dump = f.read()
        try:
            radio_ops.restore_regions_from_dump(dump, False)
        except RadioError as e:
            QMessageBox.critical(self, tr("Restauration"), str(e))
            return
        dlg = RestoreDialog(self)
        if dlg.exec() != QDialog.Accepted:
            return
        ok, _ = TaskDialog.run(self, tr("Restauration"), radio_ops.restore_spi, port, dump,
                               dlg.calib.isChecked())
        if ok:
            QMessageBox.information(self, tr("Restauration"), tr("Restauration terminée. Redémarrez la radio."))

    def logo(self):
        from .logo_dialog import LogoDialog
        if getattr(self, "_logo", None) is None:
            self._logo = LogoDialog(self)
        self._logo.show()
        self._logo.raise_()

    def watch(self):
        from .watch_dialog import WatchDialog
        if getattr(self, "_watch", None) is None:
            self._watch = WatchDialog(self)
        self._watch.show()
        self._watch.raise_()

    def journal(self):
        from .journal_dialog import JournalDialog
        if getattr(self, "_journal", None) is None:
            self._journal = JournalDialog(self)
        self._journal.show()
        self._journal.raise_()

    def f4set(self):
        from .f4set_dialog import F4SetDialog
        if getattr(self, "_f4set", None) is None:
            self._f4set = F4SetDialog(self)
        self._f4set.show()
        self._f4set.raise_()

    def calibration(self):
        from .calibration_dialog import CalibrationDialog
        if getattr(self, "_cal", None) is None:
            self._cal = CalibrationDialog(self)
        self._cal.show()
        self._cal.raise_()

    def toggle_accents(self, on: bool):
        from . import codeplug as C
        self.settings.setValue("accent_names", on)
        C.ACCENTS = on
        QMessageBox.information(
            self, tr("Accents dans les noms"),
            (tr("Les noms pourront contenir é è ê à ç î É. Ils ne s'afficheront correctement dans la radio "
             "que si la police avec accents y est installée (Radio → Police avec accents).\n\n"
             "Relisez la radio pour voir les accents des noms déjà enregistrés.") if on else
             tr("Les accents seront retirés des noms écrits dans la radio.")))

    def font_accents(self):
        port = self.port_name()
        if not port:
            return
        box = QMessageBox(self)
        box.setWindowTitle(tr("Police avec accents"))
        box.setTextFormat(Qt.RichText)
        box.setText(
            tr("<b>Police avec accents pour le firmware officiel Radtel</b><br><br>"
            "La police du poste n'a pas d'accents. Cette fonction redessine 7 caractères inutilisés "
            "par les menus :<br>"
            "<code>`</code> → é &nbsp; <code>{</code> → è &nbsp; <code>^</code> → ê &nbsp; "
            "<code>}</code> → à &nbsp; <code>|</code> → ç &nbsp; <code>~</code> → î &nbsp; "
            "<code>\\</code> → É<br><br>"
            "Elle est nécessaire au firmware traduit avec accents (FR03). Sans le firmware FR03, "
            "les menus ne changent pas.<br><br>"
            "Seule la police (8 Ko) est réécrite. L'ancienne police est d'abord enregistrée dans le "
            "dossier des sauvegardes, puis la police écrite est relue et vérifiée.<br>"
            "Radio allumée <b>normalement</b> (pas en mode PTT)."))
        b_inst = box.addButton(tr("Installer les accents"), QMessageBox.AcceptRole)
        b_rest = box.addButton(tr("Remettre une police enregistrée…"), QMessageBox.ActionRole)
        box.addButton(tr("Annuler"), QMessageBox.RejectRole)
        box.exec()
        clicked = box.clickedButton()
        from . import fontpatch as P
        if clicked is b_inst:
            ok, font = TaskDialog.run(self, tr("Lecture de la police"), radio_ops.read_font, port)
            if not ok:
                return
            if P.is_accented(font):
                QMessageBox.information(self, tr("Police"), tr("La radio contient déjà la police avec accents."))
                return
            new = P.build_accented(font)
        elif clicked is b_rest:
            path, _ = QFileDialog.getOpenFileName(
                self, tr("Police ou sauvegarde complète"), self.backup_dir(),
                tr("Police (8 Ko) ou sauvegarde complète (4 Mo) (*.bin);;Tous les fichiers (*)"))
            if not path:
                return
            try:
                new = radio_ops.font_from_file(path)
            except RadioError as e:
                QMessageBox.critical(self, tr("Police"), str(e))
                return
        else:
            return
        ok, res = TaskDialog.run(self, tr("Écriture de la police"), radio_ops.write_font, port, new,
                                 self.backup_dir())
        if ok:
            QMessageBox.information(self, tr("Police"), tr('Police écrite et vérifiée.\n\nÉteignez puis rallumez la radio.\n\nAncienne police enregistrée :\n{0}').format(res))
            self.backup.after_backup()

    def flash_fw(self):
        from . import fw_library as FL
        dlg = FirmwareDialog(self, self.port.currentData(), self.settings.value("fw_dir", self.last_dir()),
                             self.backup_dir(), self.settings)
        if dlg.exec() != QDialog.Accepted or not dlg.data:
            return
        self.settings.setValue("fw_dir", dlg.last_dir)
        port = dlg.port.currentData()
        info = dlg.info
        self.log(tr('Flash : {0} — {1} — SHA-256 {2}').format(info.label, info.path, info.sha256))
        ok, _ = TaskDialog.run(self, tr("Flash du firmware"), protocol.flash_firmware, port, info.image,
                               cancellable=False)
        try:
            FL.journal(self.backup_dir(), info, port, tr("flash réussi") if ok else tr("flash ÉCHOUÉ"))
        except OSError as e:
            self.log(tr('Journal des firmwares impossible : {0}').format(e))
        if ok:
            self.settings.setValue("fw_last_flashed",
                                   f"{info.label} ({os.path.basename(info.path)}), "
                                   f"le {datetime.datetime.now():%d/%m/%Y à %H:%M}")
            extra = (tr("\n\nAu redémarrage, vérifiez le menu Version et la touche du Menu F4JCF.")
                     if info.kind == "f4jcf" else "")
            QMessageBox.information(self, tr("Firmware"), tr("Firmware flashé avec succès.\n\nÉteignez puis "
                                    "rallumez la radio normalement.") + extra)

    # -- mises à jour (même fonctionnement que CAT Pilot) --
    def set_update_flag(self, available, version=""):
        """Titre « Mise à jour » en orange tant qu'une nouvelle version attend."""
        self.menuBar().highlight_menu = self.menu_upd if available else None
        self.menu_upd.menuAction().setToolTip(tr('Nouvelle version disponible : {0}').format(version) if available else "")
        self.menuBar().update()

    def _periodic_update_check(self):
        if self.act_upd_start.isChecked():
            self._silent_check = True
            self.upd.check(manual=False)

    def open_releases_page(self):
        QDesktopServices.openUrl(QUrl(updater.PAGE))

    def on_update_checked(self, info, manual):
        silent, self._silent_check = self._silent_check, False
        if isinstance(info, Exception):
            self.log(tr('Vérification des mises à jour impossible : {0}').format(info))
            if manual:
                QMessageBox.warning(self, tr("Mise à jour"),
                                    tr('Impossible de vérifier les mises à jour.\n\n{0}').format(info))
            return
        if not updater.is_newer(info["version"]):
            self.set_update_flag(False)
            if manual:
                QMessageBox.information(self, tr("Mise à jour"),
                                        tr('Vous avez déjà la dernière version ({0}).').format(__version__))
            return
        self.set_update_flag(True, info["version"])
        self.log(tr('Nouvelle version disponible : {0}').format(info['version']))
        if silent and not manual:
            return
        if not manual and self.settings.value("update_skip", "") == info["version"]:
            return
        notes = info["notes"].strip()
        if len(notes) > 900:
            notes = notes[:900] + "…"
        box = QMessageBox(self)
        box.setWindowTitle(tr("Mise à jour disponible"))
        box.setText(tr('<b>RT4D Programmer {0}</b> est disponible (vous avez la {1}).').format(info['version'], __version__))
        box.setInformativeText((notes + "\n\n" if notes else "") +
                               (tr("Le logiciel sera fermé, mis à jour puis relancé automatiquement.")
                                if updater.can_self_update() and info.get("url") else
                                tr("La page de téléchargement va s'ouvrir.")))
        b_now = box.addButton(tr("Mettre à jour maintenant"), QMessageBox.AcceptRole)
        box.addButton(tr("Plus tard"), QMessageBox.RejectRole)
        b_skip = box.addButton(tr("Ignorer cette version"), QMessageBox.DestructiveRole) if not manual else None
        box.setDefaultButton(b_now)
        box.exec()
        if b_skip is not None and box.clickedButton() is b_skip:
            self.settings.setValue("update_skip", info["version"])
            return
        if box.clickedButton() is not b_now:
            return
        if not updater.can_self_update() or not info.get("url"):
            self.open_releases_page()
            return
        if not self.confirm_discard():
            return
        self._upd_dialog = QProgressDialog(tr('Téléchargement de RT4D Programmer {0}…').format(info['version']),
                                           tr("Annuler"), 0, 100, self)
        self._upd_dialog.setWindowTitle(tr("Mise à jour"))
        self._upd_dialog.setWindowModality(Qt.WindowModal)
        self._upd_dialog.setMinimumDuration(0)
        self._upd_dialog.canceled.connect(self.upd.cancel)
        self._upd_dialog.setValue(0)
        self.upd.download(info)

    def on_update_progress(self, done, total):
        dlg = self._upd_dialog
        if dlg and total:
            dlg.setLabelText(tr('Téléchargement… {0:.1f} / {1:.1f} Mo').format(done / 1000000.0, total / 1000000.0))
            dlg.setValue(min(99, int(done * 100 / total)))

    def on_update_downloaded(self, path):
        if self._upd_dialog:
            self._upd_dialog.reset()
            self._upd_dialog = None
        if isinstance(path, Exception):
            if "annulé" not in str(path):
                if QMessageBox.question(self, tr("Mise à jour"),
                                        tr('Le téléchargement a échoué.\n\n{0}\n\nOuvrir la page de téléchargement ?').format(path)) == QMessageBox.Yes:
                    self.open_releases_page()
            return
        try:
            updater.install_and_restart(path)
        except Exception as e:
            QMessageBox.warning(self, tr("Mise à jour"), tr("L'installation n'a pas pu démarrer.\n\n{0}").format(e))
            return
        self.dirty = False
        self.log(tr("Mise à jour : redémarrage de RT4D Programmer…"))
        QApplication.quit()

    # -- sauvegarde Nextcloud --
    def backup_dialog(self):
        from .backup_dialog import BackupDialog
        BackupDialog(self).exec()

    def open_backup_dir(self):
        d = self.backup_dir()
        os.makedirs(d, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(d))

    def on_backup_status(self, msg: str):
        self.statusBar().showMessage(msg, 15000)
        if not msg.endswith("…"):
            self.log(msg)

    def show_help(self):
        box = QMessageBox(self)
        box.setWindowTitle(tr("Mode d'emploi"))
        box.setTextFormat(Qt.RichText)
        box.setText(HELP)
        box.exec()

    def about(self):
        QMessageBox.about(self, tr("À propos"), tr("<h3>{0} {1}</h3>\n<p>Programmation du Radtel RT-4D (firmware REFW) sous Windows et Linux.</p>\n<p>Réalisé pour F4JCF. Licence GPL v3.</p>\n<p>Protocole série d'après les outils de Dual Tachyon (licence Apache 2.0).\nCarte mémoire du codeplug documentée par le projet RT4D Editor (jcalado).</p>\n<p><b>Aucune garantie</b> : faites toujours une sauvegarde avant d'écrire ou de flasher.</p>").format(APP_NAME, __version__))

    def closeEvent(self, ev):
        if self.confirm_discard():
            ev.accept()
        else:
            ev.ignore()


def main():
    if "--installer-menu" in sys.argv:          # utilisé par install.sh (Linux)
        linux_desktop.install(desktop_shortcut="--bureau" in sys.argv)
        print(tr("RT4D Programmer : icône et entrée de menu installées."))
        return
    if sys.platform.startswith("linux") and getattr(sys, "frozen", False):
        linux_desktop.install()                   # icône + menu des applications
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setDesktopFileName(linux_desktop.APP_ID)
    app.setStyle("Fusion")
    from PySide6.QtCore import QLibraryInfo, QTranslator
    qt_tr = QTranslator(app)          # boutons standard de Qt (Oui/Non, Annuler, boîtes de fichiers…)
    if i18n.current() != i18n.DEFAULT and qt_tr.load(
            "qtbase_" + i18n.current(), QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(qt_tr)
    icon = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(__file__))), "icon.png")
    if os.path.exists(icon):
        app.setWindowIcon(QIcon(icon))
    w = MainWindow()
    w.show()
    sys.exit(app.exec())
