from pydantic import BaseModel, Field, ValidationError
from typing import Literal, Annotated

# Define Email Notification
class EmailNotification(BaseModel):
    channel: Literal["email"]
    email: str
    subject: str

# Define SMS Notification
class SMSNotification(BaseModel):
    channel: Literal["sms"]
    phone_number: str
    message: str

# Create a Discriminated Union
Notification = Annotated[
    EmailNotification | SMSNotification,
    Field(discriminator="channel")
]

# Define the main notification model
class NotificationResponse(BaseModel):
    notification: Notification

# Simulated AI responses
responses = [
    {
        "notification": {
            "channel": "email",
            "email": "john@gmail.com",
            "subject": "Welcome to Python  i should write a mail over heair "
        }
    },
    {
        "notification": {
            "channel": "sms",
            "phone_number": "9876543210",
            "message": "Your OTP is 1234"
        }
    }
]

# Validate AI responses
for response in responses:

    try:
        result = NotificationResponse.model_validate(response)

        print("Valid response received!")
        print(result.notification)

    except ValidationError as e:
        print("Invalid response!")
        print(e)