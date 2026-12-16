
import strawberry
from fastapi import FastAPI
from strawberry.fastapi import GraphQLRouter

# - strawberry – To create GraphQL functionality.
# - FastAPI – To create our API application.
# - GraphQLRouter – To connect GraphQL with FastAPI.


# Define Student object type
@strawberry.type
class Student:
    id: strawberry.ID
    name: str
    age: int
    department: str

# Sample student data
students = [
    Student(id="101", name="Prithivi", age=21, department="BCA"),
    Student(id="102", name="Arun", age=22, department="BBA")
]


# Define Query
@strawberry.type
class Query:

    # Get all students
    @strawberry.field
    def students(self) -> list[Student]:
        return students


# Create GraphQL schema
schema = strawberry.Schema(query=Query)

# Create FastAPI application
app = FastAPI()

# Connect GraphQL with FastAPI
app.include_router(
    GraphQLRouter(schema),
    prefix="/graphql"
)

# python -m uvicorn graphql_student1:app --reload    RUN THIS IN TERMINAL TO START THE SERVER
# http://127.0.0.1:8000/graphql

# type Student {
#     id: ID!
#     name: String!
#     age: Int!
#     department: String!
# }

# type Query {
#     students: [Student]
#     student(id: ID!): Student
# }

# type Mutation {
#     createStudent(
#         name: String!
#         age: Int!
#         department: String!
#     ): Student
# }


# What you wrote	           What it does
# Student	               Defines student structure
# Query	               Defines what data can be retrieved
# Mutation	           Defines what data can be modified
