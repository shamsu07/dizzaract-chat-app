import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_settings_allows_local_dev_jwt_secret_in_local_environment() -> None:
    settings = Settings(
        environment="local",
        jwt_secret_key=Settings.local_dev_jwt_secret,
    )

    assert settings.jwt_secret_key == Settings.local_dev_jwt_secret


def test_settings_rejects_local_dev_jwt_secret_outside_local_environment() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY must be set"):
        Settings(
            environment="production",
            jwt_secret_key=Settings.local_dev_jwt_secret,
        )


def test_settings_allows_custom_jwt_secret_outside_local_environment() -> None:
    settings = Settings(
        environment="production",
        jwt_secret_key="real-deployment-secret-from-env-with-enough-length",
    )

    assert settings.jwt_secret_key == "real-deployment-secret-from-env-with-enough-length"
