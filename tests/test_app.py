"""
First unit test: checks that the app starts and the home page loads.
Run every test from the SWE-Project folder with:
    pytest
"""
from app import create_app
from config import TestConfig


def test_home_page_loads():
    # Build a separate app that uses the in-memory test database
    app = create_app(TestConfig)

    # test_client() is a fake browser that tests use to open pages
    client = app.test_client()

    # Open the home page
    response = client.get("/")

    # 200 is the HTTP code for "page loaded OK"
    assert response.status_code == 200