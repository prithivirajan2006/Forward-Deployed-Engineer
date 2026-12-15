
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Create FastAPI application
app = FastAPI()

# Configure CORS middleware
app.add_middleware(
    CORSMiddleware,

    # Allow frontend running on port 3000
    allow_origins=["http://localhost:3000"],

    # Allow cookies and authentication credentials
    allow_credentials=True,

    # Allow GET, POST, PUT, DELETE methods
    allow_methods=["GET", "POST", "PUT", "DELETE"],

    # Allow all request headers
    allow_headers=["*"]
)

# Create a GET endpoint
@app.get("/user")
def get_user():
    return {
        "name": "Prithivi",
        "department": "BCA"
    }
