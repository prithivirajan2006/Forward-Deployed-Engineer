
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()

# Product data
products = [
    {"id": 1, "name": "Laptop", "price": 50000},
    {"id": 2, "name": "Mobile", "price": 20000}
]

# Request model
class Product(BaseModel):
    name: str
    price: float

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

# Add product
@app.post("/products")
def add_product(product: Product):
    new_product = {
        "id": max([p["id"] for p in products], default=0) + 1,
        "name": product.name,
        "price": product.price
    }

    products.append(new_product)
    return new_product
