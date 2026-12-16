import strawberry
from fastapi import FastAPI
from strawberry.fastapi import GraphQLRouter

app = FastAPI()

products = [
    {"id": 1, "name": "Laptop", "price": 50000},
    {"id": 2, "name": "Mobile", "price": 20000}
]

# GraphQL Product type
@strawberry.type
class Product:
    id: int
    name: str
    price: float

# GraphQL Query
@strawberry.type
class Query:
    @strawberry.field
    def get_products(self) -> list[Product]:
        return [Product(**product) for product in products]

# GraphQL Schema
schema = strawberry.Schema(query=Query)

# GraphQL endpoint
app.include_router(
    GraphQLRouter(schema),
    prefix="/graphql"
)

# Existing REST endpoint remains unchanged
@app.get("/products")
def get_products():
    return products