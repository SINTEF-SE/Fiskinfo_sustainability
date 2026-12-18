"""Write the annual sustainability figures (Data for rapportering) to an Excel file."""
from dataclasses import dataclass

from openpyxl import Workbook
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.styles import Alignment, Border, Font, Side


@dataclass
class RapportData:
    """Figures shown in the report. Units as in the report table."""
    year: int
    name: str               # vessel name, or the company (rederi) name
    company: bool           # True if the figures apply to the whole company
    electricityMWh: float
    dieselL: float
    fossilL: float
    bioL: float
    lngKg: float            # LNG and LBG together
    lbgKg: float
    co2Tonn: float          # tonn CO2-ekv.
    distanceNm: float
    nTrips: int
    catchTonn: float        # tonn rundvekt
    fui: float              # liter drivstoff / tonn fangst
    eeoi: float             # g CO2-ekv. / (tonn fangst x nautiske mil)
    intensityCatch: float   # kg CO2-ekv. / tonn fangst
    intensityRevenue: float  # kg CO2-ekv. / NOK


THIN = Side(style="thin")
MEDIUM = Side(style="medium")
INT_FMT = '#,##0;-#,##0;"-"'        # thousands separator, zero shown as "-"
BOLD = Font(bold=True)


def _co2(before: str, after: str, bold: bool = False) -> CellRichText:
    """Rich text 'before' + 'CO' + subscript '2' + 'after'."""
    font = InlineFont(b=bold) if bold else InlineFont()
    sub = InlineFont(b=bold, vertAlign="subscript")
    return CellRichText(TextBlock(font, before + "CO"), TextBlock(sub, "2"), TextBlock(font, after))


def _box(ws, firstRow: int, rows: list, separators: set):
    """Write rows (label, value, number format, unit, bold) in columns B-D with a medium outer border.

    separators are the indexes of rows that get a thin line below them.
    """
    last = firstRow + len(rows) - 1
    for i, (label, value, fmt, unit, bold) in enumerate(rows):
        r = firstRow + i
        ws.cell(r, 2, label)
        valueCell = ws.cell(r, 3, value)
        valueCell.number_format = fmt
        valueCell.alignment = Alignment(horizontal="right")
        ws.cell(r, 4, unit).alignment = Alignment(indent=1)
        if bold:
            for c in (2, 3, 4):
                ws.cell(r, c).font = BOLD
        bottom = MEDIUM if r == last else (THIN if i in separators else None)
        for c in (2, 3, 4):
            ws.cell(r, c).border = Border(
                top=MEDIUM if r == firstRow else None,
                bottom=bottom,
                left=MEDIUM if c == 2 else None,
                right=MEDIUM if c == 4 else None,
            )
    return last


def writeRapportExcel(path: str, d: RapportData):
    """Write the report table to an Excel file. Raises PermissionError if the file is open in Excel."""
    wb = Workbook()
    ws = wb.active
    ws.title = f"Rapport {d.year}"
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 2
    ws.column_dimensions["B"].width = 34
    ws.column_dimensions["C"].width = 14
    ws.column_dimensions["D"].width = 44

    scope = "rederi" if d.company else "fartøy"

    ws["B2"] = "Rapporteringsår"
    ws["B2"].font = BOLD
    ws["C2"] = d.year
    ws["C2"].font = BOLD
    ws["C2"].alignment = Alignment(horizontal="center")
    ws["C2"].border = Border(bottom=THIN)
    ws["B3"] = "Rederi" if d.company else "Fartøy"
    ws["C3"] = d.name

    ws["B5"] = f"Energi og utslippsdata ({scope})"
    ws["B5"].font = BOLD

    last = _box(ws, 7, [
        ("Elektrisitet",            d.electricityMWh, INT_FMT, "MWh", False),
        ("Drivstoff (diesel)",      d.dieselL,        INT_FMT, "liter", False),
        (" - herav fossilt",        d.fossilL,        INT_FMT, "liter", False),
        (" - herav biodrivstoff",   d.bioL,           INT_FMT, "liter", False),
        ("LNG og LBG",              d.lngKg,          INT_FMT, "kg", False),
        (" - hvorav LBG",           d.lbgKg,          INT_FMT, "kg", False),
        (_co2("", "-utslipp totalt", bold=True), d.co2Tonn, INT_FMT, _co2("tonn ", "-ekv.", bold=True), True),
    ], separators={0, 3, 5})

    first = last + 2
    last = _box(ws, first, [
        ("Seilt distanse",                    d.distanceNm,       INT_FMT,  "nm", False),
        ("Antall turer",                      d.nTrips,           INT_FMT,  "turer", False),
        ("Fangstmengde",                      d.catchTonn,        INT_FMT,  "tonn (rundvekt)", False),
        ("Drivstoffintensitet (FUI*)",        d.fui,              "0.0",    "liter drivstoff/tonn fangst", False),
        ("Utslipp per tonn og nm (EEOI**)",   d.eeoi,             "0.00",   _co2("g ", "-ekv./(tonn fangst x nautiske mil)"), False),
        ("Klimagassintensitet fangst",        d.intensityCatch,   "0.00",   _co2("kg ", "-ekv./tonn fangst"), False),
        ("Klimagassintensitet omsetning",     d.intensityRevenue, "0.000",  _co2("kg ", "-ekv./NOK"), False),
    ], separators={0, 1, 2, 3, 4, 5})

    notes = [
        "* FUI: Fuel Use Intensity",
        "** EEOI: Energy Efficiency Operational Indicator. Dette er en dårlig indikator for fiskefartøy:",
        "     EEOI er laget for fraktefartøy som frakter last fra A til B. Et fiskefartøy seiler ofte langt uten fangst om bord,",
        "     og distansen på feltet sier lite om hvor effektivt det fisker.",
        "CO₂-utslippet omfatter bare fossil diesel (LNG og elektrisitet er ikke med)",
    ]
    for i, text in enumerate(notes):
        ws.cell(last + 2 + i, 2, text).font = Font(italic=True, size=9)

    wb.save(path)
