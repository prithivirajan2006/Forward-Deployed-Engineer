
from fastapi import FastAPI

app = FastAPI()

# Sample student data
students = {
    101: {"name": "Arun", "department": "BCA"},
    102: {"name": "Priya", "department": "BSc"},
    103: {"name": "Karthik", "department": "BCA"}
}

# {student_id} is a path parameter
@app.get("/students/{student_id}")
def get_student(student_id: int):

    # Find the student using the given ID
    return students[student_id]
