import os
import time
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

API_KEY = os.getenv("GROQ_API_KEY")
if not API_KEY:
    raise SystemExit("Missing GROQ_API_KEY in .env file.")

MODEL = "openai/gpt-oss-20b"
TEMPERATURE = 0
MAX_INPUT_TOKENS = 450
PAUSE_SECONDS = 2
CATEGORIES = ["Billing", "Technical", "Account", "Shipping", "Feature Request"]

SYSTEM_PROMPT = """You are a support-ticket classifier.
Classify the customer support ticket into exactly one category:
Billing, Technical, Account, Shipping, Feature Request.
Reply with ONLY the exact category name. Do not add any extra words."""

FEW_SHOT_EXAMPLES = [
    ("Can I get a copy of last month's receipt for my tax records?", "Billing"),
    ("The website shows a 500 error every time I click Save.", "Technical"),
    ("How do I change the email address linked to my profile?", "Account"),
    ("The package arrived damaged and one item is missing.", "Shipping"),
    ("It would be great to export reports directly to CSV.", "Feature Request"),
]

TICKETS = [
    ("I was charged twice for my monthly subscription on my Visa card.", "Billing"),
    ("The mobile app crashes whenever I try to open a PDF invoice.", "Technical"),
    ("I forgot my password and the reset email never arrived.", "Account"),
    ("My order #4821 has been stuck in transit for six days.", "Shipping"),
    ("Please add a dark mode option to the web dashboard.", "Feature Request"),
    ("I canceled my plan last week, why was my card billed again?", "Billing"),
    ("After updating to v3.4, the desktop app fails to sync.", "Technical"),
    ("I changed my phone number and am locked out of two-factor auth.", "Account"),
    ("Order #4419 says delivered, but nothing is at my front door.", "Shipping"),
    ("Please add an option to export charts to PowerPoint.", "Feature Request"),
    ("My promo code did not apply at checkout and I paid full price.", "Billing"),
    ("The API returns 401 Unauthorized even with a new token.", "Technical"),
    ("How do I invite three teammates and set their permissions?", "Account"),
    ("Can I change the delivery address before pickup tomorrow?", "Shipping"),
    ("Adding a bulk-edit button for tags would save me hours.", "Feature Request"),
    ("We need our annual invoice updated with our new tax ID.", "Billing"),
    ("Uploading a 5MB CSV freezes the page with a 504 timeout.", "Technical"),
    ("I want to permanently delete my account and personal data.", "Account"),
    ("Express shipping promised 2 days, it has been 5 days now.", "Shipping"),
    ("An automatic webhook when ticket status changes would help.", "Feature Request"),
]


def estimate_tokens(text: str) -> int:
    return len(text) // 4 + 75


def build_user_prompt(ticket: str) -> str:
    lines = ["Examples:"]
    for ex_ticket, ex_category in FEW_SHOT_EXAMPLES:
        lines.append(f"Ticket: {ex_ticket}\nCategory: {ex_category}")
    lines.append(f"\nTicket: {ticket}\nCategory:")
    return "\n".join(lines)


def classify_ticket(client: Groq, ticket: str) -> tuple[str, int, int]:
    user_prompt = build_user_prompt(ticket)
    if estimate_tokens(SYSTEM_PROMPT + user_prompt) > MAX_INPUT_TOKENS:
        raise ValueError(f"Prompt exceeds the {MAX_INPUT_TOKENS} input token budget.")

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=TEMPERATURE,
    )
    raw = (response.choices[0].message.content or "").strip()
    prediction = raw if raw in CATEGORIES else "INVALID"
    prompt_tokens = response.usage.prompt_tokens
    total_tokens = response.usage.total_tokens

    if prompt_tokens > MAX_INPUT_TOKENS:
        raise ValueError(f"API used {prompt_tokens} input tokens, exceeding {MAX_INPUT_TOKENS}.")

    return prediction, prompt_tokens, total_tokens


def main() -> None:
    if {t for t, _ in TICKETS} & {t for t, _ in FEW_SHOT_EXAMPLES}:
        raise ValueError("Example tickets must not be in the test tickets.")

    client = Groq(api_key=API_KEY)
    correct = 0
    invalid = 0
    max_input = 0

    for i, (ticket, expected) in enumerate(TICKETS, start=1):
        predicted, prompt_tokens, total_tokens = classify_ticket(client, ticket)
        max_input = max(max_input, prompt_tokens)

        if predicted == "INVALID":
            invalid += 1
            status = "INVALID"
        elif predicted == expected:
            correct += 1
            status = "OK"
        else:
            status = "WRONG"

        print(
            f"{i:2d}. [{status:<7}] Expected: {expected:<15} | Predicted: {predicted:<15} "
            f"| Input: {prompt_tokens}/{MAX_INPUT_TOKENS} | Total: {total_tokens}"
        )

        if i < len(TICKETS):
            time.sleep(PAUSE_SECONDS)

    total = len(TICKETS)
    accuracy = (correct / total) * 100
    result = "PASS" if accuracy >= 80 and invalid == 0 else "FAIL"

    print(f"\nAccuracy: {correct}/{total} ({accuracy:.1f}%)")
    print(f"Invalid replies: {invalid}")
    print(f"Max input tokens: {max_input}/{MAX_INPUT_TOKENS}")
    print(f"Result: {result}")


if __name__ == "__main__":
    main()
