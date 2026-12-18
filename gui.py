
from PySide6.QtWidgets import (
    QMainWindow, QToolBar, QCheckBox, QWidget, QPushButton, QLabel,
    QDateEdit, QLineEdit, QSpinBox, QTextEdit, QMessageBox, QSizePolicy, QHBoxLayout, QFormLayout, QVBoxLayout,
    QDialog, QDialogButtonBox, QDoubleSpinBox
)
from PySide6.QtGui import QAction, QIcon, QRegularExpressionValidator
from PySide6.QtCore import QSize, QDate, Qt, QThread, QSettings, QRegularExpression
import json
from gui_data import GUIData, checkBoxes
from gui_helpers import MultiComboBox
from datafangst_client import DatafangstClient
from utility import getLengthGroups, getGearGroups, getPeriodDates, splitCatchLocation, norsk_length_group, parseVesselIds, setVesselRegister
from setup_dialog import SetupDialog
from plots import createPlots
from datetime import datetime
from kpi_worker import KPIWorker
from vessel_worker import VesselWorker
from Options import *
from KPI import getAllTripsInPeriods, _sumTrips
from report_excel import RapportData, writeRapportExcel
import Endpoints as ep
import os




def _safe_int(text: str, default: int = 0) -> int:
    """Convert text to int, return default if it is not a whole number."""
    try:
        return int(text)
    except Exception:
        return default



