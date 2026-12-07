import re
from pathlib import PureWindowsPath

from bid_sync.mappings import ProjectMapping
from pathlib import PureWindowsPath


AUTOMATION_ROOT = (
    "Bidding Efforts",
    "Bids Received",
    "BUILDING CONNECTED",
    "AUTOMATED BID DOWNLOADS",
)

_WINDOWS_INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def sanitize_windows_name(value: str) -> str:
    """
    Sanitize a BuildingConnected-derived name for use as a Windows
    file or directory name.
    """
    if not value or not value.strip():
        raise ValueError("File or directory name cannot be empty.")

    sanitized = _WINDOWS_INVALID_CHARS.sub("_", value)
    sanitized = sanitized.rstrip(" .")

    if not sanitized:
        raise ValueError("Name is invalid after Windows sanitization.")

    return sanitized

def add_revision_to_file_name(
    file_name: str,
    revision: int,
) -> str:
    """
    Add the authoritative BuildingConnected revision to a filename.

    This prevents a later revision from overwriting an earlier file
    when the subcontractor reuses the same attachment filename.
    """
    if revision < 0:
        raise ValueError(
            "BuildingConnected revision cannot be negative."
        )

    safe_file_name = sanitize_windows_name(file_name)
    path = PureWindowsPath(safe_file_name)

    return f"{path.stem}__BC-Rev-{revision}{path.suffix}"


def build_bid_destination(
    mapping: ProjectMapping,
    bid_package: str,
    bidder_company: str,
    file_name: str,
    revision: int,
) -> PureWindowsPath:
    """
    Build the approved relative destination for an automated bid attachment.

    This function never accepts an arbitrary destination root from the caller.
    """
    package_folder = sanitize_windows_name(bid_package)
    company_folder = sanitize_windows_name(bidder_company)

    revisioned_file_name = add_revision_to_file_name(
        file_name=file_name,
        revision=revision,
    )

    return PureWindowsPath(
        mapping.year,
        mapping.project_folder,
        *AUTOMATION_ROOT,
        package_folder,
        company_folder,
        revisioned_file_name,
    )