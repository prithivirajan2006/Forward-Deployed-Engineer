import strawberry
from fastapi import FastAPI
from strawberry.fastapi import GraphQLRouter

app = FastAPI()

# Ticket data
tickets = [
    {"id": 1, "title": "Login Issue"},
    {"id": 2, "title": "Payment Issue"}
]

# GraphQL Ticket type
@strawberry.type
class Ticket:
    id: int
    title: str

# GraphQL Query
@strawberry.type
class Query:
    @strawberry.field
    def get_tickets(self) -> list[Ticket]:
        return [Ticket(**ticket) for ticket in tickets]

# GraphQL Schema
schema = strawberry.Schema(query=Query)

# V1 GraphQL route
app.include_router(
    GraphQLRouter(schema),
    prefix="/v1/graphql"
)

# V2 GraphQL route
app.include_router(
    GraphQLRouter(schema),
    prefix="/v2/graphql"
)

# python -m uvicorn Build_topic2_1:app --reload 