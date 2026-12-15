
from fastapi import FastAPI

app = FastAPI()

students = {
    101: {"name": "Arun", "department": "BCA"},
    102: {"name": "Priya", "department": "BSc"},
    103: {"name": "Karthik", "department": "BCA"},
    104: {"name": "Divya", "department": "BCom"}
}

# Query parameter: department
@app.get("/students")
def get_students(department: str):

    # Filter students based on department
    result = {
        student_id: student
        for student_id, student in students.items()
        if student["department"] == department
    }

    if not result:
        return {"message": "No students found in the specified department"}

    return result
