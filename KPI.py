
# KPI.py
from typing import List, Optional, Any, Dict, Mapping, MutableMapping, Iterable
import json
import math
from datetime import datetime, timezone
from datafangst_client import DatafangstClient
from Options import *
import Endpoints as ep

from gui_data import GUIData
from utility import noVessels
from datetime import date
from PySide6.QtCore import QDate


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------
def _div(a: float, b: float) -> float:
    """Safe division: returns nan when the denominator is zero."""
    return a / b if b else math.nan

def _new_client() -> DatafangstClient:
    """Create a new API client."""
    return DatafangstClient()

def _safe_get_float(d: Dict[str, Any], key: str, default: float = 0.0) -> float:
    """Get numeric key safely from dict, coercing to float."""
    try:
        return float(d.get(key, default))
    except Exception:
        return default
    
def _safe_get_string(d: Dict[str, Any], key: str, default: str = '') -> str:
    """Get key safely from dict, coercing to str. Returns default if it fails."""
    try:
        return str(d.get(key, default))
    except Exception:
        return default
    
def _safe_get_dict(d: Mapping[str, Any], key: str, default: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Get dictionary safely from dict, coercing to dict.

    Accepts a dict, a JSON object in a string or a list of (key, value) pairs.
    Returns a copy of default (or {}) if the value is missing or cannot be converted.
    """
    fallback: Dict[str, Any] = dict(default) if isinstance(default, dict) else {}
    
    try:
        value = d.get(key, None)
        if value is None:
            return fallback

        # Fast path for mappings
        if isinstance(value, (dict, Mapping, MutableMapping)):
            return dict(value)

        # JSON object in a string
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
                if isinstance(parsed, dict):
                    return parsed
                else:
                    return fallback
            except Exception:
                return fallback

        # Iterable of pairs (e.g., [("a", 1), ("b", 2)])
        if isinstance(value, Iterable) and not isinstance(value, (str, bytes)):
            try:
                return dict(value)  # will raise if not convertible
            except Exception:
                return fallback

        # Anything else is not acceptable
        return fallback
    except Exception:
        return fallback


def _excludeTrips(myItems, allItems, sDate):
    """Remove trips that end in the same month AND year as sDate."""
    first = (sDate.year(), sDate.month())

    def keep(tour):
        """True if the trip does not end in the month of sDate."""
        end = date.fromisoformat(tour["end"][:10])     # "yyyy-MM-dd"
        return (end.year, end.month) != first

    new_myList  = [t for t in myItems  if keep(t)]
    new_allList = [t for t in allItems if keep(t)]
    return new_myList, new_allList

def _getTripHours(startString, endString):
    """Return the trip duration in hours between two UTC time strings."""
    startDateTime = _parse_utc_z_strptime(startString)
    endDateTime = _parse_utc_z_strptime(endString)
    timeDiff = endDateTime - startDateTime
    tripHours = timeDiff.total_seconds() / 3600   
    return tripHours  

def _parse_utc_z_strptime(s: str) -> datetime:
    """Parse a UTC time string in one of the TIME_FORMATS.

    Raises ValueError if the format is not supported, e.g. for missing times.
    """
    last_err = None
    for fmt in TIME_FORMATS:
        try:
            dt = datetime.strptime(s, fmt)
            return dt.replace(tzinfo=timezone.utc)
        except ValueError as e:
            last_err = e
    raise ValueError(f"Unsupported datetime format for: {s}")

# ---------------------------------------------------------------------
# KPI definitions. Each entry:
#   (KPI name, my dict key, my JSON key, ref dict key, ref JSON key)
# The dict keys are used by plots.py, the JSON keys are the first element
# of each list and become column names in the JSON and CSV files.
# ---------------------------------------------------------------------
KPI_KEYS = [
#    KPI name             my dict key              my JSON key                      ref dict key                ref JSON key
    ("catch",             "myCatchList",           "Fangst",                        "refCatchList",             "refFangst"),
    ("catchValue",        "myCatchValueList",      "FangstVerdi",                   "refCatchValueList",        "refFangstVerdi"),
    ("fuel",              "myFuelList",            "Drivstofforbruk",               "refFuelList",              "refDrivstofforbruk"),
    ("energy",            "myEnergyList",          "Energiforbruk",                 "refEnergyList",            "refEnergiforbruk"),
    ("fuelCost",          "myFuelCostList",        "Drivstoffkostnad",              "refFuelCostList",          "refDrivstoffKostnad"),
    ("totCO2",            "totCO2List",            "TotaleCO2utslipp",              "refTotCO2List",            "refTotaleCO2utslipp"),
    ("co2PerTrip",        "myCO2PerTripList",      "CO2utslippPerTur",              "refCO2PerTripList",        "refCO2utslippPerTur"),
    ("distance",          "myDistanceList",        "SeiltDistanse",                 "refDistanceList",          "refSeiltDistanse"),
    ("hours",             "myHoursList",           "FiskeTimer",                    "refHoursList",             "refFiskeTimer"),
    ("weightPerTrip",     "weightPerTripList",     "FangstPerTur",                  "refWeightPerTripList",     "refFangstPerTur"),
    ("catchValuePerTrip", "catchValuePerTripList", "FangstVerdiPerTur",             "refCatchValuePerTripList", "refFangstVerdiPerTur"),
    ("daysPerTrip",       "daysPerTripList",       "DagerPerTur",                   "refDaysPerTripList",       "refDagerPerTur"),
    ("fuelPerTrip",       "fuelPerTripList",       "DrivstofforbrukPerTur",         "refFuelPerTripList",       "refDrivstofforbrukPerTur"),
    ("distancePerTrip",   "distancePerTripList",   "SeiltDistansePerTur",           "refDistancePerTripList",   "refSeiltDistansePerTur"),
    ("eeoi",              "myEeoiList",            "EEOI",                          "refEeoiList",              "refEEOI"),
    ("fui",               "myFuiList",             "FUI",                           "refFuiList",               "refFUI"),
    ("cui",               "myCuiList",             "CUI",                           "refCuiList",               "refCUI"),
    ("revPerTonWeight",   "myRevPerTonWeightList", "NettoFortjenestePerTonnFangst", "refRevPerTonWeightList",   "refNettoFortjenestePerTonnFangst"),
    ("revPerHour",        "myRevPerHourList",      "NettoFortjenestePerTime",       "refRevPerHourList",        "refNettoFortjenestePerTime"),
    ("fuelCostPerTrip",   "fuelCostPerTripList",   "DrivstoffkostnadPerTur",        "refFuelCostPerTripList",   "refDrivstoffkostnadPerTur"),
    ("co2PerRevenue",     "myCO2PerRevenueList",   "UtslippPerFortjeneste",         "refCO2PerRevenueList",     "refUtslippPerFortjeneste"),
]


def _sumTrips(trips: List[Dict[str, Any]]) -> Dict[str, float]:
    """Sum catch, value, fuel, distance and hours over all trips in a period."""
    s = {"n": len(trips), "weight": 0.0, "price": 0.0, "fuel": 0.0, "fuelFossil": 0.0,
         "distance": 0.0, "hours": 0.0, "weightXdistance": 0.0}

    for tur in trips:
        delivery = _safe_get_dict(tur, 'delivery')
        tripWeight = _safe_get_float(delivery, 'totalLivingWeight')
        tripDistance = _safe_get_float(tur, 'distance') / NM
        fuel = _safe_get_float(tur, 'fuelConsumption')
        if (fuel == 0):
            fuel = _safe_get_float(tur, 'fuelConsumptionEstimatedOnly')
        year = date.fromisoformat(tur["end"][:10]).year

        s["weight"] += tripWeight
        s["price"] += _safe_get_float(delivery, 'totalPriceForFisher')
        s["fuel"] += fuel
        s["fuelFossil"] += fuel * FUEL_FACTOR_BY_YEAR.get(year, FUEL_FACTOR_DEFAULT)
        s["distance"] += tripDistance
        s["hours"] += _getTripHours(_safe_get_string(tur, 'start'), _safe_get_string(tur, 'end'))
        s["weightXdistance"] += tripWeight/1000*tripDistance          # (ton * nm)

    return s


def _periodKpis(s: Dict[str, float], fuelPrice: float, nVessels: int) -> Dict[str, float]:
    """
    Calculate all KPIs for one period from the sums in s.
    Totals are averaged over nVessels (1 for my vessel, number of vessels for the ref group).
    Per trip values and intensities are calculated from the totals for all vessels.
    """
    n = s["n"]
    fuelCost = s["fuel"] * fuelPrice                                    # Total fuel cost in the period
    totCO2 = s["fuelFossil"] * CO2_FACTOR                                     # Total CO2 in the period (kg)

    return {
        "catch":             _div(s["weight"], nVessels) / 1000,                    # (kg → tonn)
        "catchValue":        _div(s["price"], nVessels) / 1000 / 1000,              # (NOK → mill NOK)
        "fuel":              _div(s["fuel"], nVessels) / 1000,                      # (liter → 1000 liter)
        "energy":            _div(s["fuel"]*KWH_FACTOR/1000, nVessels),             # (kWh → MWh)
        "fuelCost":          _div(fuelCost, nVessels) / 1000 / 1000,                # (NOK → mill NOK)
        "totCO2":            _div(totCO2, nVessels) / 1000,                         # (kg → tonn)
        "co2PerTrip":        _div(totCO2, n) / 1000,                                # (kg → tonn)
        "distance":          s["distance"],                                    # (meter), not averaged per vessel
        "hours":             s["hours"],                                            # not averaged per vessel
        "weightPerTrip":     _div(s["weight"], n) / 1000,                           # (kg → tonn)
        "catchValuePerTrip": _div(s["price"], n) / 1000 / 1000,                     # (NOK → mill NOK)
        "daysPerTrip":       _div(_div(s["hours"], HOURS_IN_DAY), n),
        "fuelPerTrip":       _div(s["fuel"], n) / 1000,                             # (liter → 1000 liter)
        "distancePerTrip":   _div(s["distance"], n),                           # (meter → nautisk mil)
        "eeoi":              _div(totCO2, s["weightXdistance"]) * 1000,             # (kg CO2 / (ton*nm) → g CO2 / (ton*nm))
        "fui":               _div(s["fuel"], s["weight"]) * 1000,                   # (liter / kg → liter / ton)
        "cui":               _div(totCO2, s["weight"]) * 1000,                      # (kg CO2e / kg → kg CO2e / ton)
        "revPerTonWeight":   _div(s["price"] - fuelCost, s["weight"]),              # (NOK / kg = 1000 NOK / tonn)
        "revPerHour":        _div(s["price"] - fuelCost, s["hours"]) / 1000,        # (NOK → 1000 NOK)
        "fuelCostPerTrip":   _div(fuelCost, n) / 1000 / 1000,                       # (NOK → mill NOK)
        "co2PerRevenue":     _div(totCO2, s["price"]) * 1000,                       # (kg CO2e / NOK → g CO2e / NOK)
    }


# ---------------------------------------------------------------------
# KPI: Calculate all KPIs
# ---------------------------------------------------------------------
def kpiCalculations(gd: GUIData, tripsArray: List[Dict[str, Any]], priceList: List[float]) -> dict[str, list]:

    """
        Calculates KPI metrics for a vessel compared to the average of a reference group.

        For each period in tripsArray:
        - period[0] contains trips for the main vessel
        - period[1] contains trips for all vessels in the reference group

        Totals for the reference group are averaged over the number of vessels
        in the reference group that has valid tours in the period.

        Returns a dictionary with one list per KPI_KEYS entry for my vessel and
        for the reference group (42 lists). The first element in each list is
        the JSON key, followed by one value per period.
        """

    resultDict = {}
    for name, myKey, myJson, refKey, refJson in KPI_KEYS:
        resultDict[myKey] = [myJson]
        resultDict[refKey] = [refJson]

    for i, (myTrips, refTrips) in enumerate(tripsArray):
        myKpis = _periodKpis(_sumTrips(myTrips), priceList[i], 1)
        #refKpis = _periodKpis(_sumTrips(refTrips), priceList[i], len(ID_REF_VESSELS))
        refKpis = _periodKpis(_sumTrips(refTrips), priceList[i], noVessels(refTrips))

        for name, myKey, myJson, refKey, refJson in KPI_KEYS:
            resultDict[myKey].append(myKpis[name])
            resultDict[refKey].append(refKpis[name])

    return resultDict


# ---------------------------------------------------------------------
#   getAllTripsInPeriods(endpoint, gd, periodArray)
#
#   This function will calculate the time periods, and for each period
#   download all my trips and all trips for the reference group.
#   Output is an array with elements for each time period. 
#   Each time period element is an array including startDate, endDate,
#   myTrips dictionary and refGroupTrips dictionary
# ---------------------------------------------------------------------

def getAllTripsInPeriods(endpoint: str, gd: GUIData, periodArray: List[tuple[QDate, QDate]] ) -> tuple[int, list]:
    """Fetch all trips for my vessel and the reference group in each period.

    The trips are filtered on the length, gear and species groups and catch areas in gd,
    and fetched with 100 trips per request. The start date is set one month earlier to
    include trips that started before the period, and trips ending in that month are removed.

    Returns (maxNoVessels, dataSet), where maxNoVessels is the largest number of reference
    vessels in any period, and dataSet is a list of (myTrips, refTrips) per period.
    """
    page_size = 100
    dataSet = []
    maxNoVessels = 0

    for dateTuple in periodArray:
         ##############################################
        # Collect data from all my trips in the period
        ##############################################   
        offset = 0
        my_items: List[Dict[str, Any]] = []

        # Set start date one month earlier to include trips that have started in prevoious period
        sDate = dateTuple[0].addMonths(-1)

        client = _new_client()
        while True:
            page = client.get(
                endpoint, sDate=sDate, eDate=dateTuple[1],
                vesselGroups=gd.lengthG, gearGroups=gd.gearG,
                speciesGroups=gd.specG, locationGroups=gd.locG,
                vesselId = gd.myVesselId, limit = page_size, offset = offset
            ) or {}
            
            if not page or not isinstance(page, list):
                break

            my_items.extend(page)
            if len(page) < page_size:
                break
            offset += page_size

                
        #####################################################################
        # Collect data from trips in the reference group in the period
        #####################################################################
        offset = 0
        all_items: List[Dict[str, Any]] = []

        while True:
            page = client.get(
                endpoint, sDate=sDate, eDate=dateTuple[1],
                vesselGroups=gd.lengthG, gearGroups=gd.gearG,
                speciesGroups=gd.specG, locationGroups=gd.locG,
                vesselId = list(gd.refVesselIds),  # reference group, empty → all vessels matching the filters
                limit = page_size, offset = offset
            ) or {}

            if not page or not isinstance(page, list):
                break

            all_items.extend(page)
            if len(page) < page_size:
                break
            offset += page_size

        periodNoVessels = noVessels(all_items)
        if (periodNoVessels > maxNoVessels):
            maxNoVessels = periodNoVessels

        # Now we must exclude trips that ended in the month before our period starts
        myNewItems, allNewItems = _excludeTrips(my_items, all_items, sDate)
        dataSet.append((myNewItems, allNewItems))
    
    return maxNoVessels, dataSet


def getPricesInPeriod(periodArray):
    """Return the fuel price (NOK/liter) for each period.

    Uses the SSB diesel price for the first month in the period minus PRICE_DIFF.
    If SSB does not return a price, the price becomes -PRICE_DIFF.
    """
    priceList = []
    ssb_client = _new_client()  # used only for request(); auth=False
    for dateTuple in periodArray:
        # SSB price for the month of sDate
        sDate=dateTuple[0]
        eDate=dateTuple[1]
        #ssb_url = _ssb_price_url(sDate, eDate)
        ssb_url =ep.build_ssb_url(ep.SSB_PRICE_BASE, sDate, eDate)
        ssb = ssb_client.request(endpoint=ssb_url, auth=False) or {}
        price_values = ssb.get('value') if isinstance(ssb, dict) else None
        price = (price_values[0] if price_values else 0) - PRICE_DIFF
        priceList.append(price)

    return priceList