class MainWindow(QMainWindow):
    """Main window with input fields, KPI check boxes, API test options, menus and the output text box."""
    def __init__(self):
        """Load the stored vessel settings, and build the window, input fields, check boxes and menus."""
        super().__init__()

        # -------------------------
        # Basic state
        # -------------------------
        # My vessel and reference group are stored between sessions in settings.ini.
        # If no vessel is stored, it must be selected in Innstillinger before KPIs can be calculated
        self.settings = QSettings(os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.ini"), QSettings.IniFormat)
        try:
            myId = str(self.settings.value("myVesselId", "")).strip()
            self.vesselId = int(myId) if myId else None
            self.refVesselIds = parseVesselIds(str(self.settings.value("refVesselIds", "")))
        except ValueError:
            self.vesselId = None
            self.refVesselIds = []
        self.vesselName = str(self.settings.value("myVesselName", ""))
        self.callSign = str(self.settings.value("myCallSign", ""))

        # Vessel register from the vessels endpoint, loaded in the background by VesselWorker.
        # None while loading, empty list if the loading failed
        self.vessels = None
        self.vesselError = ""
        self._setupDialog = None    # open Innstillinger dialog, updated when the vessels are loaded
        self.inputHasChanged = True
        self.nVessels = 0
        self.actionText = ""
        self.getParams = ""
        self.myTrips = None
        self.refTrips = None

        self.periodArray = []
        self.tripsArray = []
        self.figList = []

        self._busy = False
        

    
#                           WINDOW LAYOUT                              
#------------------------------------------------------------------------
#                       |------------------rightCol_Form---------------||
#                       ||                       |                     ||
#                       ||       inLeftForm      |    inRightForm      ||                
#   leftCol_Form        ||                       |                     || 
#                       |---------------------------------------------- |   
#                       |-----------------------------------------------|                   
#                       |                   calcButton                  |  
#------------------------------------------------------------------------
#                               outTextEdit                             |                   
#------------------------------------------------------------------------

        # -------------------------
        # Window setup
        # -------------------------

        self.setWindowIcon(QIcon(APP_ICON))
        self.setWindowTitle(APP_TITLE)
       
        self.resize(QSize())
        mainWidget = QWidget()
        #mainWidget.setStyleSheet(f"QWidget {{ background-color: {bg_mainwindow}; color: black; }}")
        self.setCentralWidget(mainWidget) 

        # --------------------------------------------------------
        # VERTCAL BOX (QVBoxLayout).
        # This is the outermost layout, 2 rows
        # Add it to the main widget
        # --------------------------------------------------------
        vbox = QVBoxLayout()
        mainWidget.setLayout(vbox)  

        # --------------------------------------------------------
        # HORIZONTAL BOX (QHBoxLayout).
        # This is the first nested layout inside vbox, 2 columns
        # Add it to the vbox 1. row
        # --------------------------------------------------------
        hbox = QHBoxLayout()
        vbox.addLayout(hbox)

        # --------------------------------------------------------
        # outTextEdit (QTextEdit).
        # This is the field at the bottom of the window where output is written
        # Add it to the vbox 2. row
        # --------------------------------------------------------
        self.outTextEdit = QTextEdit()
        self.outTextEdit.setStyleSheet(f"QTextEdit {{ background-color: {BG_OUTTEXT_COL}; color: black; }}")
        self.outTextEdit.setMinimumHeight(300)
        self.outTextEdit.setMinimumWidth(600)
        vbox.addWidget(self.outTextEdit)

        # --------------------------------------------------------
        #  HBOX_LEFTCOL (QFormLayout)
        # This is where the fields on the left side of the window will be put
        # Add it to the hbox 1. column
        # --------------------------------------------------------
        leftCol_Form = QFormLayout()
        leftCol_Form.setLabelAlignment(Qt.AlignRight)
        leftCol_Form.setFormAlignment(Qt.AlignTop)
        hbox.addLayout(leftCol_Form)

         # -------------------------------------------------------
        # VERTCAL BOX (QVBoxLayout). 
        # This is the nested layout, inside hbox, 2 rows
        # Add it to the hbox right column
        # --------------------------------------------------------
        vin_box = QVBoxLayout()
        hbox.addLayout(vin_box)

        # ---------------------------------------------------------
        # HORIZONTAL BOX (QHBoxLayout). 
        # This is the nested layout insider vin_box, 2 columns
        # Add it to the vin_box 1. row
        # ---------------------------------------------------------
        hin_box = QHBoxLayout()
        vin_box.addLayout(hin_box)
  
        # ---------------------------------------------------------
        # calculateButton (QPushButton). 
        # This is the button that starts KPI calculations
        # Add it to the vin_box 2. row
        # ---------------------------------------------------------
        # Create a button and add to vin_box 2. row
        self.calcButton = QPushButton("Beregn KPI")
        self.calcButton.setMinimumHeight(30)
        self.calcButton.setStyleSheet(f"QPushButton {{ background-color: {BG_BUTTON_COL}; color: black; }}")
        self.calcButton.setToolTip("Trykk for å starte KPI beregninger")
        self.calcButton .clicked.connect(self.kpi_button_clicked)
        vin_box.addWidget(self.calcButton)

        # --------------------------------------------------------
        # inLeftForm (QFormLayout)
        # This is where the left side selection fields will be put
        # Add it to the hin_box 1. column
        # --------------------------------------------------------
        inLeftForm = QFormLayout()
        inLeftForm.setLabelAlignment(Qt.AlignRight)
        inLeftForm.setFormAlignment(Qt.AlignTop)
        hin_box.addLayout(inLeftForm)

        # --------------------------------------------------------
        # inRightForm (QFormLayout)
        # This is where the right side selection fields will be put
        # Add it to the hin_box 1. column
        # --------------------------------------------------------
        inRightForm = QFormLayout()
        inRightForm.setLabelAlignment(Qt.AlignRight)
        inRightForm.setFormAlignment(Qt.AlignTop)
        hin_box.addLayout(inRightForm)


        ##########################################################
        #
        # Populate all the forms
        # Left form
        ##########################################################

        # Stop date
        self.stopDateEdit = QDateEdit(QDate(2024, 12, 31))
        self.stopDateEdit.setDisplayFormat("MM / yyyy")
        self.stopDateEdit.setMinimumWidth(120)
        self.stopDateEdit.setMinimumHeight(30)
        self.stopDateEdit.setStyleSheet(f"QDateEdit {{ background-color: {BG_FIELD_COL}; color: black; }}")
        self.stopDateEdit.setToolTip("KPI beregningene starter med sluttmåned og går bakover i tid. \nAngi sluttmåned her")
        self.stopDateEdit.dateChanged.connect(self.inputChanged)
        leftCol_Form.addRow("Sluttmåned:", self.stopDateEdit)

        # Aggregation months
        self.aggEdit = QSpinBox()
        self.aggEdit.setRange(1, 24)
        self.aggEdit.setValue(12)
        self.aggEdit.setMinimumWidth(80)
        self.aggEdit.setMinimumHeight(30)
        self.aggEdit.setStyleSheet(f"QSpinBox {{ background-color: {BG_FIELD_COL}; color: black; }}")
        self.aggEdit.setToolTip("Oppgi antall måneder beregningene aggregeres over\nEks, summert over et år, oppgi 12 her")
        self.aggEdit.valueChanged.connect(self.inputChanged)
        leftCol_Form.addRow("Aggregert tidsperiode [mnd]:", self.aggEdit)

        # Number of periods
        self.resEdit = QSpinBox()
        self.resEdit.setRange(1, 20)
        self.resEdit.setValue(1)
        self.resEdit.setMinimumWidth(80)
        self.resEdit.setMinimumHeight(30)
        self.resEdit.setStyleSheet(f"QSpinBox {{ background-color: {BG_FIELD_COL}; color: black; }}")
        self.resEdit.setToolTip("Oppgi antall perioder å beregne for\nEks, summert per år over 2 år, oppgi 2 her")
        self.resEdit.valueChanged.connect(self.inputChanged)
        leftCol_Form.addRow("Antall perioder bakover i tid\nfra sluttdato:", self.resEdit)

        # Calculate start date

        # Vessel group
        self.vesselCombo = MultiComboBox()
        self.vesselCombo.setMinimumWidth(80)
        self.vesselCombo.setMinimumHeight(30)
        self.vesselCombo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.vesselCombo.setStyleSheet(f"QComboBox {{ background-color: {BG_FIELD_COL}; color: black; }}")
        self.vesselCombo.add_items(VESSEL_GROUPS, [False, False, False, False, False, True])
        self.vesselCombo.setToolTip("Velg en eller flere lengdegrupper som skal inngå i beregningene\nHvis ingen velges brukes alle")
        self.vesselCombo.currentTextChanged.connect(self.inputChanged)
        leftCol_Form.addRow("Lengdegruppe:", self.vesselCombo)

        # Gear group
        self.gearCombo = MultiComboBox()
        self.gearCombo.setMinimumWidth(80)
        self.gearCombo.setMinimumHeight(30)
        self.gearCombo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.gearCombo.setStyleSheet(f"QComboBox {{ background-color: {BG_FIELD_COL}; color: black; }}")
        self.gearCombo.add_items(GEAR_GROUPS, [False]*5 + [True] + [False]*4)
        self.gearCombo.setToolTip("Velg en eller flere redskapstyper som skal inngå i beregningene\nHvis ingen velges brukes alle")
        self.gearCombo.currentTextChanged.connect(self.inputChanged)
        leftCol_Form.addRow("Redskapsgruppe:", self.gearCombo)

        # Species group
        self.speciesCombo = MultiComboBox()
        self.speciesCombo.setMinimumWidth(80)
        self.speciesCombo.setMinimumHeight(30)
        self.speciesCombo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.speciesCombo.setStyleSheet(f"QComboBox {{ background-color: {BG_FIELD_COL}; color: black; }}")
        self.speciesCombo.add_items(SPECIES_GROUPS)
        self.speciesCombo.setToolTip("Velg en eller flere artsgrupper som skal inngå i beregningene\nHvis ingen velges brukes alle")
        self.speciesCombo.currentTextChanged.connect(self.inputChanged)
        leftCol_Form.addRow("Artsgruppe:", self.speciesCombo)

        ## Add catch locations 
        self.locationText = QTextEdit()
        self.locationText.setStyleSheet(f"QTextEdit {{ background-color: {BG_FIELD_COL}; color: black; }}")
        self.locationText.textChanged.connect(self.inputChanged)
        leftCol_Form.addRow("Fangstfelt:", self.locationText)


        #------------------------------------
        # Middle form
        #------------------------------------

        # EEOI (KPI-01)
        self.intensity = QCheckBox("Utslippsintensiteter")
        self.intensity.setChecked(True)
        inLeftForm.addRow("", self.intensity)

        # FUI (KPI-02)
    
        #self.fui = QCheckBox("FUI")
        #self.fui.setChecked(True)
        #inLeftForm.addRow("", self.fui)
        
        # Catch & catch value (KPI-05)
        self.catch = QCheckBox("Fangst og fangstverdi")
        self.catch.setChecked(True)
        inLeftForm.addRow("", self.catch)

        # Fuel (KPI-07, KPI-08)
        self.fuel = QCheckBox("Drivstofforbruk")
        self.fuel.setChecked(True)
        inLeftForm.addRow("", self.fuel)

        # Fuel cost (KPI-06, KPI-10)
        self.fuelcost = QCheckBox("Drivstoffkostnad")
        self.fuelcost.setChecked(True)
        inLeftForm.addRow("", self.fuelcost)

        # Relativ revenue (KPI-03, KPI-04)
        self.revenue = QCheckBox("Relativ fortjeneste")
        self.revenue.setChecked(True)
        inLeftForm.addRow("", self.revenue)

        # CO2 utslipp
        self.co2 = QCheckBox("CO2 utslipp")
        self.co2.setChecked(True)
        inLeftForm.addRow("", self.co2)

        # CO2 utslipp
        self.dhd = QCheckBox("Dager, timer, distanse")
        self.dhd.setChecked(True)
        inLeftForm.addRow("", self.dhd)

        # VSME KPI's
        self.vsme = QCheckBox("VSME")
        self.vsme.setChecked(True)
        inLeftForm.addRow("", self.vsme)


        #----------------------------------------
        # Right form
        #----------------------------------------

        # Referansegruppe
        self.showRefG = QCheckBox("Vis data for referansegruppe")
        self.showRefG.setChecked(False)
        inRightForm.addRow("", self.showRefG)

        # Referansegruppe
        self.empty = QLabel("------------------------------------")
        inRightForm.addRow("", self.empty)

        # Label for right column
        self.rLabel = QLabel("Valg for Datafangst API test")
        self.rLabel.setStyleSheet(f"QLabel {{ color: {API_TEXT_COL}; }}")
        inRightForm.addRow("", self.rLabel)

        # My vessel
        self.myVessel = QCheckBox("Mitt fartøy")
        #self.myVessel.setStyleSheet(f"QCheckBox::indicator {{ background-color: {bg_button}; color: black; }}")
        self.myVessel.setStyleSheet(f"QCheckBox {{ color: {API_TEXT_COL}; }}")
        inRightForm.addRow("", self.myVessel)

        # Print API response to screen
        self.infoOutput = QCheckBox("Vis API respons", self)
        self.infoOutput.setStyleSheet(f"QCheckBox {{ color: {API_TEXT_COL}; }}")
        inRightForm.addRow("", self.infoOutput)

        # Save CSV
        self.storeCsv = QCheckBox("Lagre API-data som CSV", self)
        self.storeCsv.setStyleSheet(f"QCheckBox {{ color: {API_TEXT_COL}; }}")
        inRightForm.addRow("", self.storeCsv)

        # Append CSV
        self.appendCsv = QCheckBox("Legge til data i filen", self)
        self.appendCsv.setStyleSheet(f"QCheckBox {{ color: {API_TEXT_COL}; }}")
        inRightForm.addRow("", self.appendCsv)

        # Label for max responses
        self.respLabel = QLabel("Max antall responser")
        self.respLabel.setStyleSheet(f"QLabel {{ color: {API_TEXT_COL}; }}")
        inRightForm.addRow("", self.respLabel)

        # Limit number of responses
        self.limitEdit = QLineEdit()
        self.limitEdit.setMinimumWidth(80)
        self.limitEdit.setMinimumHeight(30)
        self.limitEdit.setStyleSheet(f"QLineEdit {{ background-color: {BG_FIELD_COL}; color: {API_TEXT_COL}; }}")
        self.limitEdit.setText("100")
        self.limitEdit.setToolTip("Max antall element i responsen, mellom 1-100. \nGjelder kun for 'Get Trips' \nBrukes for å begrense responsen når det er mange turer i perioden")
        #self.limitEdit.textChanged.connect(self.inputChanged)
        inRightForm.addRow("", self.limitEdit)

        # Label for trip ID
        self.tripIdLabel = QLabel("Trip ID")
        self.tripIdLabel.setStyleSheet(f"QLabel {{ color: {API_TEXT_COL}; }}")
        inRightForm.addRow("", self.tripIdLabel)

        # Trip ID for AIS/VMS positions
        self.tripIdEdit = QLineEdit()
        self.tripIdEdit.setMinimumWidth(80)
        self.tripIdEdit.setMinimumHeight(30)
        self.tripIdEdit.setStyleSheet(f"QLineEdit {{ background-color: {BG_FIELD_COL}; color: {API_TEXT_COL}; }}")
        self.tripIdEdit.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{1,15}")))   # digits only
        self.tripIdEdit.setToolTip("Tur-ID fra 'Get Trips'. \nGjelder kun for 'Get AIS/VMS' \nHvis tom brukes valgt periode")
        inRightForm.addRow("", self.tripIdEdit)


        # -------------------------
        # Toolbar & Menus
        # -------------------------
        # Create a yellow line at the top
        toolbar = QToolBar("My main toolbar")
        #toolbar.setStyleSheet("QToolBar { background-color: black; color: black; }")
        toolbar.setStyleSheet(f"QToolBar {{ background-color: {BG_BUTTON_COL}; color: black; }}")
        #toolbar.setIconSize(QSize(16, 16))
        self.addToolBar(toolbar)

        menu = self.menuBar()
        api_menu = menu.addMenu("Datafangst API")
        pef_menu = menu.addMenu("Pef")
        setup_menu = menu.addMenu("Innstillinger")
       

        # API submenus
        ais_menu = api_menu.addMenu("Ais/Vms")
        gear_menu = api_menu.addMenu("Gear")
        vessels_menu = api_menu.addMenu("Vessels")
        user_menu = api_menu.addMenu("User")
        trip_menu = api_menu.addMenu("Trip")
        haul_menu = api_menu.addMenu("Haul")
        price_menu = api_menu.addMenu("Price")

        # --- AIS / VMS actions ---
        getAisVms_action = QAction(QIcon("AppIcons/bug.png"), "&Get Ais/Vms tracks", self)
        getAisVms_action.triggered.connect(self.getAisVms_button_clicked)
        ais_menu.addAction(getAisVms_action)

        # --- Gear actions ---
        getGear_action = QAction(QIcon("AppIcons/bug.png"), "&Get Gear", self)
        getGear_action.triggered.connect(self.getGear_button_clicked)
        gear_menu.addAction(getGear_action)

        getGearGroups_action = QAction(QIcon("AppIcons/bug.png"), "&Get Gear Groups", self)
        getGearGroups_action.triggered.connect(self.getGearGroups_button_clicked)
        gear_menu.addAction(getGearGroups_action)

        getGearMainGroups_action = QAction(QIcon("AppIcons/bug.png"), "&Get Gear Main Groups", self)
        getGearMainGroups_action.triggered.connect(self.getGearMainGroups_button_clicked)
        gear_menu.addAction(getGearMainGroups_action)

        api_menu.addSeparator()

        # --- Vessel actions ---
        getVessels_action = QAction(QIcon("AppIcons/bug.png"), "&Get Vessels", self)
        getVessels_action.triggered.connect(self.getVessels_button_clicked)
        vessels_menu.addAction(getVessels_action)

        getVesselsBenchmarks_action = QAction(QIcon("AppIcons/bug.png"), "&Get Vessel Benchmarks", self)
        getVesselsBenchmarks_action.triggered.connect(self.getVesselsBenchmarks_button_clicked)
        vessels_menu.addAction(getVesselsBenchmarks_action)

        getVesselsFuel_action = QAction(QIcon("AppIcons/bug.png"), "&Get Vessel Fuel", self)
        getVesselsFuel_action.triggered.connect(self.getVesselsFuel_button_clicked)
        vessels_menu.addAction(getVesselsFuel_action)

        getVesselsLiveFuel_action = QAction(QIcon("AppIcons/bug.png"), "&Get Vessel Live Fuel", self)
        getVesselsLiveFuel_action.triggered.connect(self.getVesselsLiveFuel_button_clicked)
        vessels_menu.addAction(getVesselsLiveFuel_action)

        api_menu.addSeparator()

        # --- User ---
        getUser_action = QAction(QIcon("AppIcons/user.png"), "&Get User", self)
        getUser_action.triggered.connect(self.getUser_button_clicked)
        user_menu.addAction(getUser_action)

        # --- Trip ---
        getTrips_action = QAction(QIcon("AppIcons/user.png"), "&Get Trips", self)
        getTrips_action.triggered.connect(self.getTrips_button_clicked)
        trip_menu.addAction(getTrips_action)

        getAvTripBenchmarks_action = QAction(QIcon("AppIcons/user.png"), "&Get Average Trip Benchmarks", self)
        getAvTripBenchmarks_action.triggered.connect(self.getAvTripBenchmarks_button_clicked)
        trip_menu.addAction(getAvTripBenchmarks_action)

        getEEOI_action = QAction(QIcon("AppIcons/user.png"), "&Get EEOI", self)
        getEEOI_action.triggered.connect(self.getEEOI_button_clicked)
        trip_menu.addAction(getEEOI_action)

        getAvEEOI_action = QAction(QIcon("AppIcons/user.png"), "&Get Average EEOI", self)
        getAvEEOI_action.triggered.connect(self.getAvEEOI_button_clicked)
        trip_menu.addAction(getAvEEOI_action)

        # --- Haul ---
        getHaul_action = QAction(QIcon("AppIcons/user.png"), "&Get Hauls", self)
        getHaul_action.triggered.connect(self.getHaul_button_clicked)
        haul_menu.addAction(getHaul_action)

        # --- Price (SSB) ---
        getPrice_action = QAction(QIcon("AppIcons/user.png"), "&Get Price", self)
        getPrice_action.triggered.connect(self.getPrice_button_clicked)
        price_menu.addAction(getPrice_action)

        # --- PEF ---
        pef_action = QAction(QIcon("AppIcons/star--arrow.png"), "&PEF calc", self)
        pef_action.triggered.connect(self.pef_button_clicked)
        pef_menu.addAction(pef_action)

        # --- Innstillinger sub-menus ---
        setup_action = QAction(QIcon("AppIcons/user.png"), "&Velg Fartøy", self)
        setup_action.triggered.connect(self.setup_button_clicked)
        setup_menu.addAction(setup_action)

        rapport_action = QAction(QIcon("AppIcons/user.png"), "&Data for rapportering", self)
        rapport_action.triggered.connect(self.rapportInfo_button_clicked)
        setup_menu.addAction(rapport_action)



        # shared client
        self.client = DatafangstClient(None)
        self.client.progress.connect(self.outTextEdit.append)

        self.loadVessels()

    # ---------------------------------
    # Vessel register, loaded in the background
    # ---------------------------------
    def loadVessels(self):
        """Start VesselWorker in a separate thread to get the vessel register from the vessels endpoint."""
        self.vessels = None
        self.vesselError = ""
        self._vesselThread = QThread()
        self._vesselWorker = VesselWorker()
        self._vesselWorker.moveToThread(self._vesselThread)

        self._vesselWorker.finished.connect(self.on_vessels_loaded)
        self._vesselWorker.error.connect(self.on_vessels_error)
        self._vesselThread.started.connect(self._vesselWorker.run)

        for signal in (self._vesselWorker.finished, self._vesselWorker.error):
            signal.connect(self._vesselThread.quit)
            signal.connect(self._vesselWorker.deleteLater)
        self._vesselThread.finished.connect(self._vesselThread.deleteLater)

        self._vesselThread.start()

    def on_vessels_loaded(self, vessels):
        """Store the vessel register, and update the Innstillinger dialog if it is open."""
        self.vessels = vessels
        setVesselRegister(vessels)
        self.outTextEdit.append(f"Fartøyregister lastet: {len(vessels)} fartøy")
        if self._setupDialog is not None:
            self._setupDialog.setVessels(vessels)

    def on_vessels_error(self, message):
        """Show why the vessel register could not be loaded. It is loaded again when Innstillinger is opened."""
        self.vessels = []
        self.vesselError = message
        self.outTextEdit.append(f"Kunne ikke hente fartøyregisteret: {message}")
        if self._setupDialog is not None:
            self._setupDialog.setVessels([], message)

    # ---------------------------------
    # Track changes in input parameters
    # ---------------------------------
    def inputChanged(self):
        """Recalculate the start date and mark the input as changed, so the KPIs are recalculated."""
        # Calculates start date from stopDate, span and periods
        self.startDate = self.stopDateEdit.date().addMonths(-(self.aggEdit.value()*self.resEdit.value()-1))
        # set day of startDate to the first day in the month
        self.startDate.setDate(self.startDate.year(), self.startDate.month(), 1)
        self.inputHasChanged = True

    def setInputChanged(self, state: bool):
        """Set the flag telling whether the KPIs must be recalculated."""
        self.inputHasChanged = state

    def isInputChanged(self) -> bool:
        """Return True if the KPIs must be recalculated."""
        return self.inputHasChanged
    
    # -------------------------
    # Printout to the textEditBox
    # -------------------------
    def printout(self, response):
        """Write the API response as JSON to the text box if 'Vis API respons' is checked."""
        if self.infoOutput.isChecked(): 
            pretty = json.dumps(
                response,
                indent=4,
                ensure_ascii=False
            )
            self.outTextEdit.append("======= API RESULT ======")
            self.outTextEdit.append(pretty)
            self.outTextEdit.append("=========================\n")


    # -------------------------
    # API Button Handlers
    # -------------------------

    def getAisVms_button_clicked(self):
        """Get AIS and VMS positions (public) and show/save the response.

        If 'Mitt fartøy' is checked, the call sign of my vessel selected in Innstillinger is sent.
        If a trip ID is given, the positions for that trip are fetched instead of the selected period.
        """
        toCsvFile = "output/aisVms.csv" if self.storeCsv.isChecked() else ""
        tripId = _safe_int(self.tripIdEdit.text().strip(), 0) or None

        callSign = None
        if self.myVessel.isChecked():
            callSign = self.callSign if self.vesselId is not None else ""
            if not callSign and tripId is None:
                self.outTextEdit.append(f"Fartøy {self.vesselId} har ikke kallesignal. Velg fartøy i Innstillinger.")
                return
            self.outTextEdit.append(f"Kallesignal: {callSign or '–'}")
        if tripId is not None:
            self.outTextEdit.append(f"Trip ID: {tripId}")

        # The trip gives the time span, so the selected period is only used without a trip ID
        response = self.client.get(
            ep.E_AIS_VMS,
            sDate=self.startDate if tripId is None else QDate(),
            eDate=self.stopDateEdit.date() if tripId is None else QDate(),
            callSign=callSign or None,
            tripId=tripId,
            auth=False,  # public
            print_out=self.infoOutput.isChecked(),
            csv_file=toCsvFile,
            append_csv=self.appendCsv.isChecked()
        )
        self.printout(response)

    def getGear_button_clicked(self):
        """Get all gear (public) and show/save the response."""
        toCsvFile = "output/gear.csv" if self.storeCsv.isChecked() else ""
        response = self.client.get(
            ep.E_GEAR,
            auth=False,  # public
            print_out=self.infoOutput.isChecked(),
            csv_file=toCsvFile,
            append_csv=self.appendCsv.isChecked()
        )
        self.printout(response)

    def getGearGroups_button_clicked(self):
        """Get the gear groups (public) and show/save the response."""
        toCsvFile = "output/gearGroups.csv" if self.storeCsv.isChecked() else ""
        response = self.client.get(
            ep.E_GEAR_GROUPS,
            auth=False,
            print_out=self.infoOutput.isChecked(),
            csv_file=toCsvFile,
            append_csv=self.appendCsv.isChecked()
        )
        self.printout(response)

    def getGearMainGroups_button_clicked(self):
        """Get the gear main groups (public) and show/save the response."""
        toCsvFile = "output/gearMainGroups.csv" if self.storeCsv.isChecked() else ""
        response = self.client.get(
            ep.E_GEAR_MAIN_GROUPS,
            auth=False,
            print_out=self.infoOutput.isChecked(),
            csv_file=toCsvFile,
            append_csv=self.appendCsv.isChecked()
        )
        self.printout(response)

    def getVessels_button_clicked(self):
        """Get all vessels (requires auth) and show/save the response."""
        toCsvFile = "output/vessels.csv" if self.storeCsv.isChecked() else ""
        response = self.client.get(
            ep.E_VESSELS,
            auth=False,
            print_out=self.infoOutput.isChecked(),
            csv_file=toCsvFile,
            append_csv=self.appendCsv.isChecked()
        )
        self.printout(response)

    def getVesselsFuel_button_clicked(self):
        """Get vessel fuel in the selected period (requires auth) and show/save the response."""
        toCsvFile = "output/vesselsFuel.csv" if self.storeCsv.isChecked() else ""
        response = self.client.get(
            ep.E_VESSEL_FUEL,
            sDate=self.startDate,
            eDate=self.stopDateEdit.date(),
            auth=True,
            print_out=self.infoOutput.isChecked(),
            csv_file=toCsvFile,
            append_csv=self.appendCsv.isChecked()
        )
        self.printout(response)

    def getVesselsLiveFuel_button_clicked(self):
        """Get live vessel fuel (requires auth) and show/save the response."""
        toCsvFile = "output/vesselsLiveFuel.csv" if self.storeCsv.isChecked() else ""
        response = self.client.get(
            ep.E_VESSEL_LIVE_FUEL,
            auth=True,
            print_out=self.infoOutput.isChecked(),
            csv_file=toCsvFile,
            append_csv=self.appendCsv.isChecked()
        )
        self.printout(response)

    def getVesselsBenchmarks_button_clicked(self):
        """Get vessel benchmarks (requires auth) and show/save the response."""
        toCsvFile = "output/benchmarks.csv" if self.storeCsv.isChecked() else ""
        response = self.client.get(
            ep.E_VESSEL_BENCHMARKS,
            auth=True,
            print_out=self.infoOutput.isChecked(),
            csv_file=toCsvFile,
            append_csv=self.appendCsv.isChecked()
        )
        self.printout(response)

    def getUser_button_clicked(self):
        """Get the user (requires auth) and show/save the response."""
        toCsvFile = "output/user.csv" if self.storeCsv.isChecked() else ""
        response = self.client.get(
            ep.E_USER,
            auth=True,
            print_out=self.infoOutput.isChecked(),
            csv_file=toCsvFile,
            append_csv=self.appendCsv.isChecked()
        )
        self.printout(response)

    def getTrips_button_clicked(self):
        """Get trips in the selected period and groups, and show/save the response.

        Only one page is fetched, max 'Max antall responser' trips.
        """
        toCsvFile = "output/trips.csv" if self.storeCsv.isChecked() else ""
        #vesselId = self.fiskdirId if self.myVessel.isChecked() else None
        vesselId = self.vesselId if self.myVessel.isChecked() else None

        response = self.client.get(
            ep.E_TRIPS,
            sDate=self.startDate,
            eDate=self.stopDateEdit.date(),
            limit=_safe_int(self.limitEdit.text(), 100),
            #offset=safe_int(self.offsetEdit.text(), 0),
            offset = 0,
            gearGroups=getGearGroups(self.gearCombo.checked_items_data()),
            vesselGroups=getLengthGroups(self.vesselCombo.checked_items_data()),
            speciesGroups=self.speciesCombo.checked_items_data(),
            vesselId=vesselId,
            print_out=self.infoOutput.isChecked(),
            csv_file=toCsvFile,
            append_csv=self.appendCsv.isChecked()
        )
        self.printout(response)
        if (response is not None):
            self.outTextEdit.append(f"Antall turer: {len(response)}")
            tripIds = [trip.get("tripId") for trip in response]
            self.outTextEdit.append(f"Trip ID: {', '.join(str(t) for t in tripIds)}")



    def getAvTripBenchmarks_button_clicked(self):
        """Get average trip benchmarks in the selected period and groups, and show/save the response."""
        toCsvFile = "output/avTripBenchmarks.csv" if self.storeCsv.isChecked() else ""
        vesselId = self.vesselId if self.myVessel.isChecked() else None
        response = self.client.get(
            ep.E_TRIP_AVG,
            sDate=self.startDate,
            eDate=self.stopDateEdit.date(),
            gearGroups=getGearGroups(self.gearCombo.checked_items_data()),
            vesselGroups=getLengthGroups(self.vesselCombo.checked_items_data()),
            vesselId=vesselId,
            print_out=self.infoOutput.isChecked(),
            csv_file=toCsvFile,
            append_csv=self.appendCsv.isChecked()
        )
        self.printout(response)

    def getEEOI_button_clicked(self):
        """Get EEOI in the selected period (requires auth) and show/save the response."""
        toCsvFile = "output/EEOI.csv" if self.storeCsv.isChecked() else ""
        response = self.client.get(
            ep.E_EEOI,
            sDate=self.startDate,
            eDate=self.stopDateEdit.date(),
            auth=True,
            print_out=self.infoOutput.isChecked(),
            csv_file=toCsvFile,
           
            append_csv=self.appendCsv.isChecked()
        )
        self.printout(response)

    def getAvEEOI_button_clicked(self):
        """Get average EEOI in the selected period and groups (requires auth) and show/save the response."""
        toCsvFile = "output/avEEOI.csv" if self.storeCsv.isChecked() else ""
        vesselId = self.vesselId if self.myVessel.isChecked() else None

        response = self.client.get(
            ep.E_AVG_EEOI,
            sDate=self.startDate,
            eDate=self.stopDateEdit.date(),
            gearGroups=getGearGroups(self.gearCombo.checked_items_data()),
            vesselGroups=getLengthGroups(self.vesselCombo.checked_items_data()),
            speciesGroups=self.speciesCombo.checked_items_data(),
            vesselId=vesselId,
            auth=False,
            print_out=self.infoOutput.isChecked(),
            csv_file=toCsvFile,
            append_csv=self.appendCsv.isChecked()
        )
        self.printout(response)

    def getHaul_button_clicked(self):
        """Get hauls in the selected period, groups and catch areas (requires auth) and show/save the response."""
        toCsvFile = "output/haul.csv" if self.storeCsv.isChecked() else ""
        vesselId = self.vesselId if self.myVessel.isChecked() else None

        response = self.client.get(
            ep.E_HAULS,
            sDate=self.startDate,
            eDate=self.stopDateEdit.date(),
            gearGroups=getGearGroups(self.gearCombo.checked_items_data()),
            vesselGroups=getLengthGroups(self.vesselCombo.checked_items_data()),
            speciesGroups=self.speciesCombo.checked_items_data(),
            locationGroups=splitCatchLocation(self.locationText.toPlainText()),
            vesselId=vesselId,
            auth=False,
            print_out=self.infoOutput.isChecked(),
            csv_file=toCsvFile,
            append_csv=self.appendCsv.isChecked()
        )
        self.printout(response)

    def getPrice_button_clicked(self):
        """SSB fuel price (public, no auth)."""
        toCsvFile = "output/price.csv" if self.storeCsv.isChecked() else ""
        url = ep.build_ssb_url(ep.SSB_PRICE_BASE, self.startDate, self.stopDateEdit.date())

        response = self.client.request(
            endpoint=url,
            auth=False,  # public
            print_out=self.infoOutput.isChecked(),
            csv_file=toCsvFile,
            append_csv=self.appendCsv.isChecked()
        )
        self.printout(response)

    # -------------------------
    # Pef button placeholders
    # -------------------------
    def pef_button_clicked(self):
        """Placeholder for the PEF calculation."""
        QMessageBox.information(self, "PEF", "Ikke implementert ennå.")

    # -------------------------
    # Setup: my vessel and reference group
    # -------------------------
    def setup_button_clicked(self):
        """Open the Innstillinger dialog, and store the selected vessel and reference group.

        If the vessel register could not be loaded at start up, it is loaded again.
        """
        if self.vessels == []:
            self.loadVessels()

        dialog = SetupDialog(self.vesselId, self.vesselName, self.callSign, self.refVesselIds, self.vessels, self)
        self._setupDialog = dialog
        try:
            accepted = dialog.exec() == QDialog.Accepted
        finally:
            self._setupDialog = None
        if not accepted:
            return

        self.vesselId = dialog.myVesselId
        self.vesselName = dialog.myVesselName
        self.callSign = dialog.myCallSign
        self.refVesselIds = dialog.refVesselIds
        self.settings.setValue("myVesselId", str(self.vesselId))
        self.settings.setValue("myVesselName", self.vesselName)
        self.settings.setValue("myCallSign", self.callSign)
        self.settings.setValue("refVesselIds", ",".join(map(str, self.refVesselIds)))

        self.inputChanged()     # new vessels → KPIs must be recalculated
        refText = f"{len(self.refVesselIds)} fartøy" if self.refVesselIds else "alle fartøy som passer med filtrene"
        self.outTextEdit.append(f"Mitt fartøy: {self.vesselName} ({self.vesselId}, {self.callSign or '–'}), referansegruppe: {refText}")

    # -------------------------
    # Setup: annual data for reporting
    # -------------------------
    def rapportInfo_button_clicked(self):
        """Open a dialog where the user enters total fuel consumption and total
        revenue for one year. The values are stored in settings.ini per year.
        """
        dialog = QDialog(self)
        dialog.setWindowTitle("Data for rapportering")

        yearSpin = QSpinBox(dialog)
        yearSpin.setRange(2000, 2100)
        yearSpin.setValue(datetime.now().year - 1)

        fuelSpin = QDoubleSpinBox(dialog)
        fuelSpin.setRange(0, 1e10)
        fuelSpin.setDecimals(0)
        fuelSpin.setGroupSeparatorShown(True)
        fuelSpin.setSuffix(" liter")

        revenueSpin = QDoubleSpinBox(dialog)
        revenueSpin.setRange(0, 1e12)
        revenueSpin.setDecimals(0)
        revenueSpin.setGroupSeparatorShown(True)
        revenueSpin.setSuffix(" kr")

        def amountSpin(suffix: str) -> QDoubleSpinBox:
            """Spin box for a whole, non-negative amount with a unit suffix."""
            spin = QDoubleSpinBox(dialog)
            spin.setRange(0, 1e12)
            spin.setDecimals(0)
            spin.setGroupSeparatorShown(True)
            spin.setSuffix(suffix)
            return spin

        shorePowerSpin = amountSpin(" kWh")
        lngSpin = amountSpin(" kg")
        lbgSpin = amountSpin(" kg")

        companyCheck = QCheckBox("Tallene gjelder hele rederiet", dialog)

        def loadYear(year: int):
            """Show stored values for the selected year (0 if none)."""
            fuelSpin.setValue(float(self.settings.value(f"rapport/{year}/fuel", 0) or 0))
            revenueSpin.setValue(float(self.settings.value(f"rapport/{year}/revenue", 0) or 0))
            shorePowerSpin.setValue(float(self.settings.value(f"rapport/{year}/shorePower", 0) or 0))
            lngSpin.setValue(float(self.settings.value(f"rapport/{year}/lng", 0) or 0))
            lbgSpin.setValue(float(self.settings.value(f"rapport/{year}/lbg", 0) or 0))
            companyCheck.setChecked(str(self.settings.value(f"rapport/{year}/company", "false")).lower() == "true")

        yearSpin.valueChanged.connect(loadYear)
        loadYear(yearSpin.value())

        # Selected vessel and its owner (rederi). The owner is only known when the vessel register is loaded.
        vesselLabel = QLabel((self.vesselName or "–") if self.vesselId is not None else "Ikke valgt (velg i Innstillinger)", dialog)
        vessel = next((v for v in self.vessels or [] if v.id == self.vesselId), None)
        owners = ", ".join(vessel.owners) if vessel else ""
        ownerLabel = QLabel(owners, dialog)

        form = QFormLayout()
        form.addRow("Fartøy:", vesselLabel)
        # The vessel is greyed out when the numbers apply to the whole company
        for w in (vesselLabel, form.labelForField(vesselLabel)):
            w.setDisabled(companyCheck.isChecked())
            companyCheck.toggled.connect(w.setDisabled)
        if owners:
            form.addRow("Rederi:", ownerLabel)
            # The owner is greyed out unless the numbers apply to the whole company
            for w in (ownerLabel, form.labelForField(ownerLabel)):
                w.setEnabled(companyCheck.isChecked())
                companyCheck.toggled.connect(w.setEnabled)
        form.addRow("År:", yearSpin)
        form.addRow("Totalt drivstofforbruk:", fuelSpin)
        form.addRow("Landstrøm:", shorePowerSpin)
        form.addRow("LNG:", lngSpin)
        form.addRow("LBG:", lbgSpin)
        form.addRow("Total omsetning:", revenueSpin)
        form.addRow("", companyCheck)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, parent=dialog)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)

        # "Beregn bærekraftstall" saves the values and closes the dialog, then starts the calculation
        calcButton = buttons.addButton("Beregn bærekraftstall", QDialogButtonBox.ActionRole)
        startCalc = []
        calcButton.clicked.connect(lambda: (startCalc.append(True), dialog.accept()))

        layout = QVBoxLayout(dialog)
        layout.addLayout(form)
        layout.addWidget(buttons)

        if dialog.exec() != QDialog.Accepted:
            return

        self.rapportYear = yearSpin.value()
        self.rapportFuel = fuelSpin.value()
        self.rapportRevenue = revenueSpin.value()
        self.settings.setValue(f"rapport/{self.rapportYear}/fuel", self.rapportFuel)
        self.rapportCompany = companyCheck.isChecked()
        self.settings.setValue(f"rapport/{self.rapportYear}/revenue", self.rapportRevenue)
        self.settings.setValue(f"rapport/{self.rapportYear}/company", "true" if self.rapportCompany else "false")
        self.rapportShorePower = shorePowerSpin.value()     # kWh
        self.rapportLNG = lngSpin.value()                   # kg
        self.rapportLBG = lbgSpin.value()                   # kg
        self.settings.setValue(f"rapport/{self.rapportYear}/shorePower", self.rapportShorePower)
        self.settings.setValue(f"rapport/{self.rapportYear}/lng", self.rapportLNG)
        self.settings.setValue(f"rapport/{self.rapportYear}/lbg", self.rapportLBG)

        scope = "hele rederiet" if self.rapportCompany else "fartøyet"
        self.outTextEdit.append(
            f"Rapportering {self.rapportYear} ({scope}): drivstoff {self.rapportFuel:,.0f} liter, "
            f"landstrøm {self.rapportShorePower:,.0f} kWh, LNG {self.rapportLNG:,.0f} kg, "
            f"LBG {self.rapportLBG:,.0f} kg, "
            f"omsetning {self.rapportRevenue:,.0f} kr".replace(",", " ")
        )

        if startCalc:
            self.beregnBaerekraftstall()

    def beregnBaerekraftstall(self):
        """Calculate sustainability figures from the reporting data
        (self.rapportYear, self.rapportFuel, self.rapportRevenue, self.rapportCompany).

        TODO: the calculations are not implemented yet.
        """
    
        myData = GUIData(
            endDate=QDate(self.rapportYear, 12, 31),
            lengthG="",
            gearG="",
            specG="",
            locG="",
            span=12,
            noPeriods=1,
            myVesselId=self.vesselId,
            refVesselIds=tuple(self.refVesselIds),
        )
        
        periodArray = getPeriodDates(myData)
        nVessels, tripsArray = getAllTripsInPeriods(ep.E_TRIPS, myData, periodArray)

        noMyTrips = [len(period[0]) for period in tripsArray]
        noAllTrips = [len(period[1]) for period in tripsArray]
        print(f"Antall turer for {self.rapportYear}: {noMyTrips} (mitt fartøy), {noAllTrips} (alle fartøy)")

        myTrips, refTrips = tripsArray[0]
        
        s_my = _sumTrips(myTrips)
        totMyCatch    = s_my["weight"]      # kg
        totMyDistance = s_my["distance"]    # nautiske mil (allerede delt på NM)

        s_ref = _sumTrips(refTrips)
        totRefCatch    = s_ref["weight"]      # kg
        totRefDistance = s_ref["distance"]    # nautiske mil (allerede delt på NM)

        if self.rapportCompany:
            totCatch = totMyCatch + totRefCatch
            totDistance = totMyDistance + totRefDistance
            weightXdistance = s_my["weightXdistance"] + s_ref["weightXdistance"]   # tonn * nm
            nTrips = len(myTrips) + len(refTrips)
        else:
            totCatch = totMyCatch
            totDistance = totMyDistance
            weightXdistance = s_my["weightXdistance"]                             # tonn * nm
            nTrips = len(myTrips)

        fossileFuel = self.rapportFuel *FUEL_FACTOR_BY_YEAR.get(self.rapportYear, FUEL_FACTOR_DEFAULT) # liter
        bioFuel = self.rapportFuel - fossileFuel
        totCO2 = fossileFuel * CO2_FACTOR  # kg CO2 per liter diesel 
        revenue = self.rapportRevenue  # kr
        totCO2perCatch = totCO2 *1000 / totCatch  if totCatch > 0 else 0            # kg CO2 per tonn fangst
        totCO2perRevenue = totCO2 / revenue if revenue > 0 else 0                   # kg CO2 per kr
        fuelPerCatch = self.rapportFuel *1000 / totCatch if totCatch > 0 else 0     # FUI: liter drivstoff per tonn fangst
        eeoi = totCO2 *1000 / weightXdistance if weightXdistance > 0 else 0         # EEOI: g CO2 per tonn NM


        self.outTextEdit.append(f"Total distanse : {totDistance:,.0f} nm")
        self.outTextEdit.append(f"Total fangst : {totCatch:,.0f} kg")
        self.outTextEdit.append(f"Total CO2-utslipp : {totCO2:,.0f} kg")
        self.outTextEdit.append(f"CO2-utslipp per fangst : {totCO2perCatch:,.0f} kg/tonn")
        self.outTextEdit.append(f"CO2-utslipp per omsetning : {totCO2perRevenue*1000:,.0f} g/kr")
        self.outTextEdit.append(f"Drivstoffbruk per fangst : {fuelPerCatch:,.0f} liter/tonn")
        self.outTextEdit.append(f"EEOI : {eeoi:,.0f} g CO2/tonn NM")   

        if self.rapportCompany:
            vessel = next((v for v in self.vessels or [] if v.id == self.vesselId), None)
            name = ", ".join(vessel.owners) if vessel and vessel.owners else self.vesselName
        else:
            name = self.vesselName

        self.lagreRapportExcel(RapportData(
            year=self.rapportYear,
            name=name,
            company=self.rapportCompany,
            electricityMWh=self.rapportShorePower / 1000,
            dieselL=self.rapportFuel,
            fossilL=fossileFuel,
            bioL=bioFuel,
            lngKg=self.rapportLNG + self.rapportLBG,
            lbgKg=self.rapportLBG,
            co2Tonn=totCO2 / 1000,
            distanceNm=totDistance,
            nTrips=nTrips,
            catchTonn=totCatch / 1000,
            fui=fuelPerCatch,
            eeoi=eeoi,
            intensityCatch=totCO2perCatch,
            intensityRevenue=totCO2perRevenue,
        ))

    def lagreRapportExcel(self, data: RapportData):
        """Save the sustainability figures in output/Baerekraft_<year>_<name>.xlsx."""
        os.makedirs(OUTDIR, exist_ok=True)
        safeName = "".join(c if c.isalnum() else "_" for c in data.name).strip("_") or "rapport"
        path = os.path.join(OUTDIR, f"Baerekraft_{data.year}_{safeName}.xlsx")
        try:
            writeRapportExcel(path, data)
        except PermissionError:
            QMessageBox.warning(self, "Lagre rapport", f"Kunne ikke skrive {path}.\nLukk filen i Excel og prøv igjen.")
            return
        self.outTextEdit.append(f"Bærekraftstall for {data.year} lagret i {path}")

    
    # -------------------------
    # KPI calculate button handler
    # -------------------------
    def kpi_button_clicked(self):
        """Handler for 'Beregn KPI'.

        If the input has changed, the KPIs are calculated in a separate thread (KPIWorker).
        Otherwise only the plots and files are made again from the stored results.
        """
        if self._busy:
            return

        # My vessel must be selected, otherwise the API returns trips for all vessels
        if self.vesselId is None:
            QMessageBox.information(self, "Beregn KPI", "Velg ditt fartøy i Innstillinger først.")
            self.setup_button_clicked()
            return

        # At least one KPI must be selected, otherwise there is nothing to plot or save
        kpiBoxes = [self.intensity, self.catch, self.fuel, self.fuelcost,
                    self.revenue, self.co2, self.dhd, self.vsme]
        if not any(box.isChecked() for box in kpiBoxes):
            QMessageBox.information(self, "Beregn KPI", "Velg minst én KPI som skal beregnes.")
            return

        # Get CheckBox states
        self.myCheckBoxes = checkBoxes(
            self.intensity.isChecked(),
            #self.fui.isChecked(),
            self.catch.isChecked(),
            self.fuel.isChecked(),
            self.fuelcost.isChecked(),
            self.revenue.isChecked(),
            self.co2.isChecked(),
            self.dhd.isChecked(),
            self.vsme.isChecked(),
            self.showRefG.isChecked()           
            )

        # Perform new calculations only when input parameters have changed
        if self.isInputChanged():
            # Disable the button without loosing focus
            self._busy = True
            self.calcButton.setDown(True)
            self.setInputChanged(False)

            self.outTextEdit.append("Starter KPI-beregning…")
            # Build KPI input
            self.this_GUIData = GUIData(
                endDate=self.stopDateEdit.date(),
                lengthG=getLengthGroups(self.vesselCombo.checked_items_data()),
                gearG=getGearGroups(self.gearCombo.checked_items_data()),
                specG=self.speciesCombo.checked_items_data(),
                locG=splitCatchLocation(self.locationText.toPlainText()),
                span=self.aggEdit.value(),
                noPeriods=self.resEdit.value(),
                myVesselId=self.vesselId,
                refVesselIds=tuple(self.refVesselIds),
            )

            # Start worker thread
            self._kpiThread = QThread()
            self._kpiWorker = KPIWorker(self.this_GUIData)

            self._kpiWorker.moveToThread(self._kpiThread)

            self._kpiWorker.progress.connect(self.outTextEdit.append)
            self._kpiWorker.finished.connect(self.on_kpi_finished)
            self._kpiWorker.error.connect(self.on_kpi_error)

            self._kpiThread.started.connect(self._kpiWorker.run)
        
            self._kpiWorker.finished.connect(self._kpiThread.quit)
            self._kpiWorker.finished.connect(self._kpiWorker.deleteLater)
            self._kpiThread.finished.connect(self._kpiThread.deleteLater)

            self._kpiWorker.error.connect(self._kpiThread.quit)
            self._kpiWorker.error.connect(self._kpiWorker.deleteLater)
            #self._kpiWorker.error.connect(self._kpiThread.deleteLater)


            self._kpiThread.start()

        # If no change in input parameters, just plot results
        else:
            today = datetime.today().strftime('%d-%m-%Y')
            norskLgroup = norsk_length_group(self.this_GUIData.lengthG)
            text = ("Lengdegruppe {vGroup}, Redskap {gGroup}, Dato: {today}").format(vGroup=norskLgroup, gGroup=self.this_GUIData.gearG, today=today)
            createPlots(self.KpiResults, self.this_GUIData, text, self.myCheckBoxes, PDF_FILE, JSON_FILE, CSV_FILE)
            self.outTextEdit.append(f"PLOT:   --->   {PDF_FILE}")
            self.outTextEdit.append(f"JSON:   --->   {JSON_FILE}")
            self.outTextEdit.append(f"CSV :    --->   {CSV_FILE}\n")
      
            
    def on_kpi_finished(self, result):
        """Store the KPI results, and make the plots, PDF, JSON and CSV files."""
        # Enable the calcButton
        self._busy = False
        self.calcButton.setDown(False)

        #self.setInputChanged(False)
        self.KpiResults = result
        today = datetime.today().strftime('%d-%m-%Y')
        norskLgroup = norsk_length_group(self.this_GUIData.lengthG)
        text = ("Lengdegruppe {vGroup}, Redskap {gGroup}, Dato: {today}").format(vGroup=norskLgroup, gGroup=self.this_GUIData.gearG, today=today)
        createPlots(self.KpiResults, self.this_GUIData, text, self.myCheckBoxes, PDF_FILE, JSON_FILE, CSV_FILE)
        self.outTextEdit.append(f"PLOT:   --->   {PDF_FILE}")
        self.outTextEdit.append(f"JSON:   --->   {JSON_FILE}")
        self.outTextEdit.append(f"CSV :    --->   {CSV_FILE}\n")
        
        
    def on_kpi_error(self, message):
        """Show the error, and mark the input as changed so the next click recalculates."""
        # Enable the calcButton
        self._busy = False
        self.calcButton.setDown(False)
        self.setInputChanged(True)

        self.statusBar().clearMessage()
        QMessageBox.critical(self, "KPI-feil", message)

    

    # -------------------------
    # Window close
    # -------------------------
    def closeEvent(self, event):
        """Wait for the vessel register thread if it is still running, and accept the close event."""
        try:
            if self._vesselThread.isRunning():
                self._vesselThread.quit()
                self._vesselThread.wait(5000)
        except RuntimeError:
            pass                # thread already finished and deleted
        event.accept()





        


