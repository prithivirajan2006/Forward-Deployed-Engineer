
from fastapi import FastAPI, Header

app = FastAPI()

@app.get("/api/students")
def get_students(api_version: str = Header()):

    if api_version == "1":
        return {
            "version": "V1",
            "students": ["Arun", "Ravi"]
        }

    elif api_version == "2":
        return {
            "version": "V2",
            "students": [
                {"id": 1, "name": "Arun"},
                {"id": 2, "name": "Ravi"}
            ]
        }

    return {"error": "Invalid API version"}


# Run:
# uvicorn header_versioning:app --reload


# Test URL:

# http://127.0.0.1:8000/api/students