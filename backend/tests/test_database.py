from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.storage import database


def test_database_connectivity():
    with TestClient(app) as client:
        response = client.get("/ready")

        assert response.status_code == 200
        assert response.json()["database"] == "healthy"

        with database.pool.connection() as conn:
            result = conn.execute(
                "SELECT current_database() AS name"
            ).fetchone()

            assert result["name"] == "smartsearch"