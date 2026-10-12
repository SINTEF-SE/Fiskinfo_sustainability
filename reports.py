
import json
import logging
from Options import*
import math
import csv
from utility import getVesselName

#--------------------------------------------
# Helpers
#--------------------------------------------

def _getKeys(jsonData):
    """
    Extracts the top‑level keys and the dataArray keys from a JSON‑like dict.

    Returns:
        keys1 : keys from the main metadata section
        keys2 : keys from the first row in dataArray
        dArr  : the full dataArray list
    """
    dArr = jsonData['dataArray']
    jsonData = jsonData.copy()      # avoid mutating caller's data
    jsonData.pop('dataArray')

    keys1 = jsonData.keys()
    keys2 = dArr[0].keys()

    return keys1, keys2, dArr


def _csvValue(v):
    """Format a value for Norwegian Excel: lists joined, decimal comma, None as empty cell."""
    if v is None:
        return ""
    if isinstance(v, (list, tuple)):
        return ", ".join(str(x) for x in v)
    if isinstance(v, float):
        return f"{v:.4f}".replace(".", ",")
    return v


#------------------------------
# API
#------------------------------

def createJsonItem(kpi_data, nVessels, periodArray, dataList):
        
    """
    Creates a JSON‑ready dictionary containing vessel info and KPI values.

    - Extracts dataset names from dataDict (first element of each list)
    - Matches KPI values to each period in periodArray
    - Builds a list of rows, each with startDate, endDate, and KPI values

    Returns a dictionary with vessel metadata and a 'dataArray' list of rows.
    """

    #print(dataList)
    # ---- Static vessel metadata ----
    data = {
        "vessel_Id": kpi_data.myVesselId,
        "refVessels": list(kpi_data.refVesselIds),
        "vesselName": getVesselName(kpi_data.myVesselId) ,
        "numberOfRefVessels": nVessels,
        "group": kpi_data.lengthG,
        "gear": kpi_data.gearG,
        "specie": kpi_data.specG,
        "aggregatedMonths": kpi_data.span,
        "NumberOfPeriods": kpi_data.noPeriods,
    }

    dataset_names = []
    cleaned_data = []

    for arr in dataList:
        dataset_names.append(arr[0])        # first element is the dataset name
        cleaned_data.append(arr[1:])        # The rest of the elements are data values

    # ---- Index arrays ----
    #keys = list(cleaned_data.keys())
    num_points = len(cleaned_data[0])       # The number of data point in each element, ie. the number of date spans
            
    # ---- Construct json data rows ----
    jsonArray = []
    for dateSpan in range(num_points):
        startDate = periodArray[dateSpan][0].toString('dd-MM-yyyy')
        endDate   = periodArray[dateSpan][1].toString('dd-MM-yyyy')

        row = {
            "startDate": startDate,
            "endDate": endDate
        }

        for i in range(len(dataset_names)):
            dataset_name = dataset_names[i]
            value = cleaned_data[i][dateSpan]
            row[dataset_name] = None if isinstance(value, float) and math.isnan(value) else value

        jsonArray.append(row)

    data["dataArray"] = jsonArray

    return data



def createJson(data, jsonFile):   
    """
    Writes the given data to a JSON file.

    - Saves 'data' to the file path given by jsonFile (UTF‑8, pretty‑printed)
    """
    
    with open(jsonFile, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)
    
    logging.info(f"JSON file saved: {jsonFile}")

    

def json_to_csv(jsonData, toCsvFile): 
    """
    Writes JSON‑style KPI data to a CSV file formatted for Norwegian Excel
    (semicolon separator, decimal comma, UTF‑8 with BOM).

    - Writes top‑level metadata
    - Writes column headers for the KPI table
    - Writes each row from dataArray
    """

    keys1, keys2, dataArray = _getKeys(jsonData)

    try:
        with open(toCsvFile, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f, delimiter=";")

            # Main metadata
            writer.writerow(keys1)
            writer.writerow(_csvValue(jsonData[k]) for k in keys1)
            writer.writerow([])                                 # blank line

            # KPI table
            writer.writerow(keys2)
            for item in dataArray:
                writer.writerow(_csvValue(item[k]) for k in keys2)

        logging.info(f"CSV file saved: {toCsvFile}")

    except Exception as e:
        logging.error(f"Error writing CSV file: {str(e)}")



