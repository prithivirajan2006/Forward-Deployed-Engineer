# 1. Import libraries
from datetime import date
import json
from pathlib import Path
from dotenv import dotenv_values
from groq import Groq
from pydantic import BaseModel, ValidationError

# 2. Load the API key (strictly from .env next to this file)
env_path = Path(__file__).with_name(".env")
api_key = dotenv_values(env_path).get("GROQ_API_KEY")
if not api_key:
    raise ValueError(f"GROQ_API_KEY not found in {env_path}")

# 3. Create the Groq client
MODEL = "openai/gpt-oss-20b"
MAX_ATTEMPTS = 3
client = Groq(api_key=api_key)

# 4. Define the nested Pydantic models
class Vendor(BaseModel):
    name: str
    address: str

class Invoice(BaseModel):
    invoice_number: str
    date: date
    total: float
    vendor: Vendor

# 5. Set the sample invoice
SAMPLE_INVOICE = """
INVOICE

From:
Acme Office Supplies Ltd.
420 Market Street, Suite 300, Austin, TX 78701

Invoice Number: INV-2026-0142
Date: December 18, 2026

Items:
- Ergonomic Chair (x2): $350.00
- Standing Desk Mat (x2): $90.00
- Shipping: $25.50

Total Due: $465.50
"""

# 6. Build the JSON schema
schema = json.dumps(Invoice.model_json_schema(), indent=2)

# 7. Extract and validate with automatic retry
def extract_invoice(invoice_text):
    messages = [
        {
            "role": "system",
            "content": "You extract invoice fields and return only valid JSON matching the provided schema.",
        },
        {
            "role": "user",
            "content": (
                f"Extract the invoice fields from the text below.\n"
                f"Return only JSON matching this schema:\n{schema}\n\n"
                f"Invoice text:\n{invoice_text}"
            ),
        },
    ]

    for attempt in range(1, MAX_ATTEMPTS + 1):
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            response_format={"type": "json_object"},
            temperature=0,
        )
        raw_text = response.choices[0].message.content or ""

        try:
            data = json.loads(raw_text)
            invoice = Invoice.model_validate(data)
            return invoice, attempt
        except (json.JSONDecodeError, ValidationError) as err:
            if attempt < MAX_ATTEMPTS:
                messages.append({"role": "assistant", "content": raw_text})
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            f"Your previous JSON failed parsing or validation:\n{err}\n"
                            f"Fix the error and return only valid JSON matching the schema."
                        ),
                    }
                )

    return None, MAX_ATTEMPTS

# 8. Run the extractor
if __name__ == "__main__":
    result, attempts = extract_invoice(SAMPLE_INVOICE)
    if result is not None:
        print(f"Attempts: {attempts}")
        print(result.model_dump_json(indent=2))
    else:
        print(f"Failed after {attempts} attempts.")
