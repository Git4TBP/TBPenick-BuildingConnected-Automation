import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from azure.core import MatchConditions
from azure.core.exceptions import (
    ResourceExistsError,
    ResourceModifiedError,
    ResourceNotFoundError,
)
from azure.data.tables import TableClient, UpdateMode
from azure.identity import DefaultAzureCredential


STATUS_PROCESSING = "Processing"
STATUS_COMPLETED = "Completed"
STATUS_FAILED = "Failed"


@dataclass(frozen=True)
class SyncClaim:
    """Result of attempting to claim one attachment for processing."""

    acquired: bool
    reason: str
    existing_status: str | None = None


class AttachmentSyncStore:
    """Azure Table Storage state for BuildingConnected attachments."""

    def __init__(
        self,
        table_client: TableClient | None = None,
    ) -> None:
        if table_client is not None:
            self.table_client = table_client
            return

        endpoint = os.environ["BID_SYNC_TABLE_ENDPOINT"]
        table_name = os.environ["BID_SYNC_TABLE_NAME"]

        self.table_client = TableClient(
            endpoint=endpoint,
            table_name=table_name,
            credential=DefaultAzureCredential(),
        )

    @staticmethod
    def _keys(
        project_id: str,
        attachment_id: str,
    ) -> tuple[str, str]:
        if not project_id:
            raise ValueError("Project ID is required.")

        if not attachment_id:
            raise ValueError("Attachment ID is required.")

        return project_id, attachment_id

    def try_claim(
        self,
        project_id: str,
        bid_id: str,
        attachment_id: str,
        revision: int,
    ) -> SyncClaim:
        """
        Claim an attachment before any download or file write occurs.

        A completed attachment is skipped. A failed attachment may be
        retried. A currently processing attachment is not processed again.
        """
        partition_key, row_key = self._keys(
            project_id,
            attachment_id,
        )

        now = datetime.now(timezone.utc)

        new_entity: dict[str, Any] = {
            "PartitionKey": partition_key,
            "RowKey": row_key,
            "ProjectId": project_id,
            "BidId": bid_id,
            "AttachmentId": attachment_id,
            "Revision": revision,
            "Status": STATUS_PROCESSING,
            "AttemptCount": 1,
            "StartedAt": now,
            "UpdatedAt": now,
        }

        try:
            self.table_client.create_entity(new_entity)

            return SyncClaim(
                acquired=True,
                reason="new_attachment",
            )

        except ResourceExistsError:
            pass

        existing = self.table_client.get_entity(
            partition_key=partition_key,
            row_key=row_key,
        )

        existing_status = str(
            existing.get("Status", "")
        )

        if existing_status == STATUS_COMPLETED:
            return SyncClaim(
                acquired=False,
                reason="already_completed",
                existing_status=existing_status,
            )

        if existing_status == STATUS_PROCESSING:
            return SyncClaim(
                acquired=False,
                reason="already_processing",
                existing_status=existing_status,
            )

        if existing_status != STATUS_FAILED:
            return SyncClaim(
                acquired=False,
                reason="unknown_existing_status",
                existing_status=existing_status,
            )

        existing["Status"] = STATUS_PROCESSING
        existing["AttemptCount"] = (
            int(existing.get("AttemptCount", 0)) + 1
        )
        existing["StartedAt"] = now
        existing["UpdatedAt"] = now
        existing["LastError"] = ""

        etag = existing.metadata["etag"]

        try:
            self.table_client.update_entity(
                entity=existing,
                mode=UpdateMode.MERGE,
                etag=etag,
                match_condition=(
                    MatchConditions.IfNotModified
                ),
            )

        except ResourceModifiedError:
            return SyncClaim(
                acquired=False,
                reason="claim_conflict",
                existing_status=existing_status,
            )

        return SyncClaim(
            acquired=True,
            reason="retry_failed_attachment",
            existing_status=existing_status,
        )

    def mark_completed(
        self,
        project_id: str,
        attachment_id: str,
        revision: int,
        destination: str,
        file_name: str,
        size_bytes: int,
    ) -> None:
        """Record a successful Power Automate file write."""
        partition_key, row_key = self._keys(
            project_id,
            attachment_id,
        )

        now = datetime.now(timezone.utc)

        self.table_client.update_entity(
            entity={
                "PartitionKey": partition_key,
                "RowKey": row_key,
                "Status": STATUS_COMPLETED,
                "Revision": revision,
                "Destination": destination,
                "FileName": file_name,
                "SizeBytes": size_bytes,
                "CompletedAt": now,
                "UpdatedAt": now,
                "LastError": "",
            },
            mode=UpdateMode.MERGE,
        )

    def mark_failed(
        self,
        project_id: str,
        attachment_id: str,
        error_type: str,
    ) -> None:
        """
        Record a failed attempt without storing customer content,
        tokens, URLs, or raw exception messages.
        """
        partition_key, row_key = self._keys(
            project_id,
            attachment_id,
        )

        now = datetime.now(timezone.utc)

        try:
            self.table_client.update_entity(
                entity={
                    "PartitionKey": partition_key,
                    "RowKey": row_key,
                    "Status": STATUS_FAILED,
                    "UpdatedAt": now,
                    "LastError": error_type[:128],
                },
                mode=UpdateMode.MERGE,
            )

        except ResourceNotFoundError:
            # Nothing was claimed, so there is no state to update.
            return