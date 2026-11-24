
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QPlainTextEdit, QMessageBox, QVBoxLayout, QCompleter
)
from PySide6.QtCore import Qt
import re
from collections import Counter
from utility import parseVesselIds, sameOwnerVessels, Vessel
from vessel_worker import VESSEL_TIMEOUT
from Options import *


def _vesselLabels(vessels: list[Vessel]) -> dict[int, str]:
    """Return a unique label 'NAME (owner)' per vessel, used in the search list and the reference group.

    If two vessels get the same label, the call sign is added, and if that is not enough, the Fiskeridir ID.
    Vessels without name get no label.
    """
    named = [v for v in vessels if v.name]

    def owner(v):
        return ", ".join(v.owners) or "ukjent eier"

    labels = {v.id: f"{v.name} ({owner(v)})" for v in named}
    for extra in (lambda v: v.callSign or str(v.id), lambda v: str(v.id)):
        count = Counter(labels.values())
        for v in named:
            if count[labels[v.id]] > 1:
                labels[v.id] = f"{v.name} ({owner(v)}, {extra(v)})"
    return labels


def _parseRefText(text: str, idByLabel: dict[str, int]) -> list[int]:
    """Return the vessel IDs in the reference group text.

    A line can be a label 'NAME (owner)' as written by the dialog, 'NAME (ID)', or one or more IDs
    separated by commas or spaces. Duplicates are removed and the order is kept.
    Raises ValueError with the offending text if a line is not a known vessel or a whole number.
    """
    ids = []
    for line in text.splitlines():
        line = line.strip()
        if line in idByLabel:
            found = [idByLabel[line]]
        else:
            m = re.search(r"\((\d+)\)$", line)
            found = [int(m.group(1))] if m else parseVesselIds(line)
        for vid in found:
            if vid not in ids:
                ids.append(vid)
    return ids


