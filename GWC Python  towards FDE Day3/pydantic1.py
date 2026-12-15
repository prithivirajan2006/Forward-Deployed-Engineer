from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

class Student(BaseModel):
    name: str
    age: int
    department: str

@app.post("/students")
def create_student(student: Student):
    return student



# python -m uvicorn pydantic1:app --reload    # ENTER THIS CAMMANT IN THE TERMINAL TO RUN 