
import strawberry
from strawberry.dataloader import DataLoader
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

async def load_departments(ids: list[int]):
    print("Department batch query")

    return [
        Department(**d)
        for id in ids
        for d in departments
        if d["id"] == id
    ]

@strawberry.type
class Student:
    id: int
    name: str
    dept_id: int

    @strawberry.field
    async def department(self, info: strawberry.Info) -> Department:
        return await info.context["loader"].load(self.dept_id)

@strawberry.type
class Query:
    @strawberry.field
    def get_students(self) -> list[Student]:
        print("Students query")
        return [Student(**s) for s in students]

async def get_context():
    return {"loader": DataLoader(load_fn=load_departments)}

app = FastAPI()
app.include_router(
    GraphQLRouter(
        strawberry.Schema(query=Query),
        context_getter=get_context
    ),
    prefix="/graphql"
)
