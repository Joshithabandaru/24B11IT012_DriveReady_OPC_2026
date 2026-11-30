"""Day 2 - Prompts, memory and the Python agents need.

Builds the Pista House chatbot: structured system prompt, menu dict, a documented
function, hand-made memory with trimming, error handling, few-shot intent
classification and JSON order extraction.

Setup:
    pip install openai
    Set ONE key (Windows: use `set` instead of `export`):
        export GOOGLE_API_KEY="your_gemini_key"   (free: aistudio.google.com/apikey)
        export GROQ_API_KEY="your_groq_key"       (used first if both are set)
"""
import functools
import json
import os

try:  # optional: load keys from a local .env file (never commit it)
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

from openai import APIConnectionError, OpenAI, RateLimitError


def make_client():
    """Groq if GROQ_API_KEY is set, otherwise Google Gemini (GOOGLE_API_KEY or GEMINI_API_KEY)."""
    if os.environ.get("GROQ_API_KEY"):
        return (OpenAI(api_key=os.environ["GROQ_API_KEY"], base_url="https://api.groq.com/openai/v1"),
                "openai/gpt-oss-20b")
    key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
    if key:
        return (OpenAI(api_key=key, base_url="https://generativelanguage.googleapis.com/v1beta/openai/"),
                "gemini-flash-latest")
    raise SystemExit("Set GROQ_API_KEY or GOOGLE_API_KEY (Gemini) first.")


client, MODEL = make_client()

MAX_TURNS = 8  # keep only the most recent messages (plus the system prompt)

# Dict: the menu (key -> value)
MENU = {"dry fruit cake": 500, "chocolate cake": 650, "osmania biscuits": 80,
        "haleem": 250, "double ka meetha": 180}

SYSTEM = f"""ROLE:   You are the friendly assistant for Pista House.
FACTS:  Menu with prices in rupees: {json.dumps(MENU)}
        Orders need 24 hours' notice. All our cakes have eggless versions.
RULES:  Never promise a delivery time. If it isn't in FACTS, say "I'll check with the owner."
        Remember the customer's name and order during the chat.
FORMAT: Under 50 words, friendly, English, Telugu or Hindi matching the customer."""


# Decorator: logs every call to the wrapped function
def log_call(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        result = func(*args, **kwargs)
        print(f"   [log] {func.__name__}{args} -> {result!r}")
        return result
    return wrapper


@log_call
def get_price(item: str, qty: int = 1) -> int:
    """Return the total price in rupees for qty of an item on the menu."""
    return MENU[item.lower().strip()] * qty


# Memory by hand: append, send all (trimmed), store the reply
history = [{"role": "system", "content": SYSTEM}]


def chat(user_text: str) -> str:
    history.append({"role": "user", "content": user_text})
    recent = [history[0]] + history[1:][-MAX_TURNS:]
    try:
        response = client.chat.completions.create(model=MODEL, messages=recent, temperature=0.3)
        reply = response.choices[0].message.content
    except RateLimitError:
        reply = "We're a little busy. Please try again in a minute."
    except APIConnectionError:
        reply = "I can't reach the server right now. Please try again shortly."
    history.append({"role": "assistant", "content": reply})
    return reply


def extract_order(text: str) -> dict | None:
    """Ask the model for an order as JSON, then json.loads it safely."""
    prompt = (
        "Return ONLY JSON with keys name, item, qty, date, eggless (true/false). "
        f"Order message: {text}"
    )
    response = client.chat.completions.create(
        model=MODEL,
        temperature=0,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = response.choices[0].message.content.strip()
    raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        print("Model did not return valid JSON:", raw)
        return None


# Few-shot prompting: show the model labelled examples, then the real message
INTENTS = {"order", "faq", "complaint", "other"}
FEW_SHOT = [
    ("2 plates of haleem for tomorrow, I'm Ravi", "order"),
    ("Do you deliver to Kukatpally?", "faq"),
    ("My cake arrived broken and late", "complaint"),
    ("Good morning!", "other"),
    ("naaku 3 osmania biscuits packs kavali", "order"),
    ("Can I pay by UPI?", "faq"),
]


def classify_intent(text: str) -> str:
    """Label a customer message as order, faq, complaint or other using few-shot examples."""
    messages = [{"role": "system",
                 "content": "Classify the Pista House customer message. Reply with ONE word: "
                            "order, faq, complaint or other."}]
    for example, label in FEW_SHOT:
        messages.append({"role": "user", "content": example})
        messages.append({"role": "assistant", "content": label})
    messages.append({"role": "user", "content": text})
    try:
        response = client.chat.completions.create(model=MODEL, temperature=0, messages=messages)
        label = response.choices[0].message.content.strip().lower().strip(".")
    except (RateLimitError, APIConnectionError):
        return "other"
    return label if label in INTENTS else "other"


def demo():
    print("get_price demo:", get_price("osmania biscuits", 6))  # 480
    try:
        get_price("donut")
    except KeyError:
        print("donut is not on the menu")  # error handling with try/except
    for sample in ["Is double ka meetha nut-free?", "The haleem was cold!", "I want 2 chocolate cakes on 24 Dec"]:
        print("intent:", sample, "->", classify_intent(sample))
    print("order JSON:", extract_order("Hi, I'm Ravi, 2 eggless dry fruit cakes for 30 Nov"))


if __name__ == "__main__":
    demo()
    print("\nChat with Pista House (type bye to quit)")
    while True:
        text = input("You: ")
        if text.lower().strip() in ("bye", "exit", "quit"):
            print("Bot: Thank you for visiting Pista House!")
            break
        print("Bot:", chat(text))
