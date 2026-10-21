from plot_helpers import save_figs_to_pdf, plot
from reports import createJsonItem, createJson, json_to_csv
from Options import*
import logging
import os

#---------------------------------------------------------------------------------------------
# Plot definitions, plotted in this order. Each entry:
#   (checkbox, png file, title, y-label, my key, ref key, show number of trips in bars)
# {months} in the title is replaced by the aggregation span. \n\n pushes the title upwards.
#---------------------------------------------------------------------------------------------
PLOTS = [
    ("eeoi",     "eeoi",                        "EEOI aggregert over {months} måneder",
                 "g CO2e / tonn / nm",                        "myEeoiList",            "refEeoiList",              False),
    ("fui",      "fui",                         "Fuel Use Intensity aggregert over {months} måneder",
                 "Liter / tonn fangst",         "myFuiList",             "refFuiList",               False),
    ("fui",      "cui",                         "Carbon Use Intensity aggregert over {months} måneder",
                 "kg CO2e / tonn fangst",       "myCuiList",             "refCuiList",               False),
    ("catch",    "fangst",                      "Fangst aggregert over {months} måneder",
                 "Tonn",                        "myCatchList",           "refCatchList",             False),
    ("catch",    "fangstPerTur",                "Gj. snittlig fangst per tur, {months} mnd perioder",
                 "Tonn",                        "weightPerTripList",     "refWeightPerTripList",     True),
    ("catch",    "fangstVerdi",                 "Fangstverdi aggregert over {months} måneder",
                 "mill. NOK",                   "myCatchValueList",      "refCatchValueList",        False),
    ("catch",    "fangstVerdiPerTur",           "Gj. snittlig fangstverdi per tur, {months} mnd perioder",
                 "mill. NOK",                   "catchValuePerTripList", "refCatchValuePerTripList", True),
    ("fuel",     "bunkersForbruk",              "Drivstofforbruk aggregert over {months} måneder",
                 "1000 liter",                  "myFuelList",            "refFuelList",              False),
    ("fuel",     "bunkersPerTur",               "Gj. snittlig drivstofforbruk per tur, {months} mnd perioder",
                 "1000 liter",                  "fuelPerTripList",       "refFuelPerTripList",       True),
    ("fuelcost", "bunkersKostnad",              "Drivstoffkostnad aggregert over {months} måneder",
                 "mill. NOK",                   "myFuelCostList",        "refFuelCostList",          False),
    ("fuelcost", "bunkersKostnadPerTur",        "Gj. snittlig drivstoffkostnad per tur, {months} måneder",
                 "mill. NOK",                   "fuelCostPerTripList",   "refFuelCostPerTripList",   True),
    ("revenue",  "RelativFortjenestePerFangst", "Relativ fortjeneste per tonn fangst, {months} mnd perioder",
                 "1000 NOK",                    "myRevPerTonWeightList", "refRevPerTonWeightList",   False),
    ("revenue",  "RelativFortjenestePerTime",   "Relativ fortjeneste per time, {months} mnd perioder",
                 "1000 NOK",                    "myRevPerHourList",      "refRevPerHourList",        False),
    ("co2",      "co2PerTur",                   "Gj. snittlig CO2e utslipp per tur, {months} mnd perioder",
                 "Tonn CO2e",                   "myCO2PerTripList",      "refCO2PerTripList",        True),
    ("co2",      "totalCo2Utslipp",             "Totale CO2e utslipp i perioden, {months} mnd perioder",
                 "Tonn CO2e",                   "totCO2List",            "refTotCO2List",            False),
    ("dhd",      "dagerPerTur",                 "Gj. snittlig antall dager per tur, {months} mnd perioder",
                 "Dager",                       "daysPerTripList",       "refDaysPerTripList",       True),
    ("dhd",      "distansePerTur",              "Gj. snittlig seilt distanse per tur, {months} mnd perioder",
                 "Nautiske mil",                "distancePerTripList",   "refDistancePerTripList",   True),
    ("dhd",      "Total distanse",              "Totalt seilt distanse, {months} mnd perioder",
                 "Nautiske mil",                "myDistanceList",         "refDistanceList",           True),
    ("vsme",     "UtslippPerSlagsinntekt",      "Totale utslipp delt på salgsinntekt (VSME krav), {months} mnd perioder",
                 " g CO2e / NOK",               "myCO2PerRevenueList",   "refCO2PerRevenueList",     False),
    ("vsme",     "energi",                      "Energiforbruk (VSME krav), {months} mnd perioder",
                 "MWh",                         "myEnergyList",          "refEnergyList",            False),
]

# TODO: Plot gjennomsnittlig aktive fisketimer per tur.
# Finn start og stopp tid for alle hal på en tur og summer for å finne totaltid per tur.
# Legg sammen alle turer i perioden.


def plot_kpi(x, myValue, refValue, title, yLabel, nVessels, text, tourLabel = None, allTourLabel = None, fname = "", showRefG = False):
    """Plot one KPI, with the reference group bars only if showRefG is True."""
    return plot(
        x, myValue,
        refValue if showRefG else None,
        title=title,
        yLabel=yLabel,
        text=text,
        label=f"Referanse\n{nVessels} båter",
        tourLabel = tourLabel,
        allTourLabel = allTourLabel if showRefG else None,
        fName=fname
    )

def createPlots(result, kpiData, text, checkBox, toPdfFile, toJsonFile, toCsvFile):
    """Make the selected plots and save them to the PDF file, and save the plotted data to JSON and CSV.

    Creates the output folders if missing. Does nothing if no KPI is selected.
    """
    os.makedirs(OUTDIR, exist_ok=True)      # output/ is in .gitignore, so it is missing in a fresh clone
    for path in (toPdfFile, toJsonFile, toCsvFile):
        folder = os.path.dirname(path)
        if folder:
            os.makedirs(folder, exist_ok=True)

    figList = []
    jsonCsvDataList = []
    kpi_results = result["kpi"]
    dateList = [(p[0], p[1]) for p in result["periods"]]

    #--------------------------------------
    # Plot all KPIs selected in the GUI
    #--------------------------------------
    for box, fileName, title, yLabel, myKey, refKey, showTrips in PLOTS:
        if not getattr(checkBox, box):
            continue

        fig = plot_kpi(dateList,
            kpi_results[myKey],
            kpi_results.get(refKey),
            title = title.format(months=kpiData.span) + "\n\n",
            yLabel = yLabel,
            nVessels = result["nVessels"],
            text = text,
            tourLabel = result["nTrips"] if showTrips else None,
            allTourLabel = result["allTrips"] if showTrips else None,
            fname = OUTDIR + fileName,
            showRefG = checkBox.showRefG
        )
        figList.append(fig)
        jsonCsvDataList.append(kpi_results[myKey])
        if checkBox.showRefG:
            jsonCsvDataList.append(kpi_results[refKey])

    # Nothing selected → nothing to save (createJsonItem needs at least one data list)
    if not figList:
        logging.warning("Ingen KPI valgt, ingen filer lagret")
        return

    #-------------------------------------------
    # Save all plotted figures to a pdf file
    #-------------------------------------------
    save_figs_to_pdf(
        figList,
        pdf_path=toPdfFile,
        metadata={
            "Title": "KPI-rapport",
            "Author": "Tore Syversen",
            "Keywords": "fiskeri, KPI, rapport",
        },
        close=True,   # free memory
        tight=True,   # prevent label clipping
    )

    #------------------------------------------
    # Save the data to JSON and CSV files
    #------------------------------------------
    jsonDict = createJsonItem(kpiData, result["nVessels"], result["periods"], jsonCsvDataList)
    createJson(jsonDict, toJsonFile)
    json_to_csv(jsonDict, toCsvFile)
