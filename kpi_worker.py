

from PySide6.QtCore import QObject, Signal
from utility import getPeriodDates
from KPI import getAllTripsInPeriods, getPricesInPeriod, kpiCalculations
import Endpoints as ep

class KPIWorker(QObject):
    """Runs data collection and KPI calculations in a separate thread, so the GUI does not freeze."""
    finished = Signal(dict)
    error = Signal(str)
    progress = Signal(str)

    def __init__(self, kpiData):
        """Store the GUIData input."""
        super().__init__()
        self.kpiData = kpiData

    def run(self):
        """Calculate periods, fetch trips and prices, and calculate the KPIs.

        Emits progress between the steps, finished with the results, or error if it fails.
        """
        try:
            self.progress.emit("Beregner perioder …")
            periodArray = getPeriodDates(self.kpiData)
        
            self.progress.emit("Henter turer …")
            nVessels, tripsArray = getAllTripsInPeriods(ep.E_TRIPS, self.kpiData, periodArray)

            self.progress.emit("Henter priser …")
            priceList = getPricesInPeriod(periodArray)

            self.progress.emit("Beregner KPI-er …")
            kpi_results = kpiCalculations(
                self.kpiData, tripsArray, priceList
            )

            noMyTrips = [len(period[0]) for period in tripsArray]
            noAllTrips = [len(period[1]) for period in tripsArray]

            self.finished.emit({
                "periods": periodArray,
                "kpi": kpi_results,
                "nVessels": nVessels,
                "nTrips": noMyTrips,
                "allTrips": noAllTrips,
            })
        except Exception as e:
            self.error.emit(str(e))
