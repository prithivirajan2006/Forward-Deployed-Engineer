
from fastapi import FastAPI

app = FastAPI()

@app.get("/api/v1/students")
def get_students_v1():
    return {
        "version": "V1",
        "students": ["Arun", "Ravi"]
    }

@app.get("/api/v2/students")
def get_students_v2():
    return {
        "version": "V2",
        "students": [
            {"id": 1, "name": "Arun"},
            {"id": 2, "name": "Ravi"}
        ]
    }


# Run:
# uvicorn url_versioning:app --reload        # run this in terminal


# Test URLs:
# - V1: http://127.0.0.1:8000/api/v1/students
# - V2: http://127.0.0.1:8000/api/v2/students