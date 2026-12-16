
import strawberry
from fastapi import FastAPI
from strawberry.fastapi import GraphQLRouter

# Define Student object type
@strawberry.type
class Student:
    id: strawberry.ID
    name: str
    age: int
    department: str


# Temporary student data
student_data = [
    Student(id="101", name="Prithivi", age=21, department="BCA"),
    Student(id="102", name="Arun", age=22, department="BBA")
]


# Define Query operations
@strawberry.type
class Query:

    # Get all students
    @strawberry.field
    def students(self) -> list[Student]:
        return student_data

    # Get one student
    @strawberry.field
    def student(self, id: strawberry.ID) -> Student | None:
        for s in student_data:
            if s.id == id:
                return s
        return None


# Define Mutation operation
@strawberry.type
class Mutation:

    # Create a new student
    @strawberry.mutation
    def create_student(
        self,
        name: str,
        age: int,
        department: str
    ) -> Student:

        new_student = Student(
            id=str(len(student_data) + 101),
            name=name,
            age=age,
            department=department
        )

        student_data.append(new_student)

        return new_student


# Create GraphQL schema
schema = strawberry.Schema(
    query=Query,
    mutation=Mutation
)

# Create FastAPI application
app = FastAPI()

# Connect GraphQL to FastAPI
graphql_app = GraphQLRouter(schema)

app.include_router(graphql_app, prefix="/graphql")



# python -m uvicorn graphql_student2:app --reload    RUN THIS IN TERMINAL TO START THE SERVER
# http://127.0.0.1:8000/graphql


# What you can perform
# 1. Create a student
# mutation {
#     createStudent(name: "Kumar", age: 23, department: "BCA") {
#         id
#         name
#         age
#         department
#     }
# }


# 2. Read all students
# query {
#     students {
#         id
#         name
#         age
#         department
#     }
# }


# 3. Read one student
# query {
#     student(id: "101") {
#         id
#         name
#         age
#         department
#     }
# }