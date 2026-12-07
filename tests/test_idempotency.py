from typing import Any

from azure.core.exceptions import ResourceExistsError

from bid_sync.idempotency import (
    AttachmentSyncStore,
    STATUS_COMPLETED,
)


class FakeEntity(dict[str, Any]):
    metadata = {
        "etag": "test-etag",
    }


class FakeTableClient:
    """
    Simulates Azure Table Storage without connecting to Azure.
    """

    def __init__(
        self,
        existing: dict[str, Any] | None = None,
    ) -> None:
        self.existing = (
            FakeEntity(existing)
            if existing is not None
            else None
        )

        self.created: dict[str, Any] | None = None

    def create_entity(
        self,
        entity: dict[str, Any],
    ) -> None:
        if self.existing is not None:
            raise ResourceExistsError(
                "Entity already exists."
            )

        self.created = entity

    def get_entity(
        self,
        partition_key: str,
        row_key: str,
    ) -> FakeEntity:
        assert self.existing is not None

        return self.existing

    def update_entity(self, **kwargs: Any) -> None:
        return None


def test_new_attachment_claim_is_acquired() -> None:
    """
    A new attachment should be claimed for processing.
    """
    client = FakeTableClient()

    store = AttachmentSyncStore(
        table_client=client
    )

    result = store.try_claim(
        project_id="project-123",
        bid_id="bid-123",
        attachment_id="attachment-123",
        revision=1,
    )

    assert result.acquired is True
    assert result.reason == "new_attachment"
    assert client.created is not None
    assert client.created["Status"] == "Processing"


def test_completed_attachment_is_skipped() -> None:
    """
    An attachment already marked Completed must not be
    claimed or processed again.
    """
    client = FakeTableClient(
        existing={
            "PartitionKey": "project-123",
            "RowKey": "attachment-123",
            "Status": STATUS_COMPLETED,
        }
    )

    store = AttachmentSyncStore(
        table_client=client
    )

    result = store.try_claim(
        project_id="project-123",
        bid_id="bid-123",
        attachment_id="attachment-123",
        revision=1,
    )

    assert result.acquired is False
    assert result.reason == "already_completed"
    assert result.existing_status == STATUS_COMPLETED