import pytest

from app.api.v1.auth import oauth_provider_config
from app.core.config import settings


@pytest.mark.asyncio
async def test_oauth_provider_config_only_exposes_ready_providers(monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "google-web-client.apps.googleusercontent.com")
    monkeypatch.setattr(settings, "FACEBOOK_APP_ID", "123456789")
    monkeypatch.setattr(settings, "FACEBOOK_APP_SECRET", "")

    config = await oauth_provider_config()

    assert config.google_client_id == "google-web-client.apps.googleusercontent.com"
    assert config.facebook_app_id is None


@pytest.mark.asyncio
async def test_oauth_provider_config_enables_facebook_with_server_secret(monkeypatch):
    monkeypatch.setattr(settings, "FACEBOOK_APP_ID", "123456789")
    monkeypatch.setattr(settings, "FACEBOOK_APP_SECRET", "server-only-secret")

    config = await oauth_provider_config()

    assert config.facebook_app_id == "123456789"
