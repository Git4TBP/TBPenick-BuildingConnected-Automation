from bid_sync.mappings import get_project_mapping
from bid_sync.paths import (
    add_revision_to_file_name,
    build_bid_destination,
    sanitize_windows_name,
)

SEABREEZE_PROJECT_ID = "6a82348d6e90079b0a6f085e"


def test_windows_filename_sanitization() -> None:
    result = sanitize_windows_name(
        "WHEI:NC Block 1 - BLDG 3 Hotel:Proposal-Rev1.pdf"
    )

    assert result == (
        "WHEI_NC Block 1 - BLDG 3 Hotel_Proposal-Rev1.pdf"
    )


def test_seabreeze_electrical_destination() -> None:
    mapping = get_project_mapping(SEABREEZE_PROJECT_ID)

    destination = build_bid_destination(
        mapping=mapping,
        bid_package="Electrical",
        bidder_company="White Horse Electric Inc",
        file_name=(
            "WHEI:NC Block 1 - BLDG 3 "
            "Hotel:Proposal-Rev1.pdf"
        ),
        revision=1,
    )

    assert str(destination) == (
        "2026\\"
        "Block 1 Hotel - San Marcos, CA\\"
        "Bidding Efforts\\"
        "Bids Received\\"
        "BUILDING CONNECTED\\"
        "AUTOMATED BID DOWNLOADS\\"
        "Electrical\\"
        "White Horse Electric Inc\\"
        "WHEI_NC Block 1 - BLDG 3 "
        "Hotel_Proposal-Rev1__BC-Rev-1.pdf"
    )

def test_revision_is_added_to_filename() -> None:
    result = add_revision_to_file_name(
        file_name="Electrical Proposal.pdf",
        revision=2,
    )

    assert result == (
        "Electrical Proposal__BC-Rev-2.pdf"
    )