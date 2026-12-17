
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient
import Unit_testing_Fixtures1 as main


# Fixture: Prepare product data
@pytest.fixture
def product_data():
    return [
        {"id": 1, "name": "Laptop", "price": 50000},
        {"id": 2, "name": "Mobile", "price": 20000}
    ]


# Fixture: Create testing client
@pytest.fixture
def client(product_data):
    main.products = product_data
    return TestClient(main.app)


# Test 1: Get all products
def test_get_products(client):
    response = client.get("/products")

    assert response.status_code == 200
    assert len(response.json()) == 2


# Test 2: Get product by ID
def test_get_product(client):
    response = client.get("/products/1")

    assert response.status_code == 200
    assert response.json()["name"] == "Laptop"


# Test 3: Mock the database function
def test_mock_product(client):

    with patch(
        "Unit_testing_Fixtures1.find_product"
    ) as mock_function:

        mock_function.return_value = {
            "id": 10,
            "name": "Tablet",
            "price": 15000
        }

        response = client.get("/products/10")

        assert response.status_code == 200
        assert response.json()["name"] == "Tablet"

        mock_function.assert_called_once_with(10)


# Test 4: Mock a product that does not exist
def test_mock_invalid_product(client):

    with patch(
        "Unit_testing_Fixtures1.find_product",
        return_value=None
    ):

        response = client.get("/products/100")

        assert response.status_code == 404


# Test 5: Add a product
def test_add_product(client):
    response = client.post(
        "/products",
        json={"id": 3, "name": "Tablet", "price": 15000}
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Tablet"


# Test 6: Delete a product
def test_delete_product(client):
    response = client.delete("/products/2")

    assert response.status_code == 200
    assert response.json()["message"] == "Product deleted"

# python -m pytest -v    #runnnthis in vs code terminal

# python -m pytest test_Unit_testing_Mocking2.py -v       #runnnthis in vs code terminal 