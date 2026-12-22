import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

API_KEY = os.getenv("GROQ_API_KEY")
if not API_KEY:
    raise SystemExit("Missing GROQ_API_KEY in .env file.")

MODEL = "openai/gpt-oss-20b"
MAX_INPUT_TOKENS = 450
CATEGORIES = ["Billing", "Technical", "Account", "Shipping", "Feature Request"]

SAMPLE_TICKETS = [
    ("I was charged twice for my monthly subscription on my Visa card.", "Billing"),
    ("The mobile app crashes whenever I try to open a PDF invoice.", "Technical"),
    ("I forgot my password and the reset email never arrived.", "Account"),
    ("My order #4821 has been stuck in transit for six days.", "Shipping"),
    ("Please add a dark mode option to the web dashboard.", "Feature Request"),
]

FEW_SHOT_EXAMPLES = [
    ("Can I get a copy of last month's receipt for my tax records?", "Billing"),
    ("The website shows a 500 error every time I click Save.", "Technical"),
    ("How do I change the email address linked to my profile?", "Account"),
    ("The package arrived damaged and one item is missing.", "Shipping"),
    ("It would be great to export reports directly to CSV.", "Feature Request"),
]


def estimate_tokens(text: str) -> int:
    # Rough estimate (1 token ≈ 4 chars) plus chat-template overhead
    return len(text) // 4 + 20


def build_prompt(ticket: str, examples: list[tuple[str, str]] | None = None) -> str:
    lines = [
        f"Classify this support ticket into one category: {', '.join(CATEGORIES)}.",
        "Reply with ONLY the exact category name.",
    ]
    if examples:
        lines.append("\nExamples:")
        for ex_ticket, ex_category in examples:
            lines.append(f"Ticket: {ex_ticket}\nCategory: {ex_category}")

    lines.append(f"\nTicket: {ticket}\nCategory:")
    return "\n".join(lines)


def classify_ticket(
    client: Groq, ticket: str, examples: list[tuple[str, str]] | None = None
) -> tuple[str, int, int]:
    prompt = build_prompt(ticket, examples)
    if estimate_tokens(prompt) > MAX_INPUT_TOKENS:
        raise ValueError(f"Prompt exceeds the {MAX_INPUT_TOKENS} input token budget.")

    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
    )
    prediction = (response.choices[0].message.content or "").strip()
    prompt_tokens = response.usage.prompt_tokens
    total_tokens = response.usage.total_tokens

    if prompt_tokens > MAX_INPUT_TOKENS:
        raise ValueError(
            f"API used {prompt_tokens} input tokens, exceeding {MAX_INPUT_TOKENS}."
        )

    return prediction, prompt_tokens, total_tokens


def run_evaluation(
    client: Groq, title: str, examples: list[tuple[str, str]] | None = None
) -> None:
    print(f"\n=== {title} ===")
    correct = 0

    for i, (ticket, expected) in enumerate(SAMPLE_TICKETS, start=1):
        predicted, prompt_tokens, total_tokens = classify_ticket(client, ticket, examples)
        is_correct = predicted.lower() == expected.lower()
        correct += int(is_correct)
        status = "OK" if is_correct else "WRONG"
        print(
            f"{i}. [{status}] Expected: {expected} | Predicted: {predicted} "
            f"| Input tokens: {prompt_tokens}/{MAX_INPUT_TOKENS} | Total tokens: {total_tokens}"
        )

    print(f"Score: {correct}/{len(SAMPLE_TICKETS)}")


if __name__ == "__main__":
    client = Groq(api_key=API_KEY)
    run_evaluation(client, "Zero-Shot Classification")
    run_evaluation(client, "Few-Shot Classification", FEW_SHOT_EXAMPLES)
