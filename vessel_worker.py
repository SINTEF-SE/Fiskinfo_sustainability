

from PySide6.QtCore import QObject, Signal
from datafangst_client import DatafangstClient
from utility import parseVessels
import Endpoints as ep

VESSEL_TIMEOUT = 30         # seconds to wait for the vessels endpoint

class VesselWorker(QObject):
    """Gets the vessel register from the vessels endpoint in a separate thread, so the GUI does not freeze."""
    finished = Signal(list)
    error = Signal(str)

    def run(self):
        """Get all vessels and emit finished with a list of Vessel, or error if it fails."""
        try:
            client = DatafangstClient(None)     # own client, the requests session is not shared between threads
            messages = []
            client.progress.connect(messages.append)
            data = client.get(ep.E_VESSELS, auth=False, timeout=VESSEL_TIMEOUT)
            if data is None:
                raise RuntimeError(messages[-1] if messages else "API-et svarte ikke")
            if not data:
                raise RuntimeError("API-et returnerte ingen fartøy")
            self.finished.emit(parseVessels(data))
        except Exception as e:
            self.error.emit(str(e))
