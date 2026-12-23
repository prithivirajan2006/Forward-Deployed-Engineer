
from pydantic import BaseModel, ValidationError

# Define one student
class Student(BaseModel):
    name: str
    age: int
    course: str

# Define multiple students
class StudentList(BaseModel):
    students: list[Student]

# Simulated AI responses
responses = [
    {
        "students": [
            {"name": "John", "age": "twenty", "course": "Python"},
            {"name": "David", "age": 25, "course": "Java"}
        ]
    },
    {
        "students": [
            {"name": "John", "age": 22, "course": "Python"},
            {"name": "David", "age": 40, "course": "Java"},
            {"name": "rahul", "age": "twenty", "course": "Python"},
            {"name": "prithivi", "age": 22, "course": "sql"}
        ]
    },
    {
        "students": [
            {"name": "madhan", "age": 19, "course": "power bi"},
            {"name": "suresh", "age": 20, "course": "Java"},
            {"name": "ramesh", "age": 21, "course": "C++"}
        ]
    }
]

# Retry up to 3 times
for attempt in range(3):

    try:
        print(f"\nAttempt {attempt + 1}")

        # Get AI response
        response = responses[attempt]

        # Validate response
        result = StudentList.model_validate(response)

        print("Valid response received!")

        # Display all students
        for student in result.students:
            print(student)

        break

    except ValidationError:
        print("Invalid response. Retrying...")

    except IndexError:
        print("No more responses available.")
        break

else:
    print("Failed after 3 attempts.")
