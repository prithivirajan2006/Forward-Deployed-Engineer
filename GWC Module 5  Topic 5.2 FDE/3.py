
from pydantic import BaseModel, ValidationError

# Define expected response structure
class Student(BaseModel):
    name: str
    age: int
    course: str

# AI model response (valid data)
response = {
    "name": "John",
    "age": 22,
    "course": "Computer Science"
}

# Validate the response
try:
    student = Student.model_validate(response)

    print("Response is valid!")
    print(student)

except ValidationError as e:
    print("Response is invalid!")
    print(e)

# AI model response (invalid data)
invalid_response = {
    "name": "John",
    "age": "twenty",
    "course": "Computer Science"
}

# Validate the invalid response
try:
    student = Student.model_validate(invalid_response)

    print("\nResponse is valid!")
    print(student)

except ValidationError as e:
    print("\nResponse is invalid!")
    print(e)
