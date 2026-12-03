from unittest.mock import MagicMock, patch

from app.auth import ClientSecretAuthProvider
from app.config import Settings


def test_client_secret_auth_acquires_token(settings: Settings):
    mock_app = MagicMock()
    mock_app.get_accounts.return_value = []
    with patch("app.auth.msal.ConfidentialClientApplication", return_value=mock_app):
        provider = ClientSecretAuthProvider(settings)
    with patch.object(provider._app, "get_accounts", return_value=[]):
        with patch.object(
            provider._app,
            "acquire_token_for_client",
            return_value={"access_token": "abc123"},
        ):
            assert provider.get_access_token() == "abc123"


def test_client_secret_auth_uses_silent_cache(settings: Settings):
    mock_app = MagicMock()
    with patch("app.auth.msal.ConfidentialClientApplication", return_value=mock_app):
        provider = ClientSecretAuthProvider(settings)
    account = {"home_account_id": "x"}
    with patch.object(provider._app, "get_accounts", return_value=[account]):
        with patch.object(
            provider._app,
            "acquire_token_silent",
            return_value={"access_token": "cached"},
        ) as silent:
            assert provider.get_access_token() == "cached"
            silent.assert_called_once()