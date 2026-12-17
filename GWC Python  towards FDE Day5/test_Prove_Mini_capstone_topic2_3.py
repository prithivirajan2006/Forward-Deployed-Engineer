

import pytest
from fastapi.testclient import TestClient

from Prove_Mini_capstone_topic2_3 import app, products


# Testing client fixture
@pytest.fixture
def client():
    products.clear()
    products.extend([
        {"id": 1, "name": "Laptop", "price": 50000},
        {"id": 2, "name": "Mobile", "price": 20000}
    ])

    with TestClient(app) as test_client:
        yield test_client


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


# Test 3: Invalid product ID
def test_invalid_product(client):
    response = client.get("/products/100")

    assert response.status_code == 404
    assert response.json()["detail"] == "Product not found"


# Test 4: Add product
def test_add_product(client):
    response = client.post(
        "/products",
        json={"name": "Tablet", "price": 30000}
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Tablet"


# Test 5: Invalid product data
def test_invalid_product_data(client):
    response = client.post(
        "/products",
        json={"name": "Tablet"}
    )

    assert response.status_code == 422


# Test 6: Invalid product ID format
def test_invalid_product_id_format(client):
    response = client.get("/products/abc")

    assert response.status_code == 422




# python -m pytest test_Prove_Mini_capstone_topic2_3.py -v