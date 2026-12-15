from fastapi import FastAPI, Depends

app = FastAPI()

# Dependency function
def get_user():
    return "Prithivi"

# API endpoint
@app.get("/user")
def welcome_user(user: str = Depends(get_user)):
    return {"message": f"Welcome {user}"}


# python -m uvicorn dependency:app --reload    # runn this in terminal