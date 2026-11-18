import pytest

from bid_sync.mappings import get_project_mapping


SEABREEZE_PROJECT_ID = "6a82348d6e90079b0a6f085e"


def test_seabreeze_mapping() -> None:
    mapping = get_project_mapping(SEABREEZE_PROJECT_ID)

    assert mapping.year == "2026"
    assert mapping.project_folder == "Block 1 Hotel - San Marcos, CA"


def test_unknown_project_is_rejected() -> None:
    with pytest.raises(KeyError):
        get_project_mapping("unknown-project")