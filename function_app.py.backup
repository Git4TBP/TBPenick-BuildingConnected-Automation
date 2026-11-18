import json
import logging

import azure.functions as func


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