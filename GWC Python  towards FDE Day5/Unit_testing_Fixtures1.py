
from fastapi import FastAPI, HTTPException

app = FastAPI()

# Product data
products = [
    {"id": 1, "name": "Laptop", "price": 50000},
    {"id": 2, "name": "Mobile", "price": 20000}
]


# Get all products
@app.get("/products")
def get_products():
    return products


# Find product by ID
def find_product(product_id):
    for product in products:
        if product["id"] == product_id:
            return product

    return None


# Get product by ID
@app.get("/products/{product_id}")
def get_product(product_id: int):
    product = find_product(product_id)

    if product is None:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    return product


# Add product
@app.post("/products")
def add_product(product: dict):
    products.append(product)
    return product


# Delete product
@app.delete("/products/{product_id}")
def delete_product(product_id: int):
    product = find_product(product_id)

    if product is None:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    products.remove(product)

    return {"message": "Product deleted"}
