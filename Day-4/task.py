"""Day 4 - Tools, structured output and Google Sheets.

Pista House agent that looks things up (get_price, is_open) and saves orders (log_order).
Also shows with_structured_output on messy messages and an agent trace.

Setup:
    pip install langchain langchain-groq langchain-google-genai pydantic
    pip install gspread            (only if you use Google Sheets)
    Set ONE key (Windows: use `set` instead of `export`):
        export GOOGLE_API_KEY="your_gemini_key"   (free: aistudio.google.com/apikey)
        export GROQ_API_KEY="your_groq_key"       (used first if both are set)
Optional Google Sheets: share nothing publicly; create a service account, download its JSON key,
    export GOOGLE_SERVICE_ACCOUNT_FILE="path/to/key.json"
Without it, orders are saved to orders.csv next to this file.
"""
import csv
import os

try:  # optional: load keys from a local .env file (never commit it)
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass
from typing import Literal

from langchain.tools import tool
from pydantic import BaseModel, Field

def make_llm(temperature: float = 0.2, model_groq: str = "openai/gpt-oss-20b"):
    """Groq if GROQ_API_KEY is set, otherwise Google Gemini (GOOGLE_API_KEY or GEMINI_API_KEY)."""
    if os.environ.get("GROQ_API_KEY"):
        from langchain_groq import ChatGroq

        return ChatGroq(model=model_groq, temperature=temperature, max_retries=3)
    gemini_key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
    if gemini_key:
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model="gemini-flash-latest", temperature=temperature,
            max_retries=3, google_api_key=gemini_key,
        )
    raise SystemExit("Set GROQ_API_KEY or GOOGLE_API_KEY (Gemini) first.")


llm = make_llm(0.2)

HERE = os.path.dirname(os.path.abspath(__file__))


