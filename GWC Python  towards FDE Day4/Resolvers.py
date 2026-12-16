# # Resolvers in GraphQL

# ## 1. What is a Resolver?

# A **Resolver is a function in GraphQL that decides how to get or process the data requested by the user.**

# It acts as a connection between the GraphQL request and the source of the data.

# ## 2. Why do we use Resolvers?

# - To retrieve data from a list or database.
# - To search for a particular record using an ID.
# - To create, update, or delete records.
# - To decide what data should be returned to the user.

# ## 3. Student Data (Example Dataset)

# First, we define the Student object type and create a list containing student records.

# ```python
# @strawberry.type
# class Student:
#     id: strawberry.ID
#     name: str
#     age: int
#     department: str


# student_data = [
#     Student(id="101", name="Prithivi", age=21, department="BCA"),
#     Student(id="102", name="Arun", age=22, department="BBA")
# ]
# ```

# **Explanation:**

# - `Student` defines the structure of student information.
# - `student_data` is a Python list containing two Student objects.
# - Each Student object contains an ID, name, age, and department.

# ## 4. Examples of Resolvers

# ### Example 1: Get all students (READ)

# ```python
# @strawberry.field
# def students(self) -> list[Student]:
#     return student_data
# ```

# **Explanation:**

# - **Resolver:** The `students()` function is the resolver.
# - **`-> list[Student]`:** Specifies that the function is expected to return a list containing Student objects.
# - **`student_data`:** This is the Python list containing the student records.
# - **`return student_data`:** Returns all student records from the list to Strawberry.

# ### Example 2: Get one student (READ)

# ```python
# @strawberry.field
# def student(self, id: strawberry.ID) -> Student | None:
#     for s in student_data:
#         if s.id == id:
#             return s
#     return None
# ```

# **Explanation:**

# - **Resolver:** The `student()` function is the resolver.
# - **`id: strawberry.ID`:** Receives the student ID from the user.
# - **`-> Student | None`:** Specifies that the function can return one Student object or `None`.
# - **`student_data`:** The list containing all student records.
# - **`for s in student_data`:** Checks each student in the list.
# - **`if s.id == id`:** Checks whether the student's ID matches the ID provided by the user.
# - **`return s`:** Returns the matching student to Strawberry.
# - **`return None`:** Returns `None` if the student is not found.

# ### Example 3: Get data from a database (READ)

# Imagine that student information is stored in a database instead of a Python list.

# ```python
# @strawberry.field
# def students(self) -> list[Student]:
#     return database.get_all_students()
# ```

# **Explanation:**

# - **Resolver:** The `students()` function is the resolver.
# - **`-> list[Student]`:** Specifies that the function is expected to return a list of Student objects.
# - **`database.get_all_students()`:** Retrieves student records from the database.
# - **`return`:** Sends the retrieved records back to Strawberry.

# *Note: This is an illustrative example. A database connection and the `get_all_students()` function must be implemented before using it.*

# ### Example 4: Create a new student (CREATE)

# ```python
# @strawberry.mutation
# def create_student(
#     self,
#     name: str,
#     age: int,
#     department: str
# ) -> Student:

#     new_student = Student(
#         id="103",
#         name=name,
#         age=age,
#         department=department
#     )

#     student_data.append(new_student)

#     return new_student
# ```

# **Explanation:**

# - **Resolver:** The `create_student()` function is the resolver.
# - **`@strawberry.mutation`:** Makes this function available as a GraphQL Mutation.
# - **`name: str`:** Receives the student's name.
# - **`age: int`:** Receives the student's age.
# - **`department: str`:** Receives the student's department.
# - **`-> Student`:** Specifies that the function is expected to return one Student object.
# - **`new_student = Student(...)`:** Creates a new Student object.
# - **`id="103"`:** Assigns an ID to the new student.
# - **`name=name`:** Assigns the received name to the student.
# - **`age=age`:** Assigns the received age.
# - **`department=department`:** Assigns the received department.
# - **`student_data.append(new_student)`:** Adds the new student to the existing list.
# - **`return new_student`:** Returns the newly created student to Strawberry.

# ### Example 5: Update an existing student (UPDATE)

# ```python
# @strawberry.mutation
# def update_student(
#     self,
#     id: strawberry.ID,
#     name: str | None = None,
#     age: int | None = None,
#     department: str | None = None
# ) -> Student | None:

#     for s in student_data:
#         if s.id == id:

#             if name is not None:
#                 s.name = name

#             if age is not None:
#                 s.age = age

#             if department is not None:
#                 s.department = department

#             return s

#     return None
# ```

# **Explanation:**

# - **Resolver:** The `update_student()` function is the resolver.
# - **`@strawberry.mutation`:** Makes this function available as a GraphQL Mutation.
# - **`id: strawberry.ID`:** Receives the ID of the student that needs to be updated.
# - **`name: str | None = None`:** Receives a new name if provided. Otherwise, it keeps the existing name.
# - **`age: int | None = None`:** Receives a new age if provided.
# - **`department: str | None = None`:** Receives a new department if provided.
# - **`-> Student | None`:** Specifies that the function can return the updated Student object or `None`.
# - **`for s in student_data`:** Checks each student in the list.
# - **`if s.id == id`:** Checks whether the student's ID matches.
# - **`if name is not None`:** Checks whether a new name was provided.
# - **`s.name = name`:** Updates the student's name.
# - **`if age is not None`:** Checks whether a new age was provided.
# - **`s.age = age`:** Updates the student's age.
# - **`if department is not None`:** Checks whether a new department was provided.
# - **`s.department = department`:** Updates the student's department.
# - **`return s`:** Returns the updated student to Strawberry.
# - **`return None`:** Returns `None` if the student is not found.

# ### Example 6: Delete a student (DELETE)

# ```python
# @strawberry.mutation
# def delete_student(self, id: strawberry.ID) -> bool:

#     for s in student_data:
#         if s.id == id:
#             student_data.remove(s)
#             return True

#     return False
# ```

# **Explanation:**

# - **Resolver:** The `delete_student()` function is the resolver.
# - **`@strawberry.mutation`:** Makes this function available as a GraphQL Mutation.
# - **`id: strawberry.ID`:** Receives the ID of the student who needs to be deleted.
# - **`-> bool`:** Specifies that the function returns either `True` or `False`.
# - **`for s in student_data`:** Checks each student in the list.
# - **`if s.id == id`:** Checks whether the student's ID matches.
# - **`student_data.remove(s)`:** Removes the matching student from the list.
# - **`return True`:** Returns `True` if the student is successfully removed.
# - **`return False`:** Returns `False` if the student is not found.

# ## 5. Where can a Resolver get data from?

# | Data source | Example |
# |---|---|
# | Python list | `student_data` |
# | Database | MySQL, SQLite |
# | External API | Another application's API |
# | File | CSV or JSON file |

# ## 6. What are the Resolvers in your project?

# | Function | Purpose |
# |---|---|
# | `students()` | Get all students |
# | `student()` | Get one student |
# | `create_student()` | Create a student |
# | `update_student()` | Update student details |
# | `delete_student()` | Delete a student |

# ## Important Points to Remember

# 1. A resolver is a function that performs the work behind a GraphQL field or operation.
# 2. `-> list[Student]` tells us the expected return type.
# 3. `student_data` is the Python list containing student records.
# 4. `return student_data` sends those records back to Strawberry.
# 5. Resolvers can get data from a Python list, database, external API, or another source.
# 6. Query resolvers are used for Read operations.
# 7. Mutation resolvers are used for Create, Update, and Delete operations.

# **Concept completed.**