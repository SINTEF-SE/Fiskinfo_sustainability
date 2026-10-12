
from dataclasses import dataclass
from PySide6.QtCore import QDate


# Data classes shared by gui.py, KPI.py and plots.py.
# Kept in a separate module to avoid circular imports (gui -> kpi_worker -> KPI -> gui).

@dataclass(frozen=True)
class GUIData:
    endDate: QDate
    lengthG: list[str]
    gearG: list[str]
    specG: list[str]
    locG: list[str]
    span: int
    noPeriods: int
    myVesselId: int
    refVesselIds: tuple[int, ...]       # empty → all vessels matching the filters

@dataclass(frozen = True)
class checkBoxes:
    eeoi: bool
    fui: bool
    catch: bool
    fuel: bool
    fuelcost: bool
    revenue: bool
    co2: bool
    dhd: bool
    vsme: bool
    showRefG: bool
