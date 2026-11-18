import logging
import os
from typing import Any

import requests

from buildingconnected.auth import get_access_token
from urllib.parse import urlparse


DEFAULT_TIMEOUT_SECONDS = 30

MAX_ATTACHMENT_BYTES = 20 * 1024 * 1024
ALLOWED_DOWNLOAD_HOST_SUFFIXES = (
    ".amazonaws.com",
    ".amazonaws.com.cn",
)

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
    
    def get_json(
        self,
        path: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Perform an authenticated GET and return a JSON object."""
        response = self.get(path, params=params)

        payload = response.json()

        if not isinstance(payload, dict):
            raise RuntimeError(
                "BuildingConnected returned an unexpected JSON response."
            )

        return payload

    def get_bid(self, bid_id: str) -> dict[str, Any]:
        """Retrieve one submitted bid."""
        if not bid_id:
            raise ValueError("BuildingConnected bid ID is required.")

        return self.get_json(f"/bids/{bid_id}")

    def get_bid_package(
        self,
        bid_package_id: str,
    ) -> dict[str, Any]:
        """Retrieve one BuildingConnected bid package."""
        if not bid_package_id:
            raise ValueError(
                "BuildingConnected bid package ID is required."
            )

        return self.get_json(
            f"/bid-packages/{bid_package_id}"
        )

    def get_invite(self, invite_id: str) -> dict[str, Any]:
        """Retrieve one BuildingConnected invite."""
        if not invite_id:
            raise ValueError("BuildingConnected invite ID is required.")

        return self.get_json(f"/invites/{invite_id}")

    def get_bid_attachment(
        self,
        bid_id: str,
        attachment_id: str,
    ) -> dict[str, Any]:
        """
        Retrieve attachment metadata containing the temporary signed URL.
        """
        if not bid_id:
            raise ValueError("BuildingConnected bid ID is required.")

        if not attachment_id:
            raise ValueError(
                "BuildingConnected attachment ID is required."
            )

        return self.get_json(
            f"/bids/{bid_id}/attachments/{attachment_id}"
        )

    def download_signed_attachment(
        self,
        signed_url: str,
        max_bytes: int = MAX_ATTACHMENT_BYTES,
    ) -> bytes:
        """
        Immediately download a temporary BuildingConnected attachment URL.

        The signed URL is validated and never logged.
        """
        if not signed_url:
            raise ValueError("Attachment signed URL is required.")

        parsed_url = urlparse(signed_url)
        host = (parsed_url.hostname or "").lower()

        if parsed_url.scheme != "https":
            raise ValueError(
                "Attachment download URL must use HTTPS."
            )

        if not any(
            host.endswith(suffix)
            for suffix in ALLOWED_DOWNLOAD_HOST_SUFFIXES
        ):
            raise ValueError(
                "Attachment download URL host is not approved."
            )

        response = requests.get(
            signed_url,
            timeout=self.timeout,
            stream=True,
        )
        response.raise_for_status()

        content_length = response.headers.get("Content-Length")

        if content_length:
            declared_size = int(content_length)

            if declared_size > max_bytes:
                raise ValueError(
                    "Attachment exceeds the supported 20 MB limit."
                )

        chunks: list[bytes] = []
        total_bytes = 0

        for chunk in response.iter_content(
            chunk_size=64 * 1024
        ):
            if not chunk:
                continue

            total_bytes += len(chunk)

            if total_bytes > max_bytes:
                raise ValueError(
                    "Attachment exceeds the supported 20 MB limit."
                )

            chunks.append(chunk)

        return b"".join(chunks)