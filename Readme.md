# Sustainability_Report

This python program is used to collect data used in sustainability reporting for the fishing fleet. It uses the [API from Datafangst](https://api.dev.datafangst.orcalabs.no/swagger-ui/#/) to collect trip data and the [SSB API](https://data.ssb.no/api/pxwebapi/v2/tables/09654) to get fuel prices. The calculated KPIs are saved as JSON and CSV files, and graphs are produced as PNG files and collected in a PDF report.

## Installation and running

Python 3.10 or newer is required. The following libraries are necessary to run the program: ``PySide6``, ``matplotlib``, ``numpy``, ``requests`` and ``pandas``.

```bash
pip install PySide6 matplotlib numpy requests pandas
python Main.py
```

## Python files

A description of each class and function is found in [Functions.md](Functions.md).

| File | Description |
|---|---|
| ``Main.py`` | Starts the application and opens the main window |
| ``gui.py`` | Sets up the graphical user interface using PySide6, handles the buttons and menus |
| ``gui_data.py`` | Data classes ``GUIData`` (input parameters) and ``checkBoxes`` (selected KPIs) shared by the GUI and the calculations |
| ``gui_helpers.py`` | Overriding classes for PySide, e.g. ``MultiComboBox`` for multiple choice drop down menus |
| ``setup_dialog.py`` | The **Innstillinger** dialog for selecting my vessel and the reference group |
| ``kpi_worker.py`` | Runs data collection and KPI calculations in a separate thread, so the GUI does not freeze |
| ``KPI.py`` | Collects trips and fuel prices for each period, and implements the KPI calculations |
| ``datafangst_client.py`` | Implements get requests to the Datafangst API and the SSB API |
| ``Endpoints.py`` | Specifies the endpoints at Datafangst and SSB |
| ``plots.py`` | Defines which plots are made for each KPI check box, and creates the plots and output files |
| ``plot_helpers.py`` | Implements the bar plot, specifies how it should look, and saves all plots to a PDF file |
| ``reports.py`` | Produces JSON and CSV files of the calculated KPIs |
| ``utility.py`` | Utility methods, e.g. calculating periods, parsing vessel IDs, looking up vessel names and translating group names between Norwegian and the API names |
| ``Options.py`` | Options like colors, output and data files and conversion factors |

## How the program works

When **Beregn KPI** is pressed, the following steps are performed:

1. **Periods** (``utility.getPeriodDates``)
   A list of periods ``(startDate, endDate)`` is calculated, going backwards from **Sluttmåned**. Each period is **Aggregert tidsperiode** months long, and there are **Antall perioder** periods.

2. **Trips** (``KPI.getAllTripsInPeriods``)
   For each period, all trips are fetched from the Datafangst ``v1.0/trips`` endpoint, filtered on the selected length, gear and species groups and catch areas. Trips are fetched twice, once for my vessel and once for the reference group, using the vessel IDs selected in **Innstillinger** (see [Innstillinger](#innstillinger)). If the reference group is empty, all vessels matching the selected groups are used as reference. The API returns max 100 trips per request, so the requests are paged.
   The start date is set one month before the period starts, to include trips that started in the previous month and ended in the period. Trips that ended in this extra month are then removed.

3. **Fuel prices** (``KPI.getPricesInPeriod``)
   The diesel price for each period is fetched from SSB (table 09654, auto diesel). ``PRICE_DIFF`` (NOK/liter) is subtracted to approximate the price of marine diesel (MGO).

4. **KPI calculations** (``KPI.kpiCalculations``)
   For each period, the trips are summed (``_sumTrips``) and the KPIs are calculated (``_periodKpis``), see below.

5. **Plots and reports** (``plots.createPlots``)
   A plot is made for each KPI in the selected check boxes. The plots are saved as PNG files and collected in a PDF file, and the data is saved as JSON and CSV files.

Steps 1-4 run in a separate thread (``kpi_worker.py``) and progress is written to the text box. Step 5 runs when the calculation is finished. If **Beregn KPI** is pressed again without changing the input parameters, only step 5 is run again with the already calculated data. This makes it quick to change the selected KPIs or the **Vis data for referansegruppe** check box.

## KPI calculations

For each trip the following data from the Datafangst API is used:

| Data | API field |
|---|---|
| Catch weight (kg) | ``delivery.totalLivingWeight`` |
| Catch value (NOK) | ``delivery.totalPriceForFisher`` |
| Fuel (liter) | ``fuelConsumption``, or ``fuelConsumptionEstimatedOnly`` if it is 0 |
| Distance (meter) | ``distance`` |
| Trip time (hours) | ``end`` - ``start`` |

These are summed over all trips in the period, and the KPIs are calculated as follows:

| KPI | Calculation | Unit |
|---|---|---|
| Fangst | Total catch weight | tonn |
| Fangstverdi | Total catch value | mill. NOK |
| Drivstofforbruk | Total fuel | 1000 liter |
| Energiforbruk | Fuel × ``KWH_FACTOR`` | MWh |
| Drivstoffkostnad | Fuel × fuel price | mill. NOK |
| Totale CO2 utslipp | Fuel × ``CO2_FACTOR`` | tonn CO2e |
| EEOI | Fuel × ``CO2_FACTOR`` / Σ(catch weight × distance) per trip | g CO2e / (tonn × nm) |
| FUI | Fuel / catch weight | liter / tonn |
| CUI | Fuel × ``CO2_FACTOR`` / catch weight | kg CO2e / tonn |
| Relativ fortjeneste per tonn | (catch value - fuel cost) / catch weight | 1000 NOK / tonn |
| Relativ fortjeneste per time | (catch value - fuel cost) / trip hours | 1000 NOK / time |
| Utslipp per salgsinntekt (VSME) | CO2e / catch value | g CO2e / NOK |
| Fangst, fangstverdi, drivstoff, drivstoffkostnad, CO2, dager og distanse per tur | Total divided by number of trips | as above, days, nautical miles |

**Reference group:** Totals (catch, catch value, fuel, energy, fuel cost, CO2) are averaged per vessel, by dividing by the number of vessels that have trips in that period. Per trip values and intensities (EEOI, FUI, CUI, relative profit, CO2 per revenue) are calculated from the totals for all vessels in the group. The number of vessels shown in the plots is the largest number of vessels with trips in any of the periods.

**Periods without data:** If a KPI cannot be calculated for a period, e.g. because there are no trips or the catch is 0, the value is set to ``nan`` instead of stopping the calculation. No bar is drawn and the plot shows the text "ingen data". The value is ``null`` in the JSON file and an empty cell in the CSV file.

**Conversion factors** are specified in ``Options.py``:

| Constant | Value | Description |
|---|---|---|
| ``CO2_FACTOR`` | 2.662 | kg CO2 per liter fuel (MGO), from Enova |
| ``KWH_FACTOR`` | 10.0548 | kWh per liter fuel (MGO), from Enova |
| ``NM`` | 1852 | meters per nautical mile |
| ``PRICE_DIFF`` | 5 | NOK/liter, price difference between auto diesel and marine diesel |

### Adding a new KPI

1. In ``KPI.py``, calculate the value in ``_periodKpis`` and add a line to ``KPI_KEYS`` with the KPI name, the dictionary keys and the JSON keys for my vessel and the reference group.
2. In ``plots.py``, add a line to ``PLOTS`` with the check box, PNG file name, title, y-label and the dictionary keys.
3. To add a new check box, add it to ``checkBoxes`` in ``gui_data.py`` and to the GUI in ``gui.py`` (``__init__`` and ``kpi_button_clicked``).

## GUI

The GUI is made using PySide6. There are several input parameters in the GUI:

### Input data for KPI calculations
**Sluttmåned:** 
The end month and year for the calculations. The KPI calculations are performed up to and including this month/year.

**Aggregert tidsperiode:** 
This is the aggregated number of months over which the KPI's are calculated (1-24). For instance, setting this to 12 will calculate the KPI's over the last year, ending at **Sluttmåned**.

**Antall perioder bakover i tid fra sluttdato:** 
This is the number of periods in the KPI calculations (1-20). For instance, if **Aggregert tidsperiode** is 12, setting this to 3 will calculate the KPI's for the last 3 years.

**Lengdegruppe:** 
This is a dropdown menu to select the specific vessel length group. More than one can be selected. If none, or "Alle", is selected, all length groups are used.

**Redskapsgruppe:** 
This is a dropdown menu to select the specific gear group. More than one can be selected. If none, or "Alle", is selected, all gear groups are used.

**Artsgruppe:** 
This is a dropdown menu to select the specific species group. More than one can be selected. If none is selected, all species groups are used.

**Fangstfelt:** 
This is a text box where you can specify one or more catch areas, separated by comma or line breaks.

### KPI check boxes
There are several check boxes to select the type of KPI's to be calculated. At least one must be selected.

**EEOI**
Calculates the EEOI in the periods.

**FUI** 
Calculates FUI and CUI in the periods.

**Fangst og fangstverdi** 
Calculates the total catch and catch value in the period, as well as the average catch and catch value per trip.

**Drivstofforbruk**
Calculates the total fuel in the period and the average fuel per trip.

**Drivstoffkostnad**
Calculates the total fuel costs in the periods, and the average costs per trip.

**Relativ fortjeneste** 
Calculates the average profit per tonn catch and the average profit per hour in the period.

**CO2 utslipp** 
Calculates the total emitted CO2 in the period, and the average CO2 per trip.

**Dager, timer, distanse** 
Calculates the average number of days and distance per trip.

**VSME**
Calculates the emitted CO2 per revenue and the energy consumption, as specified by VSME.

**Vis data for referansegruppe**
Check this if the data for a reference group shall be included in the plots and reports.

### Innstillinger

The menu item **Innstillinger** opens a dialog where my vessel and the reference group are selected:

**Mitt fartøy (Fiskeridir-ID):**
The ``fiskeridirVesselId`` from the Directorate of Fisheries for my vessel. Only digits are accepted.

**Fartøynavn:**
Read only field showing the name of my vessel, looked up in the vessel register file (see [Vessel register](#vessel-register)) while the ID is typed. This makes it easy to check that the ID is correct. If the ID is not found, "Ukjent fartøy-ID" is shown in red, and if the file is missing, "Fant ikke data/vessels_reg.csv" is shown in red.

**Referansegruppe (Fiskeridir-ID):**
The ``fiskeridirVesselId`` of the vessels in the reference group, separated by comma, semicolon, space or line breaks. Duplicates are removed. If the field is empty, all vessels matching the selected length, gear and species groups are used as reference group.

The input is checked when **OK** is pressed. The selected values are stored in ``settings.ini`` in the program directory and loaded the next time the program starts. The first time, or if ``settings.ini`` is missing, no vessel is selected, and pressing **Beregn KPI** opens **Innstillinger** so my vessel can be selected first. Changing the vessels means that the KPIs are recalculated the next time **Beregn KPI** is pressed.

### Data for testing the API endpoints

The menu **Datafangst API** has items for calling the different endpoints directly. The following options are used for these calls:

**Mitt fartøy**
Check this if you want data only for my vessel (selected in **Innstillinger**), otherwise you will get data for all vessels in the selected length- and gear groups.

**Vis API respons**
Check this if you want to print out the complete response from the API call (may be a lot of data).

**Lagre API-data som CSV**
Saves the API response as a CSV file in the output directory. Nested fields become separate columns (e.g. ``fiskeridir.length``), lists are written as readable text in one cell, and columns that are empty for all items are removed. The vessel owners column (``fiskeridir.owners``) is not saved, since owners may be private persons.

**Legge til data i filen** 
Appends the data to the CSV file instead of overwriting it.

**Max antall responser**
Specifies the maximum number of items reported from the **Get Trips** call, default is 100, can be smaller but not higher.

## Output data
All produced data are stored in the output directory specified in ``Options.py`` (``output/``), which is created if it does not exist:

| File | Content |
|---|---|
| ``kpi_Report.pdf`` | All plots collected in one PDF file |
| ``kpi_Report.json`` | Input parameters, my vessel (name from the vessel register) and the reference group vessels, and the KPI values for each period |
| ``kpi_Report.csv`` | Same data as the JSON file, in CSV format |
| ``*.png`` | One file per plot |

All CSV files, both the KPI report and the API data, are formatted for Norwegian Excel: semicolon as separator, decimal comma and UTF-8 with BOM, so that they open correctly with a double click. To read them in other programs, specify the format, e.g. ``pd.read_csv(file, sep=";", decimal=",")`` in pandas.

## Vessel register

Vessel names are looked up in ``data/vessels_reg.csv`` (``VESSEL_REG_FILE`` in ``Options.py``), using ``utility.getVesselName``. The names are used in the **Fartøynavn** field in **Innstillinger** and as ``vesselName`` in the JSON and CSV reports.

The file is optional and is not included in the repository (``data/`` is in ``.gitignore``). To create it, run **Datafangst API → Vessels → Get Vessels** with **Lagre API-data som CSV** checked, and copy ``output/vessels.csv`` to ``data/vessels_reg.csv``. Only the columns ``fiskeridir.id`` and ``fiskeridir.name`` are used.

The file is read the first time a name is looked up, and kept in memory until the program is closed. A new version of the file is therefore not used until the program is restarted. If the file is missing, or the ID or name is not found, ``getVesselName`` returns the ID as text.

## Other information

The textbox will show the progress of the KPI calculations, and the output from API calls. 

So far, authorisation is not implemented and used. My vessel and the reference group are selected in **Innstillinger**, see [Innstillinger](#innstillinger).

### Known limitations

- Trips without a start or end time (e.g. ongoing trips) stop the calculation with an error.
- Distance and hours for the reference group are not averaged per vessel.
- The number of reference vessels shown in the plots is the largest number in any period, while the averages in each period use the number of vessels with trips in that period.
- The fuel price used for a period is the SSB price for the first month in the period. If SSB does not return a price, the price is set to ``-PRICE_DIFF``.
- If a request to the API fails while trips are fetched, the calculation continues with the trips fetched so far.
