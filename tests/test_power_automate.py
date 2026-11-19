import base64
from pathlib import PureWindowsPath

from bid_sync.service import PreparedAttachment


def test_power_automate_payload() -> None:
    content = b"test-pdf-content"

    prepared = PreparedAttachment(
        project_id="project-123",
        bid_id="bid-123",
        attachment_id="attachment-123",
        revision=1,
        bid_package="Electrical",
        bidder_company="White Horse Electric Inc",
        original_file_name="Proposal.pdf",
        destination=PureWindowsPath(
            "2026",
            "Block 1 Hotel - San Marcos, CA",
            "Bidding Efforts",
            "Bids Received",
            "BUILDING CONNECTED",
            "AUTOMATED BID DOWNLOADS",
            "Electrical",
            "White Horse Electric Inc",
            "Proposal.pdf",
        ),
        content=content,
    )

    payload = prepared.to_power_automate_payload()

    assert payload["fileName"] == "Proposal.pdf"

    assert payload["relativeDirectory"].endswith(
        "Electrical\\White Horse Electric Inc"
    )

    assert payload["sizeBytes"] == len(content)

    assert base64.b64decode(
        payload["contentBase64"]
    ) == content