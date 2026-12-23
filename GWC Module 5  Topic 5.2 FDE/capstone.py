# 1. Import libraries
from datetime import date
import math
from build import extract_invoice

# 2. Define the 5 sample invoices with expected values
INVOICES = [
    {
        "text": """
INVOICE
Vendor: CloudScale Technologies Inc.
Address: 100 Pine Street, San Francisco, CA 94111
Invoice Number: INV-2026-1001
Date: 2026-01-15
Items:
- Cloud Hosting: $800.00
- Storage Add-on: $250.00
- Support Plan: $200.00
Total Due: $1,250.00
""",
        "invoice_number": "INV-2026-1001",
        "date": date(2026, 1, 15),
        "total": 1250.00,
    },
    {
        "text": """
TAX INVOICE
From: BrightPaper Supplies
45 Anna Salai, Chennai, TN 600002
Inv No.: INV-2026-1002
Invoice Date: March 3, 2026
Details:
- Office Paper (10 reams): $120.00
- Toner Cartridges (2): $312.50
- Delivery: $50.00
Amount Payable: $482.50
""",
        "invoice_number": "INV-2026-1002",
        "date": date(2026, 3, 3),
        "total": 482.50,
    },
    {
        "text": """
BILLING STATEMENT
Northwind Hardware Co.
880 Lakeview Blvd, Seattle, WA 98109
Invoice #: INV-2026-1003
Issued: July 22, 2026
Charges:
- Laptop Workstation: $2,899.99
- Docking Station: $220.00
- Wireless Mouse: $80.00
Grand Total: $3,199.99
""",
        "invoice_number": "INV-2026-1003",
        "date": date(2026, 7, 22),
        "total": 3199.99,
    },
    {
        "text": """
INVOICE SUMMARY
Seller: FreshBite Catering LLC
210 Oak Avenue, Chicago, IL 60611
Invoice ID: INV-2026-1004
Date of Issue: October 12, 2026
Line Items:
- Catering Service: $550.00
- Beverages: $75.25
- Setup Fee: $50.00
Total Amount: $675.25
""",
        "invoice_number": "INV-2026-1004",
        "date": date(2026, 10, 12),
        "total": 675.25,
    },
    {
        "text": """
INVOICE
CyberShield Consulting
75 King Street, Suite 400, Toronto, ON M5X 1A9
Reference: INV-2026-1005
Date: 29 November 2026
Services:
- Security Audit: $1,500.00
- Penetration Test Summary: $290.75
- Admin Fee: $50.00
Balance Due: $1,840.75
""",
        "invoice_number": "INV-2026-1005",
        "date": date(2026, 11, 29),
        "total": 1840.75,
    },
]

# 3. Extract, validate, and compare each invoice
all_passed = True

for i, sample in enumerate(INVOICES, start=1):
    extracted, attempts = extract_invoice(sample["text"])

    if extracted is None:
        all_passed = False
        print(f"Invoice {i}: Validation failed (attempts: {attempts})")
        continue

    number_ok = extracted.invoice_number == sample["invoice_number"]
    date_ok = extracted.date == sample["date"]
    total_ok = math.isclose(extracted.total, sample["total"], abs_tol=0.001)

    if number_ok and date_ok and total_ok:
        print(f"Invoice {i}: MATCH (attempts: {attempts}) - {extracted.invoice_number}, {extracted.date}, {extracted.total:.2f}")
    else:
        all_passed = False
        print(
            f"Invoice {i}: MISMATCH (attempts: {attempts}) - "
            f"expected=({sample['invoice_number']}, {sample['date']}, {sample['total']:.2f}), "
            f"got=({extracted.invoice_number}, {extracted.date}, {extracted.total:.2f})"
        )

# 4. Print the final result
print(f"\nResult: {'PASS' if all_passed else 'FAIL'}")
