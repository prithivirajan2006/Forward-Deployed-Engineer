
import pytest
from unittest.mock import Mock
from inspect import Signature
from fastapi.testclient import TestClient

import Build_topic_ticket_api_2_3 as main


# Fixture 1: Mock authentication
@pytest.fixture
def mock_auth():
    auth = Mock(return_value={"username": "fake_user_123"})

    # Tell FastAPI that this mock requires no request parameters
    auth.__signature__ = Signature()

    return auth


# Fixture 2: Testing client
@pytest.fixture
def client(mock_auth):

    # Prepare fresh ticket data
    main.tickets = [
        {"id": 1, "title": "Login Issue", "status": "Open"},
        {"id": 2, "title": "Payment Issue", "status": "Closed"}
    ]

    # Replace real authentication with mock authentication
    main.app.dependency_overrides[main.get_current_user] = mock_auth

    yield TestClient(main.app)

    # Remove the mock after testing
    main.app.dependency_overrides.pop(main.get_current_user, None)


# Test 1: Get all tickets
def test_get_tickets(client):

    response = client.get("/tickets")

    assert response.status_code == 200
    assert len(response.json()) == 2


# Test 2: Get ticket by ID
def test_get_ticket(client):

    response = client.get("/tickets/1")

    assert response.status_code == 200
    assert response.json()["title"] == "Login Issue"


# Test 3: Get invalid ticket
def test_invalid_ticket(client):

    response = client.get("/tickets/100")

    assert response.status_code == 404


# Test 4: Create a ticket
def test_create_ticket(client):

    response = client.post(
        "/tickets",
        json={
            "title": "Network Issue",
            "status": "Open"
        }
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Network Issue"
    assert response.json()["id"] == 3


# Test 5: Delete a ticket
def test_delete_ticket(client):

    response = client.delete("/tickets/2")

    assert response.status_code == 200
    assert response.json()["message"] == "Ticket deleted"


# Test 6: Check whether authentication was mocked
def test_mock_authentication(client, mock_auth):

    client.get("/tickets")

    mock_auth.assert_called_once()
