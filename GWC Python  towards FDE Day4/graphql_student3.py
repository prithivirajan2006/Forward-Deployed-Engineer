
import strawberry
from fastapi import FastAPI
from strawberry.fastapi import GraphQLRouter


# 1. Define Student object type
@strawberry.type
class Student:
    id: strawberry.ID
    name: str
    age: int
    department: str


# 2. Temporary student data
student_data = [
    Student(id="101", name="Prithivi", age=21, department="BCA"),
    Student(id="102", name="Arun", age=22, department="BBA")
]


# 3. Define Query operations (READ)
@strawberry.type
class Query:

    # Get all students
    @strawberry.field
    def students(self) -> list[Student]:
        return student_data

    # Get one student using ID
    @strawberry.field
    def student(self, id: strawberry.ID) -> Student | None:
        for s in student_data:
            if s.id == id:
                return s
        return None


# 4. Define Mutation operations (CREATE, UPDATE, DELETE)
@strawberry.type
class Mutation:

    # CREATE a new student
    @strawberry.mutation
    def create_student(
        self,
        name: str,
        age: int,
        department: str
    ) -> Student:

        # Generate a new ID
        new_id = str(max(int(s.id) for s in student_data) + 1) if student_data else "101"

        # Create a new student object
        new_student = Student(
            id=new_id,
            name=name,
            age=age,
            department=department
        )

        # Add the student to the list
        student_data.append(new_student)

        return new_student

    # UPDATE an existing student
    @strawberry.mutation
    def update_student(
        self,
        id: strawberry.ID,
        name: str | None = None,
        age: int | None = None,
        department: str | None = None
    ) -> Student | None:

        for s in student_data:
            if s.id == id:

                if name is not None:
                    s.name = name

                if age is not None:
                    s.age = age

                if department is not None:
                    s.department = department

                return s

        return None

    # DELETE a student
    @strawberry.mutation
    def delete_student(self, id: strawberry.ID) -> bool:

        for s in student_data:
            if s.id == id:
                student_data.remove(s)
                return True

        return False


# 5. Create GraphQL schema
schema = strawberry.Schema(
    query=Query,
    mutation=Mutation
)


# 6. Create FastAPI application
app = FastAPI()


# 7. Connect GraphQL to FastAPI
graphql_app = GraphQLRouter(schema)

app.include_router(
    graphql_app,
    prefix="/graphql"
)
