from app import create_app
from config import TestConfig


def test_home_page_loads():
    app = create_app(TestConfig)

    client = app.test_client()

    response = client.get("/")

    assert response.status_code == 200