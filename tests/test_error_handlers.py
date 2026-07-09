from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import SQLAlchemyError

from app.api.dependencies.auth import get_current_user
from app.main import app


async def test_unhandled_database_error_returns_structured_503() -> None:
    async def fail_get_current_user() -> object:
        raise SQLAlchemyError("db down")

    app.dependency_overrides[get_current_user] = fail_get_current_user

    try:
        transport = ASGITransport(app=app, raise_app_exceptions=False)

        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            response = await client.post(
                "/conversations",
                json={"title": "Will fail"},
                headers={"Authorization": "Bearer fake-token"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {
        "detail": {
            "code": "database_error",
            "message": "Request could not be completed",
        }
    }
