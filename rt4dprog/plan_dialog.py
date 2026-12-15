"""Fenêtre « Importer un plan de fréquences » (Fichier → Importer un plan de fréquences)."""
from __future__ import annotations
from .i18n import tr

import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from . import freqplan as FP
from .codeplug import ANALOG_MODS, fmt_mhz

HELP = (
    tr("Choisissez un fichier de plan de fréquences :<br>"
    "• un export de <b>CHIRP</b> (.csv) ;<br>"
    "• un CSV avec une colonne <i>Fréquence</i> (ou RX, Frequency) et, si vous voulez, <i>Nom</i>, "
    "<i>TX</i> ou <i>Décalage</i>, <i>Sous-ton</i>, <i>Mode</i>, <i>Puissance</i> "
    "(une liste de relais, un tableur exporté en CSV…) ;<br>"
    "• un simple texte : une fréquence par ligne, puis le nom (« 145,500 S20 »).<br>"
    "Les canaux sont ajoutés dans les emplacements <b>libres</b> : aucun canal existant n'est modifié."))


class PlanImportDialog(QDialog):
    def __init__(self, win, cp, start_dir: str):
        super().__init__(win)
        self.cp = cp
        self.plan = None
        self.start_dir = start_dir
        self.setWindowTitle(tr("Importer un plan de fréquences"))
        self.resize(820, 600)
        v = QVBoxLayout(self)
        lab = QLabel(HELP)
        lab.setWordWrap(True)
        lab.setTextFormat(Qt.RichText)
        v.addWidget(lab)
        row = QHBoxLayout()
        self.file = QLineEdit(readOnly=True)
        b = QPushButton(tr("Choisir le fichier…"))
        b.clicked.connect(self.pick)
        row.addWidget(self.file, 1)
        row.addWidget(b)
        v.addLayout(row)
        self.info = QLabel()
        self.info.setWordWrap(True)
        v.addWidget(self.info)
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels([tr("Nom"), tr("RX (MHz)"), tr("TX (MHz)"), tr("Mode"), tr("Ton RX"),
                                              tr("Ton TX"), tr("Émission"), tr("Remarque")])
        self.table.verticalHeader().setDefaultSectionSize(20)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        v.addWidget(self.table, 1)

        f = QFormLayout()
        self.start = QSpinBox()
        self.start.setRange(1, cp.LIMITS["channels"])
        free = cp.free_slot(cp.channels, cp.LIMITS["channels"])
        self.start.setValue((free or 0) + 1)
        self.start.setToolTip(tr("Les canaux vont dans les emplacements libres à partir de ce numéro."))
        f.addRow(tr("À partir du canal n°"), self.start)
        self.zone = QLineEdit()
        self.zone.setMaxLength(16)
        self.zone.setPlaceholderText(tr("vide = pas de zone"))
        f.addRow(tr("Créer la zone"), self.zone)
        self.prefix = QLineEdit()
        self.prefix.setMaxLength(6)
        self.prefix.setPlaceholderText(tr("facultatif, ex. « A06 »"))
        f.addRow(tr("Début des noms"), self.prefix)
        v.addLayout(f)
        self.dup = QCheckBox(tr("Ne pas ajouter une fréquence déjà présente (même RX et même TX)"))
        self.dup.setChecked(True)
        self.high = QCheckBox(tr("Puissance haute quand le plan ne précise pas la puissance"))
        self.rxonly = QCheckBox(tr("« RX seul » pour les canaux hors des bandes radioamateur "
                                "144-146 et 430-440 MHz (aviation, marine, PMR…)"))
        self.rxonly.setChecked(True)
        for w in (self.dup, self.high, self.rxonly):
            w.toggled.connect(self.refresh)
            v.addWidget(w)
        note = QLabel(tr("<i>Pour interdire vraiment l'émission hors bandes, utilisez aussi l'onglet "
                      "Limites de fréquences.</i>"))
        note.setTextFormat(Qt.RichText)
        v.addWidget(note)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.okbtn = bb.button(QDialogButtonBox.Ok)
        self.okbtn.setText(tr("Ajouter au codeplug"))
        self.okbtn.setEnabled(False)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    def options(self) -> FP.ImportOptions:
        return FP.ImportOptions(start=self.start.value(), zone_name=self.zone.text().strip(),
                                skip_duplicates=self.dup.isChecked(),
                                power_high=self.high.isChecked(),
                                rx_only_outside_ham=self.rxonly.isChecked(),
                                name_prefix=(self.prefix.text().strip() + " ")
                                if self.prefix.text().strip() else "")

    def pick(self):
        path, _ = QFileDialog.getOpenFileName(
            self, tr("Plan de fréquences"), self.start_dir,
            tr("Plans de fréquences (*.csv *.txt *.tsv);;Tous les fichiers (*)"))
        if not path:
            return
        self.start_dir = os.path.dirname(path)
        self.file.setText(path)
        try:
            self.plan = FP.read_plan(path)
        except OSError as e:
            self.plan = None
            self.info.setText(tr("<span style='color:#c0392b'>{0}</span>").format(e))
            self.okbtn.setEnabled(False)
            return
        self.refresh()

    def refresh(self):
        p = self.plan
        if p is None:
            return
        existing = {(c.rx, c.tx) for c in self.cp.channels.values()}
        self.table.setRowCount(len(p.entries))
        dups = 0
        for i, e in enumerate(p.entries):
            dup = (e.rx, e.tx) in existing
            dups += dup
            rx_only = e.rx_only or (self.rxonly.isChecked() and not e.ham_tx)
            mode = (ANALOG_MODS[e.modulation] + (tr(" étroit") if e.narrow else "")) if e.analog else "DMR"
            remark = tr("déjà présent") if dup and self.dup.isChecked() else e.note
            cells = [e.name, fmt_mhz(e.rx), fmt_mhz(e.tx), mode, e.rx_tone, e.tx_tone,
                     tr("RX seul") if rx_only else tr("autorisée"), remark]
            for k, txt in enumerate(cells):
                it = QTableWidgetItem(txt)
                if dup and self.dup.isChecked():
                    it.setForeground(QColor("#999999"))
                elif k == 6 and rx_only:
                    it.setForeground(QColor("#b9770e"))
                self.table.setItem(i, k, it)
        self.table.resizeColumnsToContents()
        n = len(p.entries) - (dups if self.dup.isChecked() else 0)
        free = self.cp.LIMITS["channels"] - len(self.cp.channels)
        txt = tr('Format reconnu : <b>{0}</b> — {1} fréquence(s), {2} à ajouter').format(p.fmt, len(p.entries), n)
        txt += tr(' ({0} emplacements libres).').format(free)
        if n > free:
            txt += tr(" <span style='color:#c0392b'>Pas assez de place : la fin du plan ne sera pas ajoutée.</span>")
        if p.warnings:
            txt += tr("<br><span style='color:#b9770e'>") + "<br>".join(p.warnings[:8])
            if len(p.warnings) > 8:
                txt += tr('<br>… et {0} autre(s)').format(len(p.warnings) - 8)
            txt += "</span>"
        self.info.setText(txt)
        self.okbtn.setEnabled(n > 0)
