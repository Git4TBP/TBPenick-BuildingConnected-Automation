import json
import os
from typing import Any

from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient


def _get_secret_client() -> SecretClient:
    """Create a Key Vault client using the current Azure identity."""
    vault_url = os.environ["BC_KEY_VAULT_URL"]

    credential = DefaultAzureCredential()

    return SecretClient(
        vault_url=vault_url,
        credential=credential,
    )


def get_token_state() -> dict[str, Any]:
    """
    Read the BuildingConnected token state from Azure Key Vault.

    This application is a read-only consumer of token state.
    Token refresh and rotation remain owned by the BuildingConnected Agent.
    """
    secret_name = os.environ["BC_TOKEN_SECRET_NAME"]

    client = _get_secret_client()
    secret = client.get_secret(secret_name)

    if not secret.value:
        raise RuntimeError("BuildingConnected token state is empty.")

    try:
        token_state = json.loads(secret.value)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            "BuildingConnected token state is not valid JSON."
        ) from exc

    return token_state


def get_access_token() -> str:
    """
    Return the current BuildingConnected access token without logging it.
    """
    token_state = get_token_state()

    access_token = token_state.get("access_token")

    if not access_token:
        raise RuntimeError(
            "BuildingConnected token state does not contain an access token."
        )

    return str(access_token)