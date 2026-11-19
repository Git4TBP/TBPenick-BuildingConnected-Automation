import os
from typing import Any

import requests
from azure.identity import DefaultAzureCredential


POWER_AUTOMATE_SCOPE = (
    "https://service.flow.microsoft.com//.default"
)

DEFAULT_TIMEOUT_SECONDS = 60


class PowerAutomateClient:
    """Authenticated client for the bid attachment write flow."""

    def __init__(self) -> None:
        self.flow_url = os.environ[
            "POWER_AUTOMATE_BID_WRITE_URL"
        ]
        self.credential = DefaultAzureCredential()

    def write_file(
        self,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Send a validated bid attachment to Power Automate.

        Authentication uses the Azure Function's managed identity
        when running in Azure.
        """
        access_token = self.credential.get_token(
            POWER_AUTOMATE_SCOPE
        ).token

        response = requests.post(
            self.flow_url,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=DEFAULT_TIMEOUT_SECONDS,
        )

        response.raise_for_status()

        if not response.content:
            return {
                "status": "accepted",
            }

        result = response.json()

        if not isinstance(result, dict):
            raise RuntimeError(
                "Power Automate returned an unexpected response."
            )

        return result