
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QPlainTextEdit, QMessageBox, QVBoxLayout
)
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtCore import QRegularExpression, Qt
import os
from utility import parseVesselIds, getVesselName, getVesselCallSign
from Options import *


#--------------------------------------------------------------
# Dialog for selecting my vessel and the reference group
#--------------------------------------------------------------
class SetupDialog(QDialog):
    """Innstillinger dialog for my vessel and the reference group.

    After OK, the selected values are in myVesselId and refVesselIds.
    """
    def __init__(self, myVesselId: int | None, refVesselIds: list[int], parent=None):
        """Create the fields for my vessel, vessel name and reference group, filled with the current values."""
        super().__init__(parent)

        # Values returned to the caller when the dialog is accepted
        self.myVesselId = myVesselId
        self.refVesselIds = list(refVesselIds)
        #self.callSign = callSign

        self.setWindowTitle("Innstillinger")
        self.setMinimumWidth(420)

        vbox = QVBoxLayout(self)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        vbox.addLayout(form)

        # My vessel
        self.myVesselEdit = QLineEdit("" if myVesselId is None else str(myVesselId))
        self.myVesselEdit.setMinimumHeight(30)
        self.myVesselEdit.setStyleSheet(f"QLineEdit {{ background-color: {BG_FIELD_COL}; color: black; }}")
        self.myVesselEdit.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{1,12}")))   # digits only
        self.myVesselEdit.setToolTip("Fiskeridirektoratets fartøy-ID for ditt fartøy")
        form.addRow("Mitt fartøy (Fiskeridir-ID):", self.myVesselEdit)

        # Vessel name for my vessel, looked up in VESSEL_REG_FILE (read only)
        self.myVesselName = QLineEdit()
        self.myVesselName.setMinimumHeight(30)
        self.myVesselName.setReadOnly(True)
        self.myVesselName.setFocusPolicy(Qt.NoFocus)
        self.myVesselName.setToolTip(f"Fartøynavn hentet fra {VESSEL_REG_FILE}")
        form.addRow("Fartøynavn:", self.myVesselName)

        # Call sign for my vessel, looked up in VESSEL_REG_FILE (read only)
        self.myCallSign = QLineEdit()
        self.myCallSign.setMinimumHeight(30)
        self.myCallSign.setReadOnly(True)
        self.myCallSign.setFocusPolicy(Qt.NoFocus)
        self.myCallSign.setStyleSheet("QLineEdit { background-color: #EEEEEE; color: black; }")
        self.myCallSign.setToolTip(f"Kallesignal hentet fra {VESSEL_REG_FILE}")
        form.addRow("Kallesignal:", self.myCallSign)

        self.myVesselEdit.textChanged.connect(self.updateVesselName)
        self.updateVesselName(self.myVesselEdit.text())

        # Reference group
        self.refEdit = QPlainTextEdit("\n".join(str(i) for i in refVesselIds))
        self.refEdit.setMinimumHeight(150)
        self.refEdit.setStyleSheet(f"QPlainTextEdit {{ background-color: {BG_FIELD_COL}; color: black; }}")
        self.refEdit.setToolTip("Fiskeridir-ID for fartøyene i referansegruppen.\nSkill ID-ene med komma, mellomrom eller linjeskift")
        form.addRow("Referansegruppe\n(Fiskeridir-ID):", self.refEdit)

        info = QLabel("Skill ID-ene med komma, mellomrom eller linjeskift.\n"
                      "Tom referansegruppe betyr alle fartøy som passer med valgt\n"
                      "lengdegruppe, redskap og art.")
        info.setStyleSheet(f"QLabel {{ color: {API_TEXT_COL}; }}")
        vbox.addWidget(info)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Cancel).setText("Avbryt")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        vbox.addWidget(buttons)

    def updateVesselName(self, text: str):
        """Show the name and call sign of my vessel, or why it could not be found."""
        text = text.strip()
        callSign = ""
        if not text:
            name, found = "", True
        elif not os.path.exists(VESSEL_REG_FILE):
            name, found = f"Fant ikke {VESSEL_REG_FILE}", False
        else:
            name = getVesselName(text)
            found = name != text                    # getVesselName returns the ID when the name is not found
            if not found:
                name = "Ukjent fartøy-ID"
            else:
                callSign = getVesselCallSign(text) or "–"      # some vessels have no call sign

        self.myVesselName.setText(name)
        self.myCallSign.setText(callSign)
        color = "black" if found else "#B00020"
        self.myVesselName.setStyleSheet(f"QLineEdit {{ background-color: #EEEEEE; color: {color}; }}")

    def accept(self):
        """Validate the input before the dialog is closed."""
        myText = self.myVesselEdit.text().strip()
        if not myText:
            QMessageBox.warning(self, "Innstillinger", "Fyll inn Fiskeridir-ID for ditt fartøy.")
            return

        try:
            refIds = parseVesselIds(self.refEdit.toPlainText())
        except ValueError as e:
            QMessageBox.warning(self, "Innstillinger", f"Ugyldig ID i referansegruppen: «{e}»\nBruk bare tall.")
            return

        self.myVesselId = int(myText)
        self.refVesselIds = refIds
        super().accept()
