import json
import logging

import azure.functions as func

from buildingconnected.client import BuildingConnectedClient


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