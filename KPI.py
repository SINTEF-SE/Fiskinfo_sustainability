
# kpi_module.py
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
    """Create a fresh API client (reads token from env if not passed)."""
    return DatafangstClient()

def _safe_get_float(d: Dict[str, Any], key: str, default: float = 0.0) -> float:
    """Get numeric key safely from dict, coercing to float."""
    try:
        return float(d.get(key, default))
    except Exception:
        return default
    
def _safe_get_string(d: Dict[str, Any], key: str, default: str = '') -> str:
    """Get numeric key safely from dict, coercing to float."""
    try:
        return str(d.get(key, default))
    except Exception:
        return default
    
def _safe_get_dict(d: Mapping[str, Any], key: str, default: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    fallback: Dict[str, Any] = dict(default) if isinstance(default, dict) else {}
    """Get dictionary safely from dict, coercing to dict."""
    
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
        end = date.fromisoformat(tour["end"][:10])     # "yyyy-MM-dd"
        return (end.year, end.month) != first

    new_myList  = [t for t in myItems  if keep(t)]
    new_allList = [t for t in allItems if keep(t)]
    return new_myList, new_allList

def _getTripHours(startString, endString):
    startDateTime = _parse_utc_z_strptime(startString)
    endDateTime = _parse_utc_z_strptime(endString)
    timeDiff = endDateTime - startDateTime
    tripHours = timeDiff.total_seconds() / 3600   
    return tripHours  

def _parse_utc_z_strptime(s: str) -> datetime:
    last_err = None
    for fmt in TIME_FORMATS:
        try:
            dt = datetime.strptime(s, fmt)
            return dt.replace(tzinfo=timezone.utc)
        except ValueError as e:
            last_err = e
    raise ValueError(f"Unsupported datetime format for: {s}")

# ---------------------------------------------------------------------
# KPI: Calculate all KPIs
# ---------------------------------------------------------------------
def kpiCalculations(gd: GUIData, tripsArray: List[Dict[str, Any]], priceList: List[float]) -> dict[str, list]:
    
    """
        Calculates KPI metrics related to catch weight and catch value for a vessel
        compared to the average of a reference group.

        For each period in tripsArray:
        - trip[0] contains trips for the main vessel
        - trip[1] contains trips for all vessels in the reference group

        The function sums:
        - Catch weight (kg → tons)
        - Catch value (NOK → million NOK)

        It then calculates average values based on the number of vessels
        in gd.vesselRefIds.

        Returns a dictionary with 34 Lists as defined below
    
        """
        
    #----------------------------------------------------------------------------------------
    # Define Lists for all the calculated data, the first value defined here is the JSON key
    #----------------------------------------------------------------------------------------
    myEeoiList =                ["EEOI"]
    refEeoiList =               ["refEEOI"]
    myFuiList =                 ["FUI"]
    refFuiList =                ["refFUI"]
    myCuiList =                 ["CUI"]
    refCuiList =                ["refCUI"]
    myCatchList =               ["Fangst"]
    refCatchList =              ["refFangst"]
    myCatchValueList =          ["FangstVerdi"]
    refCatchValueList =         ["refFangstVerdi"]
    myFuelList =                ["Drivstofforbruk"]
    refFuelList =               ["refDrivstofforbruk"]
    myEnergyList =              ["Energiforbruk"]
    refEnergyList =             ["refEnergiforbruk"]
    myFuelCostList =            ["Drivstoffkostnad"]
    refFuelCostList =           ["refDrivstoffKostnad"]
    totCO2List =                ["TotaleCO2utslipp"]
    refTotCO2List =             ["refTotaleCO2utslipp"]
    myCO2PerTripList =          ["CO2utslippPerTur"]
    refCO2PerTripList =         ["refCO2utslippPerTur"]
    myDistanceList =            ["SeiltDistanse"]
    refDistanceList =           ["refSeiltDistanse"]
    myHoursList =               ["FiskeTimer"]
    refHoursList =              ["refFiskeTimer"]
    weightPerTripList =         ["FangstPerTur"]
    refWeightPerTripList =      ["refFangstPerTur"]
    catchValuePerTripList =     ["FangstVerdiPerTur"]
    refCatchValuePerTripList =  ["refFangstVerdiPerTur"]
    daysPerTripList =           ["DagerPerTur"]
    refDaysPerTripList =        ["refDagerPerTur"]
    fuelPerTripList =           ["DrivstofforbrukPerTur"]
    refFuelPerTripList =        ["refDrivstofforbrukPerTur"]
    distancePerTripList =       ["SeiltDistansePerTur"]
    refDistancePerTripList =    ["refSeiltDistansePerTur"]
    fuelCostPerTripList =       ["DrivstoffkostnadPerTur"]
    refFuelCostPerTripList =    ["refDrivstoffkostnadPerTur"]
    myRevPerTonWeightList =     ["NettoFortjenestePerTonnFangst"]
    refRevPerTonWeightList =    ["refNettoFortjenestePerTonnFangst"]
    myRevPerHourList =          ["NettoFortjenestePerTime"]
    refRevPerHourList =         ["refNettoFortjenestePerTime"]
    myCO2PerRevenueList =       ["UtslippPerFortjeneste"]
    refCO2PerRevenueList =      ["refUtslippPerFortjeneste"]
    
    #------------------------------------------
    # Calculate for all periods
    #------------------------------------------
    for i, period in enumerate(tripsArray):
        sumWeight = 0
        sumPrice = 0
        sumFuel = 0
        sumDistance = 0  
        sumRefWeight = 0
        sumRefPrice = 0
        sumRefFuel = 0
        sumRefDistance = 0
        sumHours = 0
        sumRefHours = 0
        sumRefWeightXdistance = 0
        sumWeightXdistance = 0
        myTrip = period[0] 
        noMyTrips = len(myTrip)

        #--------------------------------------------------
        # Calculate for all trips and aggregate over period
        #--------------------------------------------------
        for tur in myTrip:
            delivery = _safe_get_dict(tur, 'delivery')
            tripWeight = _safe_get_float(delivery, 'totalLivingWeight')
            sumWeight += tripWeight
            sumPrice += _safe_get_float(delivery, 'totalPriceForFisher')
            fuel = _safe_get_float(tur, 'fuelConsumption')
            if (fuel == 0):
                sumFuel += _safe_get_float(tur, 'fuelConsumptionEstimatedOnly')
            else:
                sumFuel += fuel

            tripDistance = _safe_get_float(tur, 'distance')
            sumDistance += tripDistance
            startString = _safe_get_string(tur, 'start')
            endString = _safe_get_string(tur, 'end')
            tripHours = _getTripHours(startString, endString)
            sumHours += tripHours
            tripDistance = _safe_get_float(tur, 'distance')
            sumWeightXdistance += tripWeight/1000*tripDistance/NM     # Aggregate over all tours

        energy = sumFuel*KWH_FACTOR/1000                                #(energi kWh -> MWh)
        eeoi = _div(sumFuel*CO2_FACTOR, sumWeightXdistance)*1000               #(kg CO2 / (ton*nm) → g CO2 / (ton*nm))
        fui = _div(sumFuel, sumWeight)*1000                                    #(liter / kg -> liter / ton )
        cui = _div(sumFuel*CO2_FACTOR, sumWeight)*1000                         #(kg CO2e / kg  -> kg CO2e / ton)
        fuelCost = sumFuel * priceList[i]                               # Total fuel cost in the period
        revPerTonWeight = _div((sumPrice - fuelCost), sumWeight)
        revPerHour = _div((sumPrice - fuelCost), sumHours)
        totCO2 = sumFuel*CO2_FACTOR                             # Total Co2 in the period
        CO2PerRevenue = _div(totCO2, sumPrice) * 1000               # (kg CO2e / NOK  ->  g CO2e / NOK)

        CO2PerTrip = _div(sumFuel*CO2_FACTOR, noMyTrips)             # average over all trips
        weightPerTrip = _div(sumWeight, noMyTrips)                   # average over all trips
        pricePerTrip = _div(sumPrice, noMyTrips)                     # average over all trips
        daysPerTrip = _div(_div(sumHours, HOURS_IN_DAY), noMyTrips)           # average over all trips
        fuelPerTrip = _div(sumFuel, noMyTrips)                         # average over all trips
        distancePerTrip = _div(sumDistance, noMyTrips)               # average over all trips
        fuelCostPerTrip = _div(fuelCost, noMyTrips)                  # average over all trips
                
        allTrips = period[1]
        noAllTrips = len(allTrips)


        #-------------------------------------------------------------------
        # Calculate for all reference group trips and aggregate over period
        #-------------------------------------------------------------------
        for tur in allTrips:
            delivery = _safe_get_dict(tur, 'delivery')
            tripRefWeight = _safe_get_float(delivery, 'totalLivingWeight')
            sumRefWeight += tripRefWeight
            sumRefPrice += _safe_get_float(delivery, 'totalPriceForFisher')
            refFuel = _safe_get_float(tur, 'fuelConsumption')
            if (refFuel == 0):
                sumRefFuel += _safe_get_float(tur, 'fuelConsumptionEstimatedOnly')
            else:
                sumRefFuel += refFuel

            tripRefDistance = _safe_get_float(tur, 'distance')
            sumRefDistance += tripRefDistance
            startString = _safe_get_string(tur, 'start')
            endString = _safe_get_string(tur, 'end')
            refHours = _getTripHours(startString, endString)
            sumRefHours += refHours
            sumRefWeightXdistance += tripRefWeight/1000*tripRefDistance/NM        # Aggregate over all tours
        
        ref_energy = sumRefFuel*KWH_FACTOR/1000                          #(energi kWh -> MWh)
        refFuelCost = sumRefFuel * priceList[i]
        ref_eeoi = _div(sumRefFuel*CO2_FACTOR, sumRefWeightXdistance)*1000     #(kg CO2 / (ton*nm) → g CO2 / (ton*nm))
        ref_fui = _div(sumRefFuel, sumRefWeight)*1000                          #(liter / ton)
        ref_cui = _div(sumRefFuel*CO2_FACTOR, sumRefWeight)*1000               #(kg CO2 / ton)
        refRevPerTonWeight = _div((sumRefPrice - refFuelCost),sumRefWeight)
        refRevPerHour = _div((sumRefPrice - refFuelCost), sumRefHours)
        
        refFuelCostPerTrip = _div(refFuelCost,noAllTrips)                   # average over all trips
        refFuelCost = _div(sumRefFuel * priceList[i], len(ID_REF_VESSELS))   # average over all trips
        refFuelPerTrip = _div(sumRefFuel, noAllTrips)                          # average over all trips
        refPricePerTrip = _div(sumRefPrice, noAllTrips)                      # average over all trips
        refDaysPerTrip = _div(_div(sumRefHours, HOURS_IN_DAY), noAllTrips)            # average over all trips
        refDistancePerTrip = _div(sumRefDistance, noAllTrips)                # average over all trips
        refCO2PerTrip = _div(sumRefFuel*CO2_FACTOR, noAllTrips)              # average over all trips
        refWeightPerTrip = _div(sumRefWeight, noAllTrips)                    # average over all trips
         
        refTotCO2 = _div(sumRefFuel*CO2_FACTOR, len(ID_REF_VESSELS)) #Average over all vessels in ref group
        sumRefWeight = _div(sumRefWeight, len(ID_REF_VESSELS))       #Average over all vessels in ref group
        sumRefPrice = _div(sumRefPrice, len(ID_REF_VESSELS))         #Average over all vessels in ref group
        sumRefFuel = _div(sumRefFuel, len(ID_REF_VESSELS))           #Average over all vessels in ref group
        ref_energy = _div(ref_energy, len(ID_REF_VESSELS))           #Average over all vessels in ref group
        refCO2PerRevenue = _div(refTotCO2, sumRefPrice) * 1000       #(kg CO2e / NOK  ->  g CO2e / NOK)

        #--------------------------------------------------
        # Append all results to lists
        #--------------------------------------------------
        myEeoiList.append(eeoi)                 
        refEeoiList.append(ref_eeoi)
        myFuiList.append(fui)     
        refFuiList.append(ref_fui) 
        myCuiList.append(cui)     
        refCuiList.append(ref_cui)   
        myCatchList.append(sumWeight / 1000)                                #(kg → tons)
        refCatchList.append(sumRefWeight / 1000)                            #(kg → tons)
        myCatchValueList.append(sumPrice / 1000 / 1000)                     #(NOK → million NOK)
        refCatchValueList.append(sumRefPrice / 1000 / 1000)                 #(NOK → million NOK)
        myFuelList.append(sumFuel / 1000)                                   #(Liter → kLiter)
        refFuelList.append(sumRefFuel / 1000)                               #(Liter → kLiter)
        myFuelCostList.append(fuelCost / 1000 / 1000)                       #(NOK → mill NOK)
        refFuelCostList.append(refFuelCost / 1000 / 1000)                   #(NOK → mill NOK)
        myEnergyList.append(energy)     
        refEnergyList.append(ref_energy) 
        myCO2PerTripList.append(CO2PerTrip / 1000)                          #(kg → tons)
        refCO2PerTripList.append(refCO2PerTrip / 1000)                      #(kg → tons)
        totCO2List.append(totCO2 / 1000)                                    #(kg → tons)
        refTotCO2List.append(refTotCO2 / 1000)                              #(kg → tons)
        myDistanceList.append(sumDistance)
        refDistanceList.append(sumRefDistance)
        myHoursList.append(sumHours)
        refHoursList.append(sumRefHours)
        weightPerTripList.append(weightPerTrip / 1000)                      #(kg → tons)
        refWeightPerTripList.append(refWeightPerTrip / 1000)                #(kg → tons)
        catchValuePerTripList.append(pricePerTrip / 1000 / 1000)            #(NOK → million NOK)
        refCatchValuePerTripList.append(refPricePerTrip / 1000 / 1000)      #(NOK → million NOK)
        daysPerTripList.append(daysPerTrip)
        refDaysPerTripList.append(refDaysPerTrip)
        fuelPerTripList.append(fuelPerTrip / 1000)                          #(Liter → kLiter)
        refFuelPerTripList.append(refFuelPerTrip / 1000)                    #(Liter → kLiter)
        distancePerTripList.append(distancePerTrip/NM)                    # (meter -> nautisk mil)
        refDistancePerTripList.append(refDistancePerTrip/NM)              # (meter -> nautisk mil)
        myRevPerTonWeightList.append(revPerTonWeight)                       #(1000 NOK / tonn)
        refRevPerTonWeightList.append(refRevPerTonWeight)                    #(1000 NOK / tonn)
        myRevPerHourList.append(revPerHour / 1000)                          #(NOK → 1000 NOK)
        refRevPerHourList.append(refRevPerHour / 1000)                       #(NOK → 1000 NOK)
        fuelCostPerTripList.append(fuelCostPerTrip / 1000 / 1000)           #(NOK → mill NOK)
        refFuelCostPerTripList.append(refFuelCostPerTrip /1000 / 1000)      #(NOK → mill NOK)
        myCO2PerRevenueList.append(CO2PerRevenue)
        refCO2PerRevenueList.append(refCO2PerRevenue)


    #--------------------------------------------------------------
    # resultDictionary to be returned
    #--------------------------------------------------------------
    resultDict =      {"myCatchList":               myCatchList}
    resultDict.update({"refCatchList":              refCatchList})
    resultDict.update({"myCatchValueList":          myCatchValueList})
    resultDict.update({"refCatchValueList":         refCatchValueList})
    resultDict.update({"myFuelList":                myFuelList})
    resultDict.update({"refFuelList":               refFuelList})
    resultDict.update({"myEnergyList":              myEnergyList})
    resultDict.update({"refEnergyList":             refEnergyList})
    resultDict.update({"myFuelCostList":            myFuelCostList})
    resultDict.update({"refFuelCostList":           refFuelCostList})
    resultDict.update({"totCO2List":                totCO2List})
    resultDict.update({"refTotCO2List":             refTotCO2List})
    resultDict.update({"myCO2PerTripList":          myCO2PerTripList})
    resultDict.update({"refCO2PerTripList":         refCO2PerTripList})
    resultDict.update({"myDistanceList":            myDistanceList})
    resultDict.update({"refDistanceList":           refDistanceList})
    resultDict.update({"myHoursList":               myHoursList})
    resultDict.update({"refHoursList":              refHoursList})
    resultDict.update({"weightPerTripList":         weightPerTripList})
    resultDict.update({"refWeightPerTripList":      refWeightPerTripList})
    resultDict.update({"catchValuePerTripList":     catchValuePerTripList})
    resultDict.update({"refCatchValuePerTripList":  refCatchValuePerTripList})
    resultDict.update({"daysPerTripList":           daysPerTripList})
    resultDict.update({"refDaysPerTripList":        refDaysPerTripList})
    resultDict.update({"fuelPerTripList":           fuelPerTripList})
    resultDict.update({"refFuelPerTripList":        refFuelPerTripList})
    resultDict.update({"distancePerTripList":       distancePerTripList})
    resultDict.update({"refDistancePerTripList":    refDistancePerTripList})
    resultDict.update({"myEeoiList":                myEeoiList})
    resultDict.update({"refEeoiList":               refEeoiList})
    resultDict.update({"myFuiList":                 myFuiList})
    resultDict.update({"refFuiList":                refFuiList})
    resultDict.update({"myCuiList":                 myCuiList})
    resultDict.update({"refCuiList":                refCuiList})
    resultDict.update({"myRevPerTonWeightList":     myRevPerTonWeightList})
    resultDict.update({"refRevPerTonWeightList":    refRevPerTonWeightList})
    resultDict.update({"myRevPerHourList":          myRevPerHourList})
    resultDict.update({"refRevPerHourList":         refRevPerHourList})
    resultDict.update({"fuelCostPerTripList":       fuelCostPerTripList})
    resultDict.update({"refFuelCostPerTripList":    refFuelCostPerTripList})
    resultDict.update({"myCO2PerRevenueList":       myCO2PerRevenueList})
    resultDict.update({"refCO2PerRevenueList":      refCO2PerRevenueList})


    return resultDict 


# ---------------------------------------------------------------------
#   getAllDatesInPeriod(endpoint, gd)
#
#   This function will calculate the time periods, and for each period
#   download all my trips and all trips for the reference group.
#   Output is an array with elements for each time period. 
#   Each time period element is an array including startDate, endDate,
#   myTrips dictionary and refGroupTrips dictionary
# ---------------------------------------------------------------------

def getAllTripsInPeriods(endpoint: str, gd: GUIData, periodArray: List[tuple[QDate, QDate]] ) -> tuple[int, list]:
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
        print("startDate: ", sDate)
        print("endDate: ", dateTuple[1])

        #lengthGroup = getLenghtGroups(gd.lengthG)

        client = _new_client()
        while True:
            page = client.get(
                endpoint, sDate=sDate, eDate=dateTuple[1],
                vesselGroups=gd.lengthG, gearGroups=gd.gearG,
                speciesGroups=gd.specG, locationGroups=gd.locG,
                vesselId = ID_MY_VESSEL, limit = page_size, offset = offset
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
                vesselId = ID_REF_VESSELS,  # reference group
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

        a = len(my_items)
        print("Date: ", dateTuple)
        print("Antall turer før ekskludering: ", a)
        # Now we must exclude trips that ended in the month before our period starts
        myNewItems, allNewItems = _excludeTrips(my_items, all_items, sDate)

        a = len(myNewItems)
        print ("Antall turer etter ekskludering: ", a)
        dataSet.append((myNewItems, allNewItems))
    
    return maxNoVessels, dataSet


def getPricesInPeriod(periodArray):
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