# ---------- The Orders "sheet" ----------
class LocalSheet:
    """Fallback when Google Sheets is not configured: appends rows to orders.csv."""

    def __init__(self, path: str):
        self.path = path

    def append_row(self, row: list) -> None:
        with open(self.path, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(row)


def open_orders_sheet():
    """Use Google Sheets if GOOGLE_SERVICE_ACCOUNT_FILE is set, else a local orders.csv."""
    header = ["name", "item", "qty", "date", "eggless", "total"]
    key_file = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE")
    if key_file:
        import gspread  # pip install gspread

        gc = gspread.service_account(filename=key_file)
        try:
            sh = gc.open("Pista House Orders")
        except gspread.SpreadsheetNotFound:
            sh = gc.create("Pista House Orders")
            sh.sheet1.append_row(header)
        print("Using Google Sheet:", sh.url)
        return sh.sheet1
    path = os.path.join(HERE, "orders.csv")
    if not os.path.exists(path):
        LocalSheet(path).append_row(header)
    print("Google Sheets not configured; saving orders to", path)
    return LocalSheet(path)


ws = open_orders_sheet()

# ---------- Data ----------
MENU = {"dry fruit cake": 500, "chocolate cake": 650, "osmania biscuits": 80,
        "haleem": 250, "double ka meetha": 180}
HOURS = {
    "monday": "9 am to 8 pm", "tuesday": "9 am to 8 pm", "wednesday": "9 am to 8 pm",
    "thursday": "9 am to 8 pm", "friday": "9 am to 8 pm", "saturday": "9 am to 8 pm",
    "sunday": "10 am to 6 pm",
}


# ---------- Pydantic record: fields + types + rules ----------
class Order(BaseModel):
    """An order taken from a customer's chat message."""
    name: str = Field(description="Customer's first name")
    item: Literal["dry fruit cake", "chocolate cake", "osmania biscuits", "haleem", "double ka meetha"] = Field(description="Menu item")
    qty: int = Field(description="How many", ge=1)
    date: str = Field(description="Pickup date as the customer said it")
    eggless: bool = Field(description="True if the customer asked for eggless (cakes only)")


# ---------- Tools ----------
@tool
def get_price(item: str, qty: int = 1) -> str:
    """Get the total price in rupees for a quantity of one menu item.

    Args:
        item: Menu item, e.g. "dry fruit cake", "haleem" or "osmania biscuits"
        qty: How many the customer wants
    """
    price = MENU.get(item.lower().strip())
    if price is None:
        return f"'{item}' is not on the menu. We have: {', '.join(MENU)}."
    return f"{qty} x {item} = Rs {price * qty}"


@tool
def is_open(day: str) -> str:
    """Check the shop's opening hours for a day of the week, e.g. "sunday"."""
    hours = HOURS.get(day.lower().strip())
    return f"Open {hours} on {day}." if hours else f"'{day}' is not a day of the week."


@tool
def log_order(name: str, item: str, qty: int, date: str, eggless: bool) -> str:
    """Save a confirmed order to the Orders sheet.
    Use only when the customer has given their name, item, quantity and pickup date."""
    try:
        order = Order(name=name, item=item.lower().strip(), qty=qty, date=date, eggless=eggless)
    except Exception as e:  # Pydantic rejects bad data before it reaches the sheet
        return f"Could not save the order: {e}. Ask the customer to correct it."
    total = MENU[order.item] * order.qty
    ws.append_row([order.name, order.item, order.qty, order.date,
                   "yes" if order.eggless else "no", total])
    return f"Saved: {order.qty} x {order.item} for {order.name} on {order.date}, Rs {total}."


# ---------- Structured output: messy message -> checked Order ----------
extractor = llm.with_structured_output(Order)

MESSY_MESSAGES = [
    "hi im ravi, need 2 choco cakes eggless for 24 dec pls",
    "Sravani here. one dry fruit cake on saturday",
    "6 packs of Osmania biscuits for kiran, pickup 3rd jan, eggless ok",
    "this is anil, two chocolate cakes tomorrow evening, with egg is fine",
    "Meena - 12 packs of Osmania biscuits on 14 feb, no eggs please",
]


def structured_demo():
    for msg in MESSY_MESSAGES:
        try:
            print(msg, "->", extractor.invoke(msg))
        except Exception as e:
            print(msg, "-> could not extract:", e)


# ---------- The agent ----------
from langchain.agents import create_agent  # noqa: E402

SYSTEM = """ROLE:   You are the friendly order assistant for Pista House.
FACTS:  Orders need 24 hours' notice. All our cakes have eggless versions.
RULES:  Always use get_price for prices and is_open for timings; never guess them.
        Before log_order, make sure you have name, item, quantity and pickup date; ask if missing.
        After saving, read the order back with the total.
FORMAT: Under 60 words, friendly, English, Telugu or Hindi matching the customer."""

agent = create_agent(model=llm, tools=[get_price, is_open, log_order], system_prompt=SYSTEM)

history: list = []


def chat(text: str) -> str:
    """Send one message; keep the whole run (tool calls included) as memory."""
    global history
    try:
        result = agent.invoke({"messages": history + [{"role": "user", "content": text}]})
        history = result["messages"]
        return history[-1].content
    except Exception as e:
        print("Agent error:", e)
        return "Sorry, I'm a little busy. Please try again in a minute."


def run_tests(path: str = os.path.join(HERE, "test.csv")) -> float:
    """Each row is a fresh conversation: PASS if must_include is in the answer."""
    global history
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    passed = 0
    for row in rows:
        history = []
        answer = chat(row["question"])
        ok = row["must_include"].lower() in answer.lower()
        passed += ok
        print("PASS" if ok else "FAIL", "|", row["question"], "->", answer[:80])
    history = []
    print(f"\n{passed}/{len(rows)} passed ({passed / len(rows):.0%})")
    return passed / len(rows)


if __name__ == "__main__":
    print("--- Structured output on 5 messy messages ---")
    structured_demo()
    print("\n--- Agent ---")
    print(chat("Are you open on Sunday? How much are 2 chocolate cakes?"))
    print(chat("I'm Ravi. Please book 2 eggless chocolate cakes for 24 Dec."))
    print("\n--- Trace: question -> tool calls -> tool results -> answers ---")
    for m in history:
        m.pretty_print()
    print("\n--- Customer tests (donut, missing date, 0 packs of Osmania biscuits) ---")
    run_tests()
