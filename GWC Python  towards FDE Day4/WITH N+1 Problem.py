
import strawberry
from fastapi import FastAPI
from strawberry.fastapi import GraphQLRouter

students = [
    {"id": 1, "name": "Arun", "dept_id": 101},
    {"id": 2, "name": "Ravi", "dept_id": 102},
    {"id": 3, "name": "Kumar", "dept_id": 101}
]

departments = [
    {"id": 101, "name": "CS"},
    {"id": 102, "name": "Maths"}
]

@strawberry.type
class Department:
    id: int
    name: str

@strawberry.type
class Student:
    id: int
    name: str
    dept_id: int

    @strawberry.field
    def department(self) -> Department:
        print("Department query")

        for d in departments:
            if d["id"] == self.dept_id:
                return Department(**d)

@strawberry.type
class Query:
    @strawberry.field
    def get_students(self) -> list[Student]:
        print("Students query")
        return [Student(**s) for s in students]

app = FastAPI()
app.include_router(
    GraphQLRouter(strawberry.Schema(query=Query)),
    prefix="/graphql"
)
