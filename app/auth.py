"""Microsoft Entra ID authentication via MSAL (client credentials)."""

from __future__ import annotations

import logging
import threading
from abc import ABC, abstractmethod
from typing import Protocol

import msal

from app.config import Settings

logger = logging.getLogger(__name__)

GRAPH_SCOPE = ["https://graph.microsoft.com/.default"]


class TokenProvider(Protocol):
    def get_access_token(self) -> str:
        """Return a valid Graph access token."""


class AuthProvider(ABC):
    @abstractmethod
    def get_access_token(self) -> str:
        raise NotImplementedError


class ClientSecretAuthProvider(AuthProvider):
    """Client secret flow; swap implementation for cert/MI without changing Graph client."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._lock = threading.Lock()
        self._app = msal.ConfidentialClientApplication(
            client_id=settings.client_id,
            client_credential=settings.client_secret,
            authority=settings.authority,
        )
        self._token: str | None = None

    def get_access_token(self) -> str:
        with self._lock:
            accounts = self._app.get_accounts()
            if accounts:
                result = self._app.acquire_token_silent(GRAPH_SCOPE, account=accounts[0])
                if result and "access_token" in result:
                    self._token = result["access_token"]
                    return self._token

            result = self._app.acquire_token_for_client(scopes=GRAPH_SCOPE)
            if not result or "access_token" not in result:
                error = (result or {}).get("error_description", "unknown error")
                logger.error(
                    "Token acquisition failed",
                    extra={"structured": {"error_description": error[:200]}},
                )
                raise RuntimeError("Failed to acquire Microsoft Graph access token")
            self._token = result["access_token"]
            return self._token


def create_auth_provider(settings: Settings) -> AuthProvider:
    return ClientSecretAuthProvider(settings)