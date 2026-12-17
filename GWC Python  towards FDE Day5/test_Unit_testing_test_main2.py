
from fastapi.testclient import TestClient
from Unit_testing_main1 import app

client = TestClient(app)


# Test 1: Get all products
def test_get_products():
    response = client.get("/products")

    assert response.status_code == 200
    assert len(response.json()) == 2


# Test 2: Get product by ID
def test_get_product():
    response = client.get("/products/1")

    assert response.status_code == 200
    assert response.json()["name"] == "Laptop"


# Test 3: Get invalid product
def test_invalid_product():
    response = client.get("/products/100")

    assert response.status_code == 404


# Test 4: Add a product
def test_add_product():
    response = client.post(
        "/products",
        json={"id": 3, "name": "Tablet", "price": 15000}
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Tablet"


# Test 5: Delete a product
def test_delete_product():
    response = client.delete("/products/2")

    assert response.status_code == 200
    assert response.json()["message"] == "Product deleted"


# python -m pytest -v                                      #runnnthis in vs code terminal 
# python -m pytest test_Unit_testing_test_main2.py -v       #runnnthis in vs code terminal 