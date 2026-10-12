
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QPlainTextEdit, QMessageBox, QVBoxLayout
)
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtCore import QRegularExpression, Qt
from utility import parseVesselIds
from Options import *


#--------------------------------------------------------------
# Dialog for selecting my vessel and the reference group
#--------------------------------------------------------------
class SetupDialog(QDialog):
    def __init__(self, myVesselId: int, refVesselIds: list[int], parent=None):
        super().__init__(parent)

        # Values returned to the caller when the dialog is accepted
        self.myVesselId = myVesselId
        self.refVesselIds = list(refVesselIds)

        self.setWindowTitle("Innstillinger")
        self.setMinimumWidth(420)

        vbox = QVBoxLayout(self)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        vbox.addLayout(form)

        # My vessel
        self.myVesselEdit = QLineEdit(str(myVesselId))
        self.myVesselEdit.setMinimumHeight(30)
        self.myVesselEdit.setStyleSheet(f"QLineEdit {{ background-color: {BG_FIELD_COL}; color: black; }}")
        self.myVesselEdit.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{1,12}")))   # digits only
        self.myVesselEdit.setToolTip("Fiskeridirektoratets fartøy-ID for ditt fartøy")
        form.addRow("Mitt fartøy (Fiskeridir-ID):", self.myVesselEdit)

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
