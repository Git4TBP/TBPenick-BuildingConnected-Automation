import json
import logging
import requests

import azure.functions as func

from buildingconnected.client import BuildingConnectedClient
from bid_sync.service import BidAttachmentService
from integrations.power_automate import PowerAutomateClient
from bid_sync.idempotency import AttachmentSyncStore


app = func.FunctionApp(http_auth_level=func.AuthLevel.FUNCTION)


@app.route(route="health", methods=["GET"])
def health(req: func.HttpRequest) -> func.HttpResponse:
    """
    Return basic application health without exposing configuration,
    credentials, customer data, or dependency details.
    """
    logging.info("BuildingConnected Automation health check requested.")

    return func.HttpResponse(
        body=json.dumps(
            {
                "status": "healthy",
                "application": "TBP BuildingConnected Automation",
            }
        ),
        status_code=200,
        mimetype="application/json",
    )


@app.route(route="buildingconnected/status", methods=["GET"])
def buildingconnected_status(req: func.HttpRequest) -> func.HttpResponse:
    """
    Verify that the application can authenticate through Key Vault
    and reach BuildingConnected without exposing credentials.
    """
    try:
        client = BuildingConnectedClient()
        client.validate_connection()

        return func.HttpResponse(
            body=json.dumps(
                {
                    "status": "connected",
                    "keyVault": "accessible",
                    "buildingConnected": "reachable",
                }
            ),
            status_code=200,
            mimetype="application/json",
        )

    except Exception:
        logging.exception("BuildingConnected connectivity check failed.")

        return func.HttpResponse(
            body=json.dumps(
                {
                    "status": "unavailable",
                    "buildingConnected": "unreachable",
                }
            ),
            status_code=503,
            mimetype="application/json",
        )

@app.route(
    route=(
        "projects/{projectId}/bids/{bidId}/"
        "attachments/{attachmentId}/preview"
    ),
    methods=["POST"],
)
def preview_bid_attachment(
    req: func.HttpRequest,
) -> func.HttpResponse:
    """
    Retrieve and validate one BuildingConnected bid attachment.

    This endpoint performs no Power Automate or file-system write.
    """
    project_id = req.route_params.get("projectId", "")
    bid_id = req.route_params.get("bidId", "")
    attachment_id = req.route_params.get(
        "attachmentId",
        "",
    )

    try:
        service = BidAttachmentService()

        preview = service.preview_attachment(
            project_id=project_id,
            bid_id=bid_id,
            attachment_id=attachment_id,
        )

        return func.HttpResponse(
            body=json.dumps(preview.to_dict()),
            status_code=200,
            mimetype="application/json",
        )

    except (KeyError, ValueError) as exc:
        logging.warning(
            "Bid attachment preview rejected: %s",
            exc,
        )

        return func.HttpResponse(
            body=json.dumps(
                {
                    "status": "rejected",
                    "message": str(exc),
                }
            ),
            status_code=400,
            mimetype="application/json",
        )

    except requests.HTTPError as exc:
        status_code = exc.response.status_code

        logging.exception(
            "BuildingConnected attachment request failed "
            "with status %s.",
            status_code,
        )

        return func.HttpResponse(
            body=json.dumps(
                {
                    "status": "unavailable",
                    "message": (
                        "BuildingConnected rejected an upstream "
                        "request."
                    ),
                }
            ),
            status_code=502,
            mimetype="application/json",
        )

    except Exception:
        logging.exception(
            "Unexpected bid attachment preview failure."
        )

        return func.HttpResponse(
            body=json.dumps(
                {
                    "status": "unavailable",
                    "message": (
                        "The attachment could not be prepared."
                    ),
                }
            ),
            status_code=503,
            mimetype="application/json",
        )

@app.route(
    route=(
        "projects/{projectId}/bids/{bidId}/"
        "attachments/{attachmentId}/write"
    ),
    methods=["POST"],
)
def write_bid_attachment(
    req: func.HttpRequest,
) -> func.HttpResponse:
    """
    Retrieve one validated BuildingConnected attachment and write it
    through the authenticated Power Automate workflow.
    """
    project_id = req.route_params.get("projectId", "")
    bid_id = req.route_params.get("bidId", "")
    attachment_id = req.route_params.get(
        "attachmentId",
        "",
    )

    sync_store = AttachmentSyncStore()
    claim_acquired = False

    try:
        claim = sync_store.try_claim(
            project_id=project_id,
            bid_id=bid_id,
            attachment_id=attachment_id,
            revision=0,
        )

        if not claim.acquired:
            return func.HttpResponse(
                body=json.dumps(
                    {
                        "status": "skipped",
                        "reason": claim.reason,
                        "projectId": project_id,
                        "bidId": bid_id,
                        "attachmentId": attachment_id,
                        "existingStatus": (
                            claim.existing_status
                        ),
                    }
                ),
                status_code=200,
                mimetype="application/json",
            )

        claim_acquired = True

        service = BidAttachmentService()

        prepared = service.prepare_attachment(
            project_id=project_id,
            bid_id=bid_id,
            attachment_id=attachment_id,
        )

        power_automate = PowerAutomateClient()

        result = power_automate.write_file(
            prepared.to_power_automate_payload()
        )

        sync_store.mark_completed(
            project_id=prepared.project_id,
            attachment_id=prepared.attachment_id,
            revision=prepared.revision,
            destination=prepared.relative_directory,
            file_name=prepared.file_name,
            size_bytes=prepared.size_bytes,
        )

        return func.HttpResponse(
            body=json.dumps(
                {
                    "status": result.get(
                        "status",
                        "written",
                    ),
                    "projectId": prepared.project_id,
                    "bidId": prepared.bid_id,
                    "attachmentId": (
                        prepared.attachment_id
                    ),
                    "revision": prepared.revision,
                    "relativeDirectory": (
                        prepared.relative_directory
                    ),
                    "fileName": prepared.file_name,
                    "sizeBytes": prepared.size_bytes,
                }
            ),
            status_code=200,
            mimetype="application/json",
        )

    except (KeyError, ValueError) as exc:
        if claim_acquired:
            sync_store.mark_failed(
                project_id=project_id,
                attachment_id=attachment_id,
                error_type=type(exc).__name__,
            )

        return func.HttpResponse(
            body=json.dumps(
                {
                    "status": "rejected",
                    "message": str(exc),
                }
            ),
            status_code=400,
            mimetype="application/json",
        )

    except requests.HTTPError as exc:
        if claim_acquired:
            sync_store.mark_failed(
                project_id=project_id,
                attachment_id=attachment_id,
                error_type="UpstreamHttpError",
            )

        upstream_status = (
            exc.response.status_code
            if exc.response is not None
            else None
        )

        logging.exception(
            "Bid attachment write failed. "
            "Upstream status: %s",
            upstream_status,
        )

        return func.HttpResponse(
            body=json.dumps(
                {
                    "status": "unavailable",
                    "message": (
                        "An upstream service rejected "
                        "the attachment write."
                    ),
                }
            ),
            status_code=502,
            mimetype="application/json",
        )

    except Exception as exc:
        if claim_acquired:
            sync_store.mark_failed(
                project_id=project_id,
                attachment_id=attachment_id,
                error_type=type(exc).__name__,
            )

        logging.exception(
            "Unexpected bid attachment write failure."
        )

        return func.HttpResponse(
            body=json.dumps(
                {
                    "status": "unavailable",
                    "message": (
                        "The attachment could not be written."
                    ),
                }
            ),
            status_code=503,
            mimetype="application/json",
        )