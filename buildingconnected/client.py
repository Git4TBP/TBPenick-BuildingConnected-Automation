import logging
import os
from typing import Any

import requests

from buildingconnected.auth import get_access_token


DEFAULT_TIMEOUT_SECONDS = 30


class BuildingConnectedClient:
    """Read-only client for the Autodesk BuildingConnected API."""

    def __init__(self) -> None:
        self.base_url = os.environ["BC_BASE_URL"].rstrip("/")
        self.timeout = DEFAULT_TIMEOUT_SECONDS

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {get_access_token()}",
            "Accept": "application/json",
        }

    def get(
        self,
        path: str,
        params: dict[str, Any] | None = None,
    ) -> requests.Response:
        """
        Perform an authenticated GET request against BuildingConnected.
        """
        if not path.startswith("/"):
            path = f"/{path}"

        url = f"{self.base_url}{path}"

        response = requests.get(
            url,
            headers=self._headers(),
            params=params,
            timeout=self.timeout,
        )

        response.raise_for_status()
        return response

    def validate_connection(self) -> None:
        """
        Make a small read-only BuildingConnected API request to validate
        authentication and connectivity.

        No response content, access tokens, or customer data are logged.
        """
        logging.info("Validating BuildingConnected API connectivity.")

        # A single result is enough to prove the API can be reached.
        self.get(
            "/projects",
            params={"limit": 1},
        )