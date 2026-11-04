
import os
import json
import logging
from typing import Dict, Any, Optional, List

import requests
import pandas as pd
from PySide6.QtCore import QObject, QDate, Signal

import Endpoints as ep


# ------------------------------------------------------------
# Logging configuration
# ------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


def _flatten_cell(v):
    """Make list values readable in one CSV cell."""
    if isinstance(v, list):
        if v and all(isinstance(x, dict) for x in v):
            return " | ".join(", ".join(str(val) for val in x.values()) for x in v)
        return ", ".join(str(x) for x in v)
    return v


# ------------------------------------------------------------
# Clean Datafangst API Client
# ------------------------------------------------------------
class DatafangstClient(QObject):
    """Client for the Datafangst API and the SSB API. Errors are logged and sent with the progress signal."""
    progress = Signal(str)
    def __init__(self, token: Optional[str] = None, base_url: str = None):
        """
        Initialize the API client.

        token     : OAuth2 Bearer token (recommended: set via env var). Currently hard coded for testing.
        base_url  : Base API endpoint, default DATAFANGST_BASE_URL
        """
        super().__init__()

        self.base_url = base_url or ep.DATAFANGST_BASE_URL

        #self.token = token or os.environ.get("DATAFANGST_TOKEN")
        self.token = "test"
        if not self.token:
            raise ValueError("Missing API token. Set DATAFANGST_TOKEN environment variable.")

        # A persistent session is faster
        self.session = requests.Session()
        self.session.hooks["response"].append(self._log_response)

    # ------------------------------------------------------------
    # Internal logging
    # ------------------------------------------------------------
    def _log_response(self, response, *args, **kwargs):
        """Log URL, status code and size of each response (requests response hook)."""
        logging.info(f"API Request: {response.url}")
        logging.info(f"Status: {response.status_code}, Bytes: {len(response.content)}")

    # ------------------------------------------------------------
    # Header builder
    # ------------------------------------------------------------
    @property
    def headers(self) -> Dict[str, str]:
        """HTTP headers with the bearer token."""
        return {
            "accept": "application/json",
            #"Authorization": f"Bearer {self.token}"
        }

    # ------------------------------------------------------------
    # CSV Writer
    # ------------------------------------------------------------
    def json_to_csv(self, json_data: Any, output_file: str, append: bool = False):
        """Save an API response as CSV for Norwegian Excel.

        Nested fields become columns, lists are written as text in one cell and the
        owners column is removed. Columns that are empty for all items are removed,
        except when appending, so the columns match the existing file.
        """
        try:
            # Ensure folder exists
            folder = os.path.dirname(output_file)
            if folder:
                os.makedirs(folder, exist_ok=True)

            df = pd.json_normalize(json_data)
            df = df.drop(columns=["fiskeridir.owners"], errors="ignore")   # owners may be private persons, not stored
            df = df.map(_flatten_cell)                  # lists → readable text
            if not append:
                df = df.dropna(axis=1, how="all")       # drop empty columns like 'ais' and 'currentTrip'

            df.to_csv(
                output_file,
                index=False,
                encoding="utf-8-sig",
                sep=";",                                # Norwegian Excel
                decimal=",",
                mode="a" if append else "w",
                header=not append
            )

            logging.info(f"CSV saved: {output_file}")
        except Exception as e:
            logging.error(f"CSV write error: {e}")

    # ------------------------------------------------------------
    # Build API query parameters
    # ------------------------------------------------------------
    def build_params(
        self,
        request_type: str,
        sDate: Optional[QDate],
        eDate: Optional[QDate],
        vesselGroups: List[str],
        gearGroups: List[str],
        speciesGroups: List[str],
        locationGroups: List[str],
        limit: int,
        offset: int,
        vesselId: Optional[int | List[int]],
        callSign: Optional[str] = None,
        tripId: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Build the query parameters for an API request.

        The parameter names depend on the endpoint: /trips and /hauls use other names
        than the other endpoints. vesselId can be one ID or a list. Empty filters are not sent.
        callSign and tripId are only supported by /ais_vms_positions, and are ignored for other endpoints.
        """

        params: Dict[str, Any] = {}

        # Expand QDate → ISO time
        if request_type.endswith("/hauls"):
            # Uses month timestamps
            #params["months[]"] = getMonthTimestamps(sDate, eDate)
            if sDate and sDate.isValid():
                params["start"] = f"{sDate.toPython()}T00:00:00.000Z"

            if eDate and eDate.isValid():
                params["end"] = f"{eDate.toPython()}T23:59:59.999Z"

        else:
            if sDate and sDate.isValid():
                params["start"] = f"{sDate.toPython()}T00:00:00.000Z"

            if eDate and eDate.isValid():
                params["end"] = f"{eDate.toPython()}T23:59:59.999Z"

        # ------------------------------------------------------------------
        # Filters
        # ------------------------------------------------------------------
        if vesselGroups:
            if (request_type.endswith("/trips") or request_type.endswith("/hauls")):
                params["vesselLengthGroups"] = vesselGroups
            else:
                params["lengthGroup"] = vesselGroups

        if gearGroups:
            if (request_type.endswith("/trips") or request_type.endswith("/hauls")):
                params["gearGroupIds"] = gearGroups
            else:
                params["gearGroups"] = gearGroups

        if speciesGroups:
            if (request_type.endswith("/trips") or request_type.endswith("/hauls")):
                params["speciesGroupIds"] = speciesGroups
            else:
                params["speciesGroupId"] = speciesGroups

        if locationGroups:
            params["catchLocations"] = locationGroups

        if vesselId:
            ids = list(vesselId) if isinstance(vesselId, (list, tuple)) else [vesselId]   # API expects list
            if (request_type.endswith("/trips") or request_type.endswith("/hauls")):
                params["fiskeridirVesselIds"] = ids
            else:
                params["vesselIds"] = ids

        if callSign:
            if request_type.endswith("/ais_vms_positions"):
                params["callSign"] = callSign
            else:
                logging.warning(f"callSign is not supported by {request_type}, ignored")

        if tripId:
            if request_type.endswith("/ais_vms_positions"):
                params["tripId"] = tripId
            else:
                logging.warning(f"tripId is not supported by {request_type}, ignored")

        if limit:
            params["limit"] = limit
        if offset:
            params["offset"] = offset

        return params

    # ------------------------------------------------------------
    # Perform API request
    # ------------------------------------------------------------
    
    def request(
        self,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        csv_file: str = "",
        append_csv: bool = False,
        log_json: bool = False,
        print_out = False,
        auth: bool = False,
        timeout: Optional[float] = None,
    ):
        """Perform a GET request and return the JSON data, or None if it fails.

        endpoint can be a full URL or a path relative to the base URL. The bearer token is
        added if auth is True. The response can optionally be saved as CSV, logged or printed.
        timeout is the number of seconds to wait for the server, None waits as long as it takes.
        """
            
        if endpoint.startswith("http://") or endpoint.startswith("https://"):
            url = endpoint
        else:
            url = self.base_url + endpoint


        # Build headers conditionally
        headers = {"accept": "application/json"}
        if auth:
            headers["Authorization"] = f"Bearer {self.token}"

        try:
            resp = self.session.get(url, headers=headers, params=params, timeout=timeout)
            resp.raise_for_status()
        except requests.exceptions.RequestException as e:
            # e.response is None for timeouts and connection errors
            if e.response is not None and e.response.status_code == 404:
                logging.error("This request requires authorization")
                self.progress.emit("This request requires authorization")
            else:
                logging.error(f"Request failed: {e}")
                self.progress.emit(f"Request failed: {e}")
            return None

        try:
            data = resp.json()
        except json.JSONDecodeError:
            logging.error(f"Invalid JSON:\n{resp.text}")
            self.progress.emit(f"Invalid JSON:\n{resp.text}")
            return None

        if csv_file:
            self.json_to_csv(data, csv_file, append_csv)

        if log_json:
            logging.info(json.dumps(data, indent=2))

        
        if print_out:
            print("\n========== API RESULT ==========")
            print(json.dumps(data, indent=2, ensure_ascii=False))
            print("================================\n")

        return data


        # ------------------------------------------------------------
        # High-level API request helper
        # ------------------------------------------------------------
        
    def get(
        self,
        request_type: str,
        sDate=QDate(),
        eDate=QDate(),
        callSign=None,
        tripId: Optional[int] = None,
        vesselGroups=None,
        gearGroups=None,
        speciesGroups=None,
        locationGroups=None,
        limit: int = 0,
        offset: int = 0,
        vesselId: Optional[int | List[int]] = None,
        csv_file: str = "",
        append_csv: bool = False,
        log_json: bool = False,
        print_out: bool = False,
        auth: bool = False,
        timeout: Optional[float] = None,
    ):
        """Build the parameters with build_params and perform the request."""
        params = self.build_params(
            request_type=request_type,
            sDate=sDate,
            eDate=eDate,
            vesselGroups=vesselGroups or [],
            gearGroups=gearGroups or [],
            speciesGroups=speciesGroups or [],
            locationGroups=locationGroups or [],
            limit=limit,
            offset=offset,
            vesselId=vesselId,
            callSign=callSign,
            tripId=tripId,
        )

        return self.request(
            endpoint=request_type,
            params=params,
            csv_file=csv_file,
            append_csv=append_csv,
            log_json=log_json,
            print_out=print_out,
            auth=auth,
            timeout=timeout,
        )

