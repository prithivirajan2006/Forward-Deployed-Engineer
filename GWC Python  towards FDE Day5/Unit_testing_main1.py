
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


# Get product by ID
@app.get("/products/{product_id}")
def get_product(product_id: int):
    for product in products:
        if product["id"] == product_id:
            return product

    raise HTTPException(status_code=404, detail="Product not found")


# Add a product
@app.post("/products")
def add_product(product: dict):
    products.append(product)
    return product


# Delete a product
@app.delete("/products/{product_id}")
def delete_product(product_id: int):
    for product in products:
        if product["id"] == product_id:
            products.remove(product)
            return {"message": "Product deleted"}

    raise HTTPException(status_code=404, detail="Product not found")
