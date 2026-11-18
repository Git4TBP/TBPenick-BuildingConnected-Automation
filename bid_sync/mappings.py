from dataclasses import dataclass


@dataclass(frozen=True)
class ProjectMapping:
    """Approved mapping between BuildingConnected and the TB Penick file system."""

    project_id: str
    year: str
    project_folder: str


PROJECT_MAPPINGS: dict[str, ProjectMapping] = {
    "6a82348d6e90079b0a6f085e": ProjectMapping(
        project_id="6a82348d6e90079b0a6f085e",
        year="2026",
        project_folder="Block 1 Hotel - San Marcos, CA",
    ),
}


ALLOWED_YEARS = {"2026", "2027"}


def get_project_mapping(project_id: str) -> ProjectMapping:
    """
    Return an explicitly approved BuildingConnected-to-K-drive mapping.

    Unknown projects are rejected rather than matched by project name.
    """
    if not project_id:
        raise ValueError("BuildingConnected project ID is required.")

    mapping = PROJECT_MAPPINGS.get(project_id)

    if mapping is None:
        raise KeyError(
            f"No approved K-drive mapping exists for BuildingConnected "
            f"project '{project_id}'."
        )

    if mapping.year not in ALLOWED_YEARS:
        raise ValueError(
            f"Project '{project_id}' maps to year '{mapping.year}', "
            "which is not currently allowed."
        )

    return mapping