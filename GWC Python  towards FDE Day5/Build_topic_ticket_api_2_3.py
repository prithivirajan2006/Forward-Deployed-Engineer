
from fastapi import FastAPI, Depends, HTTPException, Header
from pydantic import BaseModel

app = FastAPI()

# Ticket data
tickets = [
    {"id": 1, "title": "Login Issue", "status": "Open"},
    {"id": 2, "title": "Payment Issue", "status": "Closed"}
]


# Authentication dependency
def get_current_user(token: str = Header(...)):
    if token != "secret123":
        raise HTTPException(status_code=401, detail="Invalid token")

    return {"username": "admin"}


# Request model
class TicketCreate(BaseModel):
    title: str
    status: str


# Get all tickets
@app.get("/tickets")
def get_tickets(user=Depends(get_current_user)):
    return tickets


# Get ticket by ID
@app.get("/tickets/{ticket_id}")
def get_ticket(ticket_id: int, user=Depends(get_current_user)):
    for ticket in tickets:
        if ticket["id"] == ticket_id:
            return ticket

    raise HTTPException(status_code=404, detail="Ticket not found")


# Create ticket
@app.post("/tickets")
def create_ticket(data: TicketCreate, user=Depends(get_current_user)):
    new_ticket = {
        "id": max([ticket["id"] for ticket in tickets], default=0) + 1,
        "title": data.title,
        "status": data.status
    }

    tickets.append(new_ticket)
    return new_ticket


# Delete ticket
@app.delete("/tickets/{ticket_id}")
def delete_ticket(ticket_id: int, user=Depends(get_current_user)):
    for ticket in tickets:
        if ticket["id"] == ticket_id:
            tickets.remove(ticket)
            return {"message": "Ticket deleted"}

    raise HTTPException(status_code=404, detail="Ticket not found")
