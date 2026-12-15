
from fastapi import FastAPI
from pydantic import BaseModel

# Create the FastAPI application
app = FastAPI()

# Define the expected student data
class Student(BaseModel):
    name: str
    age: int
    department: str

# Create a POST endpoint
@app.post("/students")
def create_student(student: Student):

    # FastAPI validates the request using Pydantic
    return {
        "message": "Student created successfully",
        "student": student
    }

