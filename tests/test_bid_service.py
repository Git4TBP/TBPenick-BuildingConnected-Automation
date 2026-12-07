from typing import Any

import pytest

from bid_sync.service import BidAttachmentService


PROJECT_ID = "6a82348d6e90079b0a6f085e"
BID_ID = "6ae9d550f149b7a78d3896d9"
ATTACHMENT_ID = "6ae9d558401704546a2c7a3d"


class FakeBuildingConnectedClient:
    def get_bid(self, bid_id: str) -> dict[str, Any]:
        assert bid_id == BID_ID

        return {
            "id": BID_ID,
            "projectId": PROJECT_ID,
            "bidPackageId": "package-123",
            "inviteId": "invite-123",
            "attachments": [ATTACHMENT_ID],
            "revision": 1,
        }

    def get_bid_package(
        self,
        bid_package_id: str,
    ) -> dict[str, Any]:
        assert bid_package_id == "package-123"

        return {
            "id": "package-123",
            "projectId": PROJECT_ID,
            "name": "Electrical",
        }

    def get_invite(
        self,
        invite_id: str,
    ) -> dict[str, Any]:
        assert invite_id == "invite-123"

        return {
            "id": "invite-123",
            "projectId": PROJECT_ID,
            "bidderCompany": {
                "name": "White Horse Electric Inc",
            },
        }

    def get_bid_attachment(
        self,
        bid_id: str,
        attachment_id: str,
    ) -> dict[str, Any]:
        assert bid_id == BID_ID
        assert attachment_id == ATTACHMENT_ID

        return {
            "id": ATTACHMENT_ID,
            "name": (
                "WHEI:NC Block 1 - BLDG 3 "
                "Hotel:Proposal-Rev1.pdf"
            ),
            "signedUrl": (
                "https://example.s3.amazonaws.com/file"
            ),
        }

    def download_signed_attachment(
        self,
        signed_url: str,
    ) -> bytes:
        assert signed_url.startswith("https://")

        return b"test-pdf-content"


def test_preview_white_horse_attachment() -> None:
    service = BidAttachmentService(
        client=FakeBuildingConnectedClient()
    )

    preview = service.preview_attachment(
        project_id=PROJECT_ID,
        bid_id=BID_ID,
        attachment_id=ATTACHMENT_ID,
    )

    assert preview.revision == 1
    assert preview.bid_package == "Electrical"
    assert (
        preview.bidder_company
        == "White Horse Electric Inc"
    )
    assert preview.size_bytes == len(
        b"test-pdf-content"
    )

    assert str(preview.destination).endswith(
        "Electrical\\"
        "White Horse Electric Inc\\"
        "WHEI_NC Block 1 - BLDG 3 "
        "Hotel_Proposal-Rev1__BC-Rev-1.pdf"
    )


def test_rejects_attachment_not_on_bid() -> None:
    service = BidAttachmentService(
        client=FakeBuildingConnectedClient()
    )

    with pytest.raises(ValueError):
        service.preview_attachment(
            project_id=PROJECT_ID,
            bid_id=BID_ID,
            attachment_id="wrong-attachment",
        )