
from pydantic import BaseModel

# Define Address model
class Address(BaseModel):
    city: str
    state: str
    country: str

# Define Student model
class Student(BaseModel):
    name: str
    age: int
    address: Address

# Create student data
student = Student(
    name="John",
    age=22,
    address={
        "city": "Chennai",
        "state": "Tamil Nadu",
        "country": "India"
    }
)

# Display student information
print(student)

# Convert student data into JSON
print("\nStudent JSON Output:")
print(student.model_dump_json(indent=4))
