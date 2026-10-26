# -------------------------
# APP options
# -------------------------
APP_ICON = "SINTEF_FiskAgri_Main.png"
APP_TITLE = "FiskInfoPlattformen Bærekraftsmodul"

# -------------------------
# GUI options
# -------------------------
#-------------------------------
# Colors for buttons and fields
#-------------------------------
BG_BUTTON_COL = "#F1D014"
BG_FIELD_COL = "#91E7F7"
BG_OUTTEXT_COL = "#91E7F7"
#BG_MAINWINDOW_COL = "#D3F1FD"
BG_MAINWINDOW_COL = "#FFFFFFFF"
API_TEXT_COL = "#061EA8"

# -------------------------
# Group constants
# -------------------------
VESSEL_GROUPS = [
    "Alle", "< 11 m", "11-15 m",
    "15-21 m", "22-28 m", "> 28 m"
]

GEAR_GROUPS = [
    "Alle", "Not", "Garn", "Krokredskap", "Teine",
    "Trål", "Snurrevad", "Harpun", "Annet redskap", "Havbruk"
]

SPECIES_GROUPS = [
    "Unknown", "Capelin", "NorwegianSpringSpawningHerring", "OtherHerring",
    "Mackerel", "BlueWhiting", "NorwayPout", "Sandeels", "Argentines",
    "EuropeanSpratSea", "EuropeanSpratCoast", "MesopelagicFish",
    "TunaAndTunaishSpecies", "OtherPelagicFish", "AtlanticCod", "Haddock",
    "Saithe", "Gadiformes", "GreenlandHalibut", "GoldenRedfish", "Wrasse",
    "Wolffishes", "FlatFishOtherBottomFishAndDeepSeaFish", "SharkFish",
    "SkatesAndOtherChondrichthyes", "QueenCrab", "EdibleCrab", "RedKingCrab",
    "RedKingCrabOther", "NorthernPrawn", "AntarcticKrill",
    "CalanusFinmarchicus", "OtherShellfishMolluscaAndEchinoderm",
    "BrownSeaweed", "OtherSeaweed", "FreshWaterFish", "FishFarming",
    "MarineMammals", "Seabird", "Other"
]
#---------------------------------------
# Output files directory and file names
#---------------------------------------
OUTDIR      = 'output/'
DATADIR     = 'data/'
CSV_FILE    = OUTDIR + "kpi_Report.csv"
JSON_FILE   = OUTDIR + "kpi_Report.json"
PDF_FILE    = OUTDIR + "kpi_Report.pdf"

# ----------------------------------------------------------------------
# Optional file to get the vessel name from the vessel_Id
# If the file does not exist, the vessel name will be equal to vessel_Id
# ----------------------------------------------------------------------
VESSEL_REG_FILE = DATADIR + "vessels_reg.csv"

#-------------------------
# Conversion factors
#-------------------------
CO2_FACTOR = 2.662             # kg CO2 / liter drivstoff (MGO) (Fra Enova omregningskalkulator)
HOURS_IN_DAY = 24              # number of hours in a day
NM = 1852                      # nautisk mil i meter
KWH_FACTOR = 10.0548           # energi i kWh / liter drivstoff (MGO) (Fra Enova omregningskalkulator)

#------------------------------------------------------------------------------
# Approx. Price difference in NOK between normal diesel and marine diesel (MGO)
#------------------------------------------------------------------------------
PRICE_DIFF = 5  

#-------------------------
# Time formats
#-------------------------
TIME_FORMATS = [
    "%Y-%m-%dT%H:%M:%SZ",      # no fractional seconds
    "%Y-%m-%dT%H:%M:%S.%fZ",   # with fractional seconds
]

# Correction factor for fuel containing HVO, consumption per year. for 2027 HVO-factor is 8%
FUEL_FACTOR_BY_YEAR = {
    2025: 0.94,
    2026: 0.93,
    2027: 0.92,
    2028: 0.92,     # must be filled in when the HVO factor is known for 2028
}
FUEL_FACTOR_DEFAULT = 1.0      # used for years not in the table