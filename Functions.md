# Function reference

Description of the classes and functions in each Python file. See [Readme.md](Readme.md) for an overview of how the program works.

Functions starting with ``_`` are internal helpers used only inside their own file.

**Contents:**
[Main.py](#mainpy) ·
[gui.py](#guipy) ·
[gui_data.py](#gui_datapy) ·
[gui_helpers.py](#gui_helperspy) ·
[setup_dialog.py](#setup_dialogpy) ·
[kpi_worker.py](#kpi_workerpy) ·
[KPI.py](#kpipy) ·
[datafangst_client.py](#datafangst_clientpy) ·
[Endpoints.py](#endpointspy) ·
[plots.py](#plotspy) ·
[plot_helpers.py](#plot_helperspy) ·
[reports.py](#reportspy) ·
[utility.py](#utilitypy) ·
[Options.py](#optionspy)

---

## Main.py

Entry point. Creates the ``QApplication`` and the ``MainWindow``, calls ``inputChanged()`` once so the start date is calculated, and starts the Qt event loop.

---

## gui.py

### ``_safe_int(text, default=0) -> int``
Converts ``text`` to ``int``. Returns ``default`` if the text is not a whole number. Used for the **Max antall responser** field.

### class ``MainWindow(QMainWindow)``
The main window with input fields, KPI check boxes, API test options, menus and the output text box.

#### ``__init__()``
- Loads my vessel and the reference group from ``settings.ini`` (``QSettings``) in the program directory. If the file is missing or invalid, no vessel is selected (``vesselId = None``) and the reference group is empty.
- Builds the window layout, the input fields, the check boxes and the menus **Datafangst API**, **Pef** and **Innstillinger**.
- Creates a shared ``DatafangstClient`` for the API menu items, and connects its ``progress`` signal to the text box.

#### ``inputChanged()``
Called when any KPI input field changes. Calculates ``self.startDate`` (first day of the first month in the first period) from **Sluttmåned**, **Aggregert tidsperiode** and **Antall perioder**, and marks the input as changed so the KPIs are recalculated on the next **Beregn KPI**.

#### ``setInputChanged(state)`` / ``isInputChanged() -> bool``
Set and read the flag that tells whether the KPIs must be recalculated.

#### ``printout(response)``
Writes the API response as pretty printed JSON to the text box, if **Vis API respons** is checked.

#### API menu handlers
Each handler calls one Datafangst or SSB endpoint, writes the response to the text box (``printout``), and saves it as CSV in ``output/`` if **Lagre API-data som CSV** is checked (appended if **Legge til data i filen** is checked). Where marked, only my vessel is used if **Mitt fartøy** is checked.

| Method | Endpoint | Parameters | Auth | CSV file |
|---|---|---|---|---|
| ``getGear_button_clicked`` | ``E_GEAR`` | – | no | ``gear.csv`` |
| ``getGearGroups_button_clicked`` | ``E_GEAR_GROUPS`` | – | no | ``gearGroups.csv`` |
| ``getGearMainGroups_button_clicked`` | ``E_GEAR_MAIN_GROUPS`` | – | no | ``gearMainGroups.csv`` |
| ``getVessels_button_clicked`` | ``E_VESSELS`` | – | yes | ``vessels.csv`` |
| ``getVesselsFuel_button_clicked`` | ``E_VESSEL_FUEL`` | dates | yes | ``vesselsFuel.csv`` |
| ``getVesselsLiveFuel_button_clicked`` | ``E_VESSEL_LIVE_FUEL`` | – | yes | ``vesselsLiveFuel.csv`` |
| ``getVesselsBenchmarks_button_clicked`` | ``E_VESSEL_BENCHMARKS`` | – | yes | ``benchmarks.csv`` |
| ``getUser_button_clicked`` | ``E_USER`` | – | yes | ``user.csv`` |
| ``getTrips_button_clicked`` | ``E_TRIPS`` | dates, length, gear, species, my vessel, limit | no | ``trips.csv`` |
| ``getAvTripBenchmarks_button_clicked`` | ``E_TRIP_AVG`` | dates, length, gear, my vessel | no | ``avTripBenchmarks.csv`` |
| ``getEEOI_button_clicked`` | ``E_EEOI`` | dates | yes | ``EEOI.csv`` |
| ``getAvEEOI_button_clicked`` | ``E_AVG_EEOI`` | dates, length, gear, species, my vessel | yes | ``avEEOI.csv`` |
| ``getHaul_button_clicked`` | ``E_HAULS`` | dates, length, gear, species, catch areas, my vessel | yes | ``haul.csv`` |
| ``getPrice_button_clicked`` | SSB table 09654 | dates | no | ``price.csv`` |

``getTrips_button_clicked`` also writes the number of trips to the text box. It fetches only one page (max 100 trips), unlike the KPI calculation which pages through all trips.

#### ``pef_button_clicked()``
Placeholder for the PEF calculation. Shows "Ikke implementert ennå".

#### ``setup_button_clicked()``
Opens ``SetupDialog``. If **OK** is pressed, my vessel and the reference group are updated, saved to ``settings.ini``, and ``inputChanged()`` is called so the KPIs are recalculated. The selection is written to the text box.

#### ``kpi_button_clicked()``
Handler for **Beregn KPI**.
1. Returns if a calculation is already running. If no vessel is selected, opens **Innstillinger** instead. Shows a message if no KPI check box is selected.
2. Stores the check box states in ``self.myCheckBoxes``.
3. If the input has changed: builds a ``GUIData`` object from the input fields, and runs ``KPIWorker`` in a separate ``QThread``. The results arrive in ``on_kpi_finished`` or ``on_kpi_error``.
4. If the input has not changed: only redraws the plots and files from the stored results (``createPlots``). This is used when only the KPI check boxes or **Vis data for referansegruppe** are changed.

#### ``on_kpi_finished(result)``
Called when ``KPIWorker`` is finished. Stores the results in ``self.KpiResults``, makes the plots, PDF, JSON and CSV files (``createPlots``), and writes the file names to the text box.

#### ``on_kpi_error(message)``
Called if ``KPIWorker`` fails. Marks the input as changed (so the next click recalculates instead of showing old results) and shows the error message.

#### ``closeEvent(event)``
Accepts the close event. Placeholder for clean up when the window is closed.

---

## gui_data.py

Data classes shared by the GUI and the calculations. Kept in a separate file to avoid circular imports.

### class ``GUIData`` (frozen dataclass)
Input parameters for one KPI calculation.

| Field | Type | Description |
|---|---|---|
| ``endDate`` | ``QDate`` | **Sluttmåned** |
| ``lengthG`` | ``list[str]`` | Length groups, API names (e.g. ``TwentyEightAndAbove``) |
| ``gearG`` | ``list[str]`` | Gear groups, API names (e.g. ``Trawl``) |
| ``specG`` | ``list[str]`` | Species groups |
| ``locG`` | ``list[str]`` | Catch areas |
| ``span`` | ``int`` | Months per period |
| ``noPeriods`` | ``int`` | Number of periods |
| ``myVesselId`` | ``int`` | Fiskeridir ID of my vessel |
| ``refVesselIds`` | ``tuple[int, ...]`` | Fiskeridir IDs of the reference group, empty means all vessels matching the filters |

### class ``checkBoxes`` (frozen dataclass)
The state of the KPI check boxes: ``eeoi``, ``fui``, ``catch``, ``fuel``, ``fuelcost``, ``revenue``, ``co2``, ``dhd``, ``vsme`` and ``showRefG``. The names are used in ``plots.PLOTS`` to select which plots are made.

---

## gui_helpers.py

### class ``MultiComboBox(QComboBox)``
Drop down menu where more than one item can be checked. Used for length, gear and species groups. The checked items are shown as comma separated text, shortened with "…" if it does not fit.

| Method | Description |
|---|---|
| ``Delegate.sizeHint`` | Sets a minimum height of 20 px for each item in the list |
| ``__init__`` | Makes the combo box read only, and connects clicks and data changes |
| ``resizeEvent`` | Updates the shortened text when the width changes |
| ``get_model() -> QStandardItemModel`` | Returns the item model with the correct type |
| ``handle_item_press(index)`` | Toggles the check box of the clicked item |
| ``update_text()`` | Shows the checked items as text in the combo box |
| ``add_item(text, checked=False, data=None)`` | Adds one item. ``data`` defaults to ``text`` |
| ``add_items(texts, checklist=None, datalist=None)`` | Adds several items, with optional check states and data |
| ``checked_items_data() -> list`` | Data values of the checked items |
| ``checked_items_text() -> list[tuple]`` | ``(text, data)`` of the checked items |
| ``sizeHint`` / ``minimumSizeHint`` | Default width 80 px |
| ``showPopup`` | Opens the list with a fixed width of 250 px |

---

## setup_dialog.py

### class ``SetupDialog(QDialog)``
The **Innstillinger** dialog for my vessel and the reference group. After **OK**, the selected values are in ``dialog.myVesselId`` and ``dialog.refVesselIds``.

#### ``__init__(myVesselId, refVesselIds, parent=None)``
Creates the fields **Mitt fartøy** (digits only), **Fartøynavn** (read only) and **Referansegruppe** (one or more IDs), filled with the current values.

#### ``updateVesselName(text)``
Called when the ID of my vessel changes. Looks up the vessel name with ``getVesselName``, and shows it in the **Fartøynavn** field. Shows "Ukjent fartøy-ID" or "Fant ikke …" in red if the ID or the vessel register file is not found.

#### ``accept()``
Checks the input when **OK** is pressed. Shows a warning and keeps the dialog open if my vessel is empty or the reference group contains something other than numbers. Otherwise stores the values and closes the dialog.

---

## kpi_worker.py

### class ``KPIWorker(QObject)``
Runs data collection and KPI calculations in a separate thread, so the GUI does not freeze.

Signals: ``progress(str)`` (status text), ``finished(dict)`` (results), ``error(str)`` (error message).

#### ``__init__(kpiData)``
Stores the ``GUIData`` input.

#### ``run()``
Runs the calculation steps and emits ``progress`` between them:
1. ``getPeriodDates`` – periods
2. ``getAllTripsInPeriods`` – trips for my vessel and the reference group
3. ``getPricesInPeriod`` – fuel prices
4. ``kpiCalculations`` – KPIs

Emits ``finished`` with a dict containing ``periods``, ``kpi`` (from ``kpiCalculations``), ``nVessels`` (largest number of reference vessels in any period), ``nTrips`` and ``allTrips`` (number of trips per period for my vessel and the reference group). Any exception is sent as ``error``.

---

## KPI.py

### Helpers

| Function | Description |
|---|---|
| ``_div(a, b) -> float`` | Safe division, returns ``nan`` when ``b`` is 0 |
| ``_new_client() -> DatafangstClient`` | Creates a new API client |
| ``_safe_get_float(d, key, default=0.0)`` | Reads ``d[key]`` as ``float``, returns ``default`` if missing or not a number |
| ``_safe_get_string(d, key, default='')`` | Reads ``d[key]`` as ``str`` |
| ``_safe_get_dict(d, key, default=None)`` | Reads ``d[key]`` as ``dict``. Accepts a dict, a JSON string or a list of pairs, otherwise returns ``default`` or ``{}`` |
| ``_excludeTrips(myItems, allItems, sDate)`` | Removes trips that end in the same month and year as ``sDate`` from both lists. Used to remove trips from the extra month fetched before each period |
| ``_getTripHours(startString, endString) -> float`` | Trip duration in hours |
| ``_parse_utc_z_strptime(s) -> datetime`` | Parses a UTC time string (``TIME_FORMATS`` in ``Options.py``). Raises ``ValueError`` for other formats, including missing times |

### ``KPI_KEYS``
List of all KPIs. Each entry is ``(KPI name, my dict key, my JSON key, ref dict key, ref JSON key)``. The KPI name matches the keys returned by ``_periodKpis``, the dict keys are used by ``plots.py``, and the JSON keys become column names in the JSON and CSV files.

### ``_sumTrips(trips) -> dict``
Sums over all trips in a period: number of trips ``n``, catch weight (kg), catch value (NOK), fuel (liter, ``fuelConsumption`` or ``fuelConsumptionEstimatedOnly`` if 0), distance (m), hours, and Σ(catch weight × distance) in tonn × nm (used for EEOI).

### ``_periodKpis(s, fuelPrice, nVessels) -> dict``
Calculates all KPIs for one period from the sums ``s``. Totals (catch, value, fuel, energy, fuel cost, CO2) are divided by ``nVessels``. Per trip values and intensities (EEOI, FUI, CUI, relative profit, CO2 per revenue) are calculated from the sums for all vessels. Values that cannot be calculated (division by 0) are ``nan``. See the KPI table in [Readme.md](Readme.md#kpi-calculations) for formulas and units.

### ``kpiCalculations(gd, tripsArray, priceList) -> dict``
Calculates the KPIs for all periods. ``tripsArray[i]`` is ``(myTrips, refTrips)`` for period ``i`` and ``priceList[i]`` is the fuel price. My vessel uses ``nVessels = 1``, the reference group uses the number of vessels with trips in the period (``noVessels``).

Returns a dict with one list per dict key in ``KPI_KEYS`` (42 lists). The first element in each list is the JSON key, followed by one value per period.

### ``getAllTripsInPeriods(endpoint, gd, periodArray) -> (int, list)``
For each period, fetches all trips from ``endpoint`` (``v1.0/trips``) filtered on the length, gear and species groups and catch areas in ``gd``: once for ``gd.myVesselId`` and once for ``gd.refVesselIds``. The requests are paged with 100 trips per page.

The start date is set one month before the period starts to include trips that started in the previous month, and trips ending in that extra month are then removed (``_excludeTrips``).

Returns ``(maxNoVessels, dataSet)``, where ``maxNoVessels`` is the largest number of reference vessels in any period and ``dataSet`` is a list of ``(myTrips, refTrips)`` per period.

### ``getPricesInPeriod(periodArray) -> list[float]``
Fetches the diesel price for each period from SSB, and subtracts ``PRICE_DIFF`` to approximate marine diesel. Uses the price for the first month in the period. If SSB does not return a price, the price becomes ``-PRICE_DIFF``.

---

## datafangst_client.py

### ``_flatten_cell(v)``
Makes list values readable in one CSV cell: a list of values becomes ``"a, b"``, a list of dicts becomes ``"x1, y1 | x2, y2"``. Other values are returned unchanged.

### class ``DatafangstClient(QObject)``
Client for the Datafangst API and the SSB API. Errors are logged and sent with the ``progress(str)`` signal.

#### ``__init__(token=None, base_url=None)``
Sets the base URL (default ``DATAFANGST_BASE_URL``) and the token, and creates a ``requests.Session`` that logs each response. The token is currently hard coded for testing.

#### ``_log_response(response, ...)``
Logs URL, status code and size of each response.

#### ``headers`` (property)
HTTP headers with the bearer token.

#### ``json_to_csv(json_data, output_file, append=False)``
Saves an API response as CSV for Norwegian Excel (semicolon, decimal comma, UTF-8 with BOM). Nested fields become columns (``pd.json_normalize``), lists are flattened with ``_flatten_cell``, the owners column ``fiskeridir.owners`` is removed, and columns that are empty for all items are removed (not when appending, so the columns match the existing file).

#### ``build_params(request_type, sDate, eDate, vesselGroups, gearGroups, speciesGroups, locationGroups, limit, offset, vesselId) -> dict``
Builds the query parameters. The parameter names depend on the endpoint: ``/trips`` and ``/hauls`` use ``vesselLengthGroups``, ``gearGroupIds``, ``speciesGroupIds`` and ``fiskeridirVesselIds``, the other endpoints use ``lengthGroup``, ``gearGroups``, ``speciesGroupId`` and ``vesselIds``. Dates are sent as ``yyyy-MM-ddT00:00:00.000Z`` (start) and ``yyyy-MM-ddT23:59:59.999Z`` (end). ``vesselId`` can be one ID or a list. Empty filters are not sent.

#### ``request(endpoint, params=None, csv_file="", append_csv=False, log_json=False, print_out=False, auth=False)``
Performs a GET request. ``endpoint`` can be a full URL or a path relative to the base URL. Adds the bearer token if ``auth`` is true. Optionally saves the response as CSV, logs it or prints it. Returns the JSON data, or ``None`` if the request fails or the response is not JSON.

#### ``get(request_type, sDate, eDate, vesselGroups, gearGroups, speciesGroups, locationGroups, limit, offset, vesselId, csv_file, append_csv, log_json, print_out, auth)``
High level helper: builds the parameters with ``build_params`` and calls ``request``.

---

## Endpoints.py

Constants for the Datafangst endpoints (``E_GEAR``, ``E_VESSELS``, ``E_TRIPS``, ``E_HAULS``, …), the base URL ``DATAFANGST_BASE_URL`` (currently the dev API) and the SSB price URL ``SSB_PRICE_BASE``.

### ``build_ssb_url(endpoint, start, end) -> str``
Adds the month range ``[range(yyyyMmm,yyyyMmm)]`` from ``start`` to ``end`` to the SSB URL.

---

## plots.py

### ``PLOTS``
List of all plots, in the order they appear in the PDF. Each entry is ``(check box, PNG file, title, y-label, my dict key, ref dict key, show number of trips)``. ``{months}`` in the title is replaced by the number of months per period.

### ``plot_kpi(x, myValue, refValue, title, yLabel, nVessels, text, tourLabel=None, allTourLabel=None, fname="", showRefG=False)``
Calls ``plot`` with or without the reference group bars depending on ``showRefG``. The reference group legend is "Referanse – N båter".

### ``createPlots(result, kpiData, text, checkBox, toPdfFile, toJsonFile, toCsvFile)``
Creates the output folders if missing, makes one plot for each entry in ``PLOTS`` whose check box is selected, saves all plots to the PDF file, and saves the plotted data to the JSON and CSV files. The reference group data is only included if **Vis data for referansegruppe** is checked. Does nothing (only logs a warning) if no KPI is selected.

---

## plot_helpers.py

### ``fmtValue(v) -> str``
Formats a bar value: no decimals from 100, one decimal from 1, otherwise two decimals. ``nan`` and ``None`` become "–".

### ``_markEmpty(ax, bars, values, text="ingen data")``
Writes a vertical grey text where a bar is missing because the value is ``nan``.

### ``plot(x, y11, y21=None, title=None, yLabel=None, text=None, label=None, tourLabel=None, allTourLabel=None, fName="", show=False) -> Figure``
Draws a bar plot with one bar per period for my vessel (red), and optionally one for the reference group (blue).
- ``x``: list of ``(startDate, endDate)``, shown as ``mm/yy - mm/yy``.
- ``y11`` / ``y21``: KPI lists from ``kpiCalculations``. The first element (JSON key) is skipped.
- ``text``: text above the plot (length group, gear and date).
- ``label``: legend for the reference group.
- ``tourLabel`` / ``allTourLabel``: number of trips, shown inside the bars.
- ``fName``: saves the plot as PNG if not empty. ``show``: shows the plot in a window.

Values are written on top of the bars and missing values are marked with ``_markEmpty``. The figure is closed and returned so it can be saved to the PDF.

### ``save_figs_to_pdf(figs, pdf_path, metadata=None, close=True, tight=True)``
Saves a list of figures as a multi page PDF, with optional PDF metadata (title, author, keywords). Adds the headline "FHF FiskInfoplattformen" to the first page.

---

## reports.py

| Function | Description |
|---|---|
| ``_getKeys(jsonData)`` | Returns the metadata keys, the column names (from the first row) and the rows of ``dataArray`` |
| ``_csvValue(v)`` | Formats a value for Norwegian Excel: lists joined with comma, floats with decimal comma and 4 decimals, ``None`` as empty cell |

### ``createJsonItem(kpi_data, nVessels, periodArray, dataList) -> dict``
Builds the report data: metadata (``vessel_Id``, ``refVessels``, ``vesselName`` from the vessel register, ``numberOfRefVessels``, groups, months per period, number of periods) and ``dataArray`` with one row per period containing ``startDate``, ``endDate`` and the KPI values. Each list in ``dataList`` starts with its JSON key. ``nan`` is converted to ``None`` (``null`` in JSON).

### ``createJson(data, jsonFile)``
Saves ``data`` as pretty printed UTF-8 JSON.

### ``json_to_csv(jsonData, toCsvFile)``
Saves the report data as CSV for Norwegian Excel (semicolon, decimal comma, UTF-8 with BOM): metadata header and values, a blank line, then the KPI table.

---

## utility.py

| Function | Description |
|---|---|
| ``parseVesselIds(field_text) -> list[int]`` | Splits text on comma, semicolon, space and line breaks into vessel IDs. Removes duplicates and keeps the order. Raises ``ValueError`` with the invalid text if a part is not a whole number |
| ``splitCatchLocation(field_text) -> list[str]`` | Splits the **Fangstfelt** text on comma and line breaks |
| ``getPeriodDates(gd) -> list[tuple]`` | List of ``(startDate, endDate)`` for ``gd.noPeriods`` periods of ``gd.span`` months, ending in the month of ``gd.endDate``. Start is the first day and end the last day of the month, oldest period first |
| ``noVessels(trips) -> int`` | Number of different vessels (``fiskeridirVesselId``) in a list of trips |
| ``norsk_length_group(lengthG) -> str`` | Norwegian label for API length groups, e.g. ``[> 28 m]``, or ``[Alle]`` if empty |
| ``_nlg(lg)`` | Norwegian name of one API length group |
| ``getLengthGroups(lengthG) -> list[str]`` | Norwegian length groups from the GUI → API names. "Alle" is ignored |
| ``getGearGroups(gearG) -> list[str]`` | Norwegian gear groups from the GUI → API names. "Alle" is ignored |
| ``_vesselNames(csvFile) -> dict`` | Reads the vessel register CSV once (cached) and returns ``{fiskeridir.id: fiskeridir.name}`` |
| ``getVesselName(vesselId, csvFile=VESSEL_REG_FILE) -> str`` | Vessel name for an ID. Returns the ID as text if the file, the ID or the name is not found |

---

## Options.py

Constants only, no functions:

| Group | Constants |
|---|---|
| Application | ``APP_ICON``, ``APP_TITLE`` |
| GUI colors | ``BG_BUTTON_COL``, ``BG_FIELD_COL``, ``BG_OUTTEXT_COL``, ``BG_MAINWINDOW_COL``, ``API_TEXT_COL`` |
| Group lists for the GUI | ``VESSEL_GROUPS``, ``GEAR_GROUPS``, ``SPECIES_GROUPS`` |
| Files | ``OUTDIR``, ``DATADIR``, ``CSV_FILE``, ``JSON_FILE``, ``PDF_FILE``, ``VESSEL_REG_FILE`` |
| Conversion factors | ``CO2_FACTOR``, ``KWH_FACTOR``, ``HOURS_IN_DAY``, ``NM``, ``PRICE_DIFF`` |
| Time formats | ``TIME_FORMATS`` for parsing the API time strings |
