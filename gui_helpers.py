from PySide6.QtCore import QModelIndex, Qt, QSize
from PySide6.QtGui import QStandardItem, QFontMetrics, QStandardItemModel
from PySide6.QtWidgets import (
    QComboBox,
    QStyledItemDelegate, 
    QSizePolicy,
)

# Helper classes for gui setup
# MultiComboBox for multiple choice combo box so more than one item can be selected for group boxes (e.g. lenght, gear, species)

#CheckableQCombobox with multiple choices

"""
    Multiple choice ComboBox with checked items display based on:
    https://gis.stackexchange.com/questions/350148/qcombobox-multiple-selection-pyqt5
"""
class MultiComboBox(QComboBox):
    """Drop down menu where more than one item can be checked."""
    class Delegate(QStyledItemDelegate):
        """Item delegate that increases the item line spacing."""
        def sizeHint(self, option, index):
            """Set a minimum height of 20 px for each item."""
            size = super().sizeHint(option, index)
            size.setHeight(max(20, size.height()))
            return size

    def __init__(self, *args, **kwargs):
        """Make the combo box read only, and connect clicks and data changes."""
        super().__init__(*args, **kwargs)

        # Make the combo editable to set a custom text, but readonly
        self.setEditable(True)      # needed to create LineEdit
        self.lineEdit().setMinimumWidth(80)
        self.lineEdit().setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.lineEdit().setReadOnly(True)

        
        edit = self.lineEdit()

        # Force the internal editor’s size policy
        edit.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)

        # Most important: override the editor's sizeHint
        edit.sizeHint = lambda: QSize(80, edit.minimumSizeHint().height())

        # Also override minimumSizeHint for consistency
        edit.minimumSizeHint = lambda: QSize(80, edit.minimumSizeHint().height())


        # Catch exit via RETURN key to ensure proper text display
        self.lineEdit().returnPressed.connect(self.update_text)

        # Allow clicks on item's text to perform toggle
        self.view().pressed.connect(self.handle_item_press)

        # Use custom delegate for sizing
        self.setItemDelegate(MultiComboBox.Delegate())

        # Update the text when an item is toggled
        self.model().dataChanged.connect(self.update_text)

    def resizeEvent(self, e):
        """Recompute the shortened text after resizing, so the new width is used."""
        super().resizeEvent(e)
        self.update_text()

    def get_model(self) -> QStandardItemModel:
        """Return the item model as QStandardItemModel."""
        # Perform "cast" on QAbstractItemModel to what QComboBox instantiates
        # to avoid linter complaints about it not being a QStandardItemModel
        model = self.model()
        if isinstance(model, QStandardItemModel):
            return model
        else:
            raise ValueError(f'model is {type(model)}?')

    def handle_item_press(self, index: QModelIndex):
        """Toggle the check box of the clicked item. Triggers dataChanged, which updates the text."""
        item = self.get_model().itemFromIndex(index)
        if item.checkState == Qt.CheckState.Checked:
            item.setCheckState(Qt.CheckState.Unchecked)
        else:
            item.setCheckState(Qt.CheckState.Checked)

    def update_text(self):
        """Show the checked items as comma separated text, shortened with '...' if it does not fit."""
        texts = []
        model = self.get_model()
        for i in range(model.rowCount()):
            if model.item(i).checkState() == Qt.CheckState.Checked:
                texts.append(model.item(i).text())
        text = ", ".join(texts)

        # Compute elided text (with "...")
        metrics = QFontMetrics(self.lineEdit().font())
        elided_text = metrics.elidedText(text, Qt.TextElideMode.ElideRight, self.lineEdit().width())
        self.lineEdit().setText(elided_text)
        # print('update_text:', elided_text)

    def add_item(self, text, checked=False, data=None):
        """Add one item with optional check state and data value. data defaults to text."""
        item = QStandardItem(text)
        item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
        item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
        item.setData(data if data is not None else text)
        self.get_model().appendRow(item)

    def add_items(self, texts, checklist=None, datalist=None):
        """Add several items with optional check states and data values."""
        for i, text in enumerate(texts):
            checked = False if not checklist else checklist[i]
            data = None if not datalist else datalist[i]
            self.add_item(text, checked, data)

    def checked_items_data(self):
        """Return the data values of the checked items (defaults to the item text)."""
        items = []
        model = self.get_model()
        for i in range(model.rowCount()):
            item = model.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                items.append(item.data())
        return items

    def checked_items_text(self):
        """Return a list of (text, data) for the checked items."""
        tds = []
        model = self.get_model()
        for i in range(model.rowCount()):
            item = model.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                tds.append((item.text(), item.data()))
        return tds
    
    
    def sizeHint(self):
        """Default width 80 px."""
        base = super().sizeHint()
        return QSize(80, base.height())   # default width = 80 px
    
    
    def minimumSizeHint(self):
        """Minimum width 80 px."""
        # Also required because many custom combos override this
        return QSize(80, super().minimumSizeHint().height())


    
    def showPopup(self):
        """Open the list with a fixed width of 250 px."""
        view = self.view()                  # popup view (list)
        view.setMinimumWidth(250)           # width when expanded
        view.setMaximumWidth(250)           # optional
        super().showPopup()


'''class CustomTitleBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(5, 5, 5, 5)
        self.layout.setSpacing(10)

        # Title Label
        self.title_label = QLabel("My Custom Window")
        self.layout.addWidget(self.title_label)

        # Spacer to push buttons to the right
        self.layout.addStretch()

        # Control Buttons
        self.minimize_btn = QPushButton("—")
        self.maximize_btn = QPushButton("◻")
        self.close_btn = QPushButton("")
        
        self.layout.addWidget(self.minimize_btn)
        self.layout.addWidget(self.maximize_btn)
        self.layout.addWidget(self.close_btn)

        # You'd connect these buttons to slots to control the parent window
        # self.close_btn.clicked.connect(self.parent().close)'''