#--------------------------------------------------------------
# Dialog for selecting my vessel and the reference group
#--------------------------------------------------------------
class SetupDialog(QDialog):
    """Innstillinger dialog for my vessel and the reference group.

    My vessel is found by searching for the vessel name in the vessel register from the vessels endpoint.
    When a vessel is selected, the reference group is filled with the other vessels of the same owner.
    After OK, the selected values are in myVesselId, myVesselName, myCallSign and refVesselIds.
    """
    def __init__(self, myVesselId: int | None, myVesselName: str, myCallSign: str, refVesselIds: list[int],
                 vessels: list[Vessel] | None, parent=None):
        """Create the fields for my vessel, ID, call sign, owner and reference group, filled with the current values.

        vessels is the vessel register, or None while it is still loading.
        """
        super().__init__(parent)

        # Values returned to the caller when the dialog is accepted
        self.myVesselId = myVesselId
        self.myVesselName = myVesselName
        self.myCallSign = myCallSign
        self.refVesselIds = list(refVesselIds)
        self._vessels = []      # vessel register
        self._byId = {}         # {id: Vessel}
        self._labels = {}       # {label 'NAME (owner)': Vessel}
        self._labelById = {}    # {id: label 'NAME (owner)'}

        self.setWindowTitle("Innstillinger")
        self.setMinimumWidth(420)

        vbox = QVBoxLayout(self)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        vbox.addLayout(form)

        # My vessel, searched by name in the vessel register
        self.myVesselSearch = QLineEdit()
        self.myVesselSearch.setMinimumHeight(30)
        self.myVesselSearch.setStyleSheet(f"QLineEdit {{ background-color: {BG_FIELD_COL}; color: black; }}")
        self.myVesselSearch.setPlaceholderText("Skriv deler av fartøynavnet …")
        self.myVesselSearch.setToolTip("Søk etter fartøynavn og velg fartøyet fra lista")
        self.myVesselSearch.textEdited.connect(self.vesselTextEdited)
        form.addRow("Mitt fartøy:", self.myVesselSearch)

        # Status of the vessel register (loading, failed or number of vessels)
        self.registerStatus = QLabel()
        form.addRow("", self.registerStatus)
        self._form = form       # used to hide the status row when the register is loaded

        # Fiskeridir ID and call sign of the selected vessel (read only)
        self.myVesselIdField = self._readOnlyField("Fiskeridirektoratets fartøy-ID for valgt fartøy")
        form.addRow("Fiskeridir-ID:", self.myVesselIdField)
        self.myCallSignField = self._readOnlyField("Kallesignal for valgt fartøy")
        form.addRow("Kallesignal:", self.myCallSignField)
        self.myOwnerField = self._readOnlyField("Registrert eier av valgt fartøy")
        form.addRow("Eier:", self.myOwnerField)

        # Reference group
        self.refEdit = QPlainTextEdit("\n".join(str(i) for i in refVesselIds))
        self.refEdit.setMinimumHeight(150)
        self.refEdit.setStyleSheet(f"QPlainTextEdit {{ background-color: {BG_FIELD_COL}; color: black; }}")
        self.refEdit.setToolTip("Fartøyene i referansegruppen, ett per linje som «NAVN (eier)».\n"
                                "Du kan også skrive bare Fiskeridir-ID, skilt med komma, mellomrom eller linjeskift")
        form.addRow("Referansegruppe:", self.refEdit)

        # Tells if the reference group was filled from the owner of the selected vessel
        self.refStatus = QLabel()
        self.refStatus.setWordWrap(True)
        self.refStatus.setStyleSheet(f"QLabel {{ color: {API_TEXT_COL}; }}")
        form.addRow("", self.refStatus)

        if myVesselId is not None:
            self.myVesselSearch.setText(myVesselName)       # replaced by 'NAME (owner)' when the register is loaded
        self.showSelectedVessel()
        self.setVessels(vessels)

        info = QLabel("Referansegruppen fylles ut med de andre fartøyene til samme eier\n"
                      "når du velger fartøy, og kan endres etterpå.\n"
                      "Skriv «NAVN (eier)» per linje, eller bare ID-er skilt med komma,\n"
                      "mellomrom eller linjeskift.\n"
                      "Tom referansegruppe betyr alle fartøy som passer med valgt\n"
                      "lengdegruppe, redskap og art.")
        info.setStyleSheet(f"QLabel {{ color: {API_TEXT_COL}; }}")
        vbox.addWidget(info)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Cancel).setText("Avbryt")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        vbox.addWidget(buttons)

    def _readOnlyField(self, toolTip: str) -> QLineEdit:
        """Return a grey read only field."""
        field = QLineEdit()
        field.setMinimumHeight(30)
        field.setReadOnly(True)
        field.setFocusPolicy(Qt.NoFocus)
        field.setStyleSheet("QLineEdit { background-color: #EEEEEE; color: black; }")
        field.setToolTip(toolTip)
        return field

    def setVessels(self, vessels: list[Vessel] | None, errorText: str = ""):
        """Fill the search list from the vessel register. Called again by the main window when loading is done.

        vessels None means still loading, an empty list means the loading failed (errorText tells why).
        Vessels without name are not in the search list.
        """
        self._form.setRowVisible(self.registerStatus, True)
        if vessels is None:
            self.registerStatus.setText(f"Laster fartøyregisteret … (venter opptil {VESSEL_TIMEOUT} s)")
            self.registerStatus.setStyleSheet(f"QLabel {{ color: {API_TEXT_COL}; }}")
            return
        if not vessels:
            self.registerStatus.setText(f"Kunne ikke hente fartøyregisteret. {errorText}\n"
                                        "Lukk og åpne Innstillinger for å prøve igjen.")
            self.registerStatus.setStyleSheet("QLabel { color: #B00020; }")
            return

        # Read the reference group with the old labels before they are replaced
        try:
            refIds = _parseRefText(self.refEdit.toPlainText(), self._idByLabel())
        except ValueError:
            refIds = None       # the user has written something that can not be read, keep the text

        self._vessels = vessels
        self._byId = {v.id: v for v in vessels}
        self._labelById = _vesselLabels(vessels)
        self._labels = {label: self._byId[vid] for vid, label in self._labelById.items()}
        completer = QCompleter(list(self._labels), self)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setFilterMode(Qt.MatchContains)       # "SJØ" also finds "HAVSJØ"
        completer.setMaxVisibleItems(15)
        completer.activated[str].connect(self.vesselSelected)
        self.myVesselSearch.setCompleter(completer)

        self._form.setRowVisible(self.registerStatus, False)
        self.showSelectedVessel()       # the owner is known now
        if self.myVesselId in self._labelById:
            self.myVesselSearch.setText(self._labelById[self.myVesselId])

        # Show 'NAME (owner)' in the reference group
        if refIds is not None:
            self.refEdit.setPlainText(self._refText(refIds))

    def _idByLabel(self) -> dict[str, int]:
        """Return {label: id} for the labels shown in the dialog."""
        return {label: vid for vid, label in self._labelById.items()}

    def vesselSelected(self, label: str):
        """Store the vessel selected in the search list, show it, and fill the reference group from its owner."""
        self.selectVessel(self._labels[label])

    def selectVessel(self, vessel: Vessel):
        """Store and show the vessel, and fill the reference group with the other vessels of the same owner."""
        self.myVesselId, self.myVesselName, self.myCallSign = vessel.id, vessel.name, vessel.callSign
        self.showSelectedVessel()
        self.fillRefFromOwner(vessel)

    def fillRefFromOwner(self, vessel: Vessel):
        """Replace the reference group with the other vessels of the same owner.

        The reference group is empty if the vessel has no registered owner, or the owner has no other vessels.
        """
        owners = ", ".join(vessel.owners)
        others = sameOwnerVessels(vessel, self._vessels)
        self.refEdit.setPlainText(self._refText([v.id for v in others]))
        if not vessel.owners:
            self.refStatus.setText("Fartøyet har ingen registrert eier. Referansegruppen er tom.")
        elif not others:
            self.refStatus.setText(f"{owners} har ingen andre fartøy. Referansegruppen er tom.")
        else:
            self.refStatus.setText(f"Referansegruppen er fylt ut med {len(others)} fartøy fra {owners}.")

    def _refText(self, ids: list[int]) -> str:
        """Return the reference group as one 'NAME (owner)' line per vessel, or only the ID if the name is not known."""
        return "\n".join(self._labelById.get(vid, str(vid)) for vid in ids)

    def vesselTextEdited(self, text: str):
        """Clear the selected vessel when the search text is changed by the user."""
        if self.myVesselId is not None:
            self.myVesselId, self.myVesselName, self.myCallSign = None, "", ""
            self.showSelectedVessel()

    def showSelectedVessel(self):
        """Show the ID, call sign and owner of the selected vessel, empty if none is selected."""
        if self.myVesselId is None:
            self.myVesselIdField.setText("")
            self.myCallSignField.setText("")
            self.myOwnerField.setText("")
        else:
            self.myVesselIdField.setText(str(self.myVesselId))
            self.myCallSignField.setText(self.myCallSign or "–")     # some vessels have no call sign
            vessel = self._byId.get(self.myVesselId)
            self.myOwnerField.setText((", ".join(vessel.owners) or "–") if vessel else "")

    def _findTypedVessel(self) -> Vessel | None:
        """Return the vessel if the search text is a full label or the name of exactly one vessel."""
        text = self.myVesselSearch.text().strip()
        if text in self._labels:
            return self._labels[text]
        matches = [v for v in self._labels.values() if v.name.casefold() == text.casefold()]
        return matches[0] if len(matches) == 1 else None

    def accept(self):
        """Validate the input before the dialog is closed.

        If the vessel name is typed without selecting from the list, the vessel is selected and the
        reference group filled, and the dialog stays open so the reference group can be checked.
        """
        if self.myVesselId is None:
            vessel = self._findTypedVessel()
            if vessel is None:
                QMessageBox.warning(self, "Innstillinger", "Søk etter ditt fartøy og velg det fra lista.")
                return
            self.selectVessel(vessel)
            return

        try:
            refIds = _parseRefText(self.refEdit.toPlainText(), self._idByLabel())
        except ValueError as e:
            QMessageBox.warning(self, "Innstillinger", f"Ukjent fartøy i referansegruppen: «{e}»\n"
                                                       "Velg «NAVN (eier)» slik det ble fylt ut, eller skriv Fiskeridir-ID.")
            return

        self.refVesselIds = refIds
        super().accept()
