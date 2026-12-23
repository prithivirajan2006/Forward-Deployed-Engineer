
from pydantic import BaseModel

# Define the expected data structure
class Student(BaseModel):
    name: str
    age: int
    course: str

# Create student data
student = Student(
    name="John",
    age=22,
    course="Computer Science"
)

# Display student data
print(student)

# Generate JSON Schema
schema = Student.model_json_schema()

# Display JSON Schema
print("\nGenerated JSON Schema:")
print(schema)

# Convert student data into JSON
print("\nStudent JSON Output:")
print(student.model_dump_json(indent=4))
