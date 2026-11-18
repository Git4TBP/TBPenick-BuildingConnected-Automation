from dataclasses import dataclass
from pathlib import PureWindowsPath
from typing import Any

from bid_sync.mappings import get_project_mapping
from bid_sync.paths import build_bid_destination
from buildingconnected.client import BuildingConnectedClient


@dataclass(frozen=True)
class AttachmentPreview:
    """Validated preview of one BuildingConnected bid attachment."""

    project_id: str
    bid_id: str
    attachment_id: str
    revision: int
    bid_package: str
    bidder_company: str
    original_file_name: str
    destination: PureWindowsPath
    size_bytes: int

    def to_dict(self) -> dict[str, Any]:
        """Return safe response metadata without file contents or URLs."""
        return {
            "projectId": self.project_id,
            "bidId": self.bid_id,
            "attachmentId": self.attachment_id,
            "revision": self.revision,
            "bidPackage": self.bid_package,
            "bidderCompany": self.bidder_company,
            "originalFileName": self.original_file_name,
            "relativeDestination": str(self.destination),
            "sizeBytes": self.size_bytes,
            "sizeMb": round(
                self.size_bytes / 1024 / 1024,
                2,
            ),
            "readyForPowerAutomate": True,
        }


class BidAttachmentService:
    """Validate and retrieve BuildingConnected bid attachments."""

    def __init__(
        self,
        client: BuildingConnectedClient | None = None,
    ) -> None:
        self.client = client or BuildingConnectedClient()

    def preview_attachment(
        self,
        project_id: str,
        bid_id: str,
        attachment_id: str,
    ) -> AttachmentPreview:
        """
        Download one attachment and calculate its approved destination.

        No file-system or Power Automate write occurs.
        """
        mapping = get_project_mapping(project_id)

        bid = self.client.get_bid(bid_id)

        actual_project_id = str(bid.get("projectId", ""))

        if actual_project_id != project_id:
            raise ValueError(
                "The requested bid does not belong to the "
                "specified BuildingConnected project."
            )

        attachment_ids = bid.get("attachments", [])

        if attachment_id not in attachment_ids:
            raise ValueError(
                "The requested attachment does not belong to "
                "the specified bid."
            )

        bid_package_id = str(
            bid.get("bidPackageId", "")
        )
        invite_id = str(bid.get("inviteId", ""))

        bid_package = self.client.get_bid_package(
            bid_package_id
        )
        invite = self.client.get_invite(invite_id)

        if str(bid_package.get("projectId", "")) != project_id:
            raise ValueError(
                "The bid package does not belong to the "
                "specified BuildingConnected project."
            )

        if str(invite.get("projectId", "")) != project_id:
            raise ValueError(
                "The invite does not belong to the specified "
                "BuildingConnected project."
            )

        package_name = str(
            bid_package.get("name", "")
        ).strip()

        bidder_company = invite.get("bidderCompany") or {}
        bidder_company_name = str(
            bidder_company.get("name", "")
        ).strip()

        if not package_name:
            raise RuntimeError(
                "BuildingConnected bid package name is missing."
            )

        if not bidder_company_name:
            raise RuntimeError(
                "BuildingConnected bidder company name is missing."
            )

        attachment = self.client.get_bid_attachment(
            bid_id=bid_id,
            attachment_id=attachment_id,
        )

        original_file_name = str(
            attachment.get("name", "")
        ).strip()
        signed_url = str(
            attachment.get("signedUrl", "")
        ).strip()

        if not original_file_name:
            raise RuntimeError(
                "BuildingConnected attachment name is missing."
            )

        if not signed_url:
            raise RuntimeError(
                "BuildingConnected attachment signed URL is missing."
            )

        file_content = (
            self.client.download_signed_attachment(
                signed_url
            )
        )

        destination = build_bid_destination(
            mapping=mapping,
            bid_package=package_name,
            bidder_company=bidder_company_name,
            file_name=original_file_name,
        )

        return AttachmentPreview(
            project_id=project_id,
            bid_id=bid_id,
            attachment_id=attachment_id,
            revision=int(bid.get("revision") or 0),
            bid_package=package_name,
            bidder_company=bidder_company_name,
            original_file_name=original_file_name,
            destination=destination,
            size_bytes=len(file_content),
        )