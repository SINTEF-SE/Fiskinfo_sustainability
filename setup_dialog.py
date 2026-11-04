
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QPlainTextEdit, QMessageBox, QVBoxLayout, QCompleter
)
from PySide6.QtCore import Qt
import re
from utility import parseVesselIds, sameOwnerVessels, Vessel
from vessel_worker import VESSEL_TIMEOUT
from Options import *


def _vesselLabel(vesselId: int, name: str, callSign: str) -> str:
    """Text shown in the search list. Call sign and ID separate vessels with the same name."""
    return f"{name}  ({callSign or '–'}, {vesselId})"


def _parseRefText(text: str) -> list[int]:
    """Return the vessel IDs in the reference group text.

    A line can be 'NAME (ID)' as written by the dialog, or one or more IDs separated by commas or spaces.
    Duplicates are removed and the order is kept. Raises ValueError with the offending text if an ID is not a whole number.
    """
    ids = []
    for line in text.splitlines():
        m = re.search(r"\((\d+)\)\s*$", line)
        for vid in [int(m.group(1))] if m else parseVesselIds(line):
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
        self._labels = {}       # {label in search list: Vessel}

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
        self.refEdit.setToolTip("Fartøyene i referansegruppen, ett per linje som «NAVN (ID)».\n"
                                "Du kan også skrive bare Fiskeridir-ID, skilt med komma, mellomrom eller linjeskift")
        form.addRow("Referansegruppe:", self.refEdit)

        # Tells if the reference group was filled from the owner of the selected vessel
        self.refStatus = QLabel()
        self.refStatus.setWordWrap(True)
        self.refStatus.setStyleSheet(f"QLabel {{ color: {API_TEXT_COL}; }}")
        form.addRow("", self.refStatus)

        if myVesselId is not None:
            self.myVesselSearch.setText(_vesselLabel(myVesselId, myVesselName, myCallSign))
        self.showSelectedVessel()
        self.setVessels(vessels)

        info = QLabel("Referansegruppen fylles ut med de andre fartøyene til samme eier\n"
                      "når du velger fartøy, og kan endres etterpå.\n"
                      "Skriv «NAVN (ID)» per linje, eller bare ID-er skilt med komma,\n"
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

        self._vessels = vessels
        self._byId = {v.id: v for v in vessels}
        self._labels = {_vesselLabel(v.id, v.name, v.callSign): v for v in vessels if v.name}
        completer = QCompleter(list(self._labels), self)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setFilterMode(Qt.MatchContains)       # "SJØ" also finds "HAVSJØ"
        completer.setMaxVisibleItems(15)
        completer.activated[str].connect(self.vesselSelected)
        self.myVesselSearch.setCompleter(completer)

        self._form.setRowVisible(self.registerStatus, False)
        self.showSelectedVessel()       # the owner is known now

        # Show the names in the reference group, unless the user has written something that can not be read
        try:
            self.refEdit.setPlainText(self._refText(_parseRefText(self.refEdit.toPlainText())))
        except ValueError:
            pass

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
        """Return the reference group as one 'NAME (ID)' line per vessel, or only the ID if the name is not known."""
        lines = []
        for vid in ids:
            vessel = self._byId.get(vid)
            lines.append(f"{vessel.name} ({vid})" if vessel and vessel.name else str(vid))
        return "\n".join(lines)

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
            refIds = _parseRefText(self.refEdit.toPlainText())
        except ValueError as e:
            QMessageBox.warning(self, "Innstillinger", f"Ugyldig ID i referansegruppen: «{e}»\nBruk bare tall.")
            return

        self.refVesselIds = refIds
        super().accept()
