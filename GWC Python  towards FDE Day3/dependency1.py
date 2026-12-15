from fastapi import FastAPI, Depends

app = FastAPI()

# Dependency function
def get_user(user_id: int):
    return {"user_id": user_id, "name": "Prithivi"}

# API endpoint
@app.get("/user")
def read_user(user: dict = Depends(get_user)):
    return {"message": f"Welcome {user['name']} with ID {user['user_id']}"}


# python -m uvicorn dependency1:app --reload    # runn this in terminal

# http://127.0.0.1:8000/user?user_id=101