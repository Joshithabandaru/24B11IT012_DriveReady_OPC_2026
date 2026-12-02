"""Day 7 - VS Code, hand-offs and owner approval.

Pista House as two parts with the owner's approval in between:
    START -> sales -> owner_approval (interrupt) --yes--> operations -> END
                                                  --no---> decline    -> END
Nothing is saved until the owner says yes: there is no path to save_order except through approval.

Run:
    python task.py            # interactive: you play the customer and the owner
    python task.py --checks   # automatic yes / no / donut checks, with row counts

Setup (VS Code terminal, inside the repo folder, with .venv active):
    pip install langchain langchain-groq langchain-google-genai langgraph pydantic python-dotenv
    Put ONE key in a .env file: GOOGLE_API_KEY=...  (or GROQ_API_KEY=..., which is used first)
"""
import csv
import os
import sys
import uuid
from typing import Literal

try:  # load keys from a local .env file (never commit it)
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field
from typing_extensions import TypedDict

HERE = os.path.dirname(os.path.abspath(__file__))
ORDERS_PATH = os.path.join(HERE, "data", "orders.csv")


# ---------- tools: model, menu, saving ----------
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
    raise SystemExit("Set GROQ_API_KEY or GOOGLE_API_KEY (Gemini) in your .env file first.")


MENU = {"dry fruit cake": 500, "chocolate cake": 650, "osmania biscuits": 80,
        "haleem": 250, "double ka meetha": 180}
FIELDS = ["name", "item", "qty", "date", "eggless", "total"]


def save_order(order: dict, path: str = ORDERS_PATH) -> None:
    """Append one approved order to the orders file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    is_new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if is_new:
            writer.writeheader()
        writer.writerow(order)


def count_orders(path: str = ORDERS_PATH) -> int:
    if not os.path.exists(path):
        return 0
    with open(path, newline="", encoding="utf-8") as f:
        return max(sum(1 for _ in f) - 1, 0)  # minus the header row


# ---------- the hand-off: a checked, fixed shape ----------
class Order(BaseModel):
    """An order taken from a customer's message."""
    name: str = Field(description="Customer's first name")
    item: Literal["dry fruit cake", "chocolate cake", "osmania biscuits", "haleem", "double ka meetha"] = Field(
        description="Menu item")
    qty: int = Field(description="How many", ge=1)
    date: str = Field(description="Pickup date as the customer said it")
    eggless: bool = Field(description="True if the customer asked for eggless (cakes only)")


class ShopState(TypedDict, total=False):
    message: str
    order: dict
    approved: bool
    reply: str


# ---------- nodes ----------
def sales(state: ShopState) -> dict:
    """Sales & Support: prepare a checked draft order (Pydantic rejects bad data here)."""
    order = get_extractor().invoke(state["message"])
    return {"order": {**order.model_dump(), "total": MENU[order.item] * order.qty}}


def owner_approval(state: ShopState) -> dict:
    """Pause and ask the owner. Keep code BEFORE interrupt() safe to repeat: on resume this
    node runs again from its first line, so never save or send anything above it."""
    decision = interrupt({"question": "Approve this order?", "order": state["order"]})
    return {"approved": str(decision).strip().lower() in ("yes", "y")}


def operations(state: ShopState) -> dict:
    """Operations: save only after a yes."""
    o = state["order"]
    save_order(o)
    return {"reply": f"Confirmed, {o['name']}! {o['qty']} x {o['item']} for {o['date']}, Rs {o['total']}."}


def decline(state: ShopState) -> dict:
    return {"reply": "Sorry, we can't confirm this order right now. The owner will contact you shortly."}


def after_approval(state: ShopState) -> str:
    return "operations" if state["approved"] else "decline"


_extractor = None


def get_extractor():
    """Build the model lazily so importing this file never needs an API key."""
    global _extractor
    if _extractor is None:
        _extractor = make_llm().with_structured_output(Order)
    return _extractor


builder = StateGraph(ShopState)
builder.add_node("sales", sales)
builder.add_node("owner_approval", owner_approval)
builder.add_node("operations", operations)
builder.add_node("decline", decline)
builder.add_edge(START, "sales")
builder.add_edge("sales", "owner_approval")
builder.add_conditional_edges("owner_approval", after_approval,
                              {"operations": "operations", "decline": "decline"})
builder.add_edge("operations", END)
builder.add_edge("decline", END)
graph = builder.compile(checkpointer=InMemorySaver())  # checkpointer is required for interrupt()


# ---------- running it ----------
def describe(order: dict) -> str:
    return (f"{order['name']} · {order['qty']} x {order['item']} · {order['date']} · "
            f"eggless={order['eggless']} · Rs {order['total']}")


def handle(message: str, ask_owner) -> str:
    """One customer message -> graph -> (owner decision) -> reply. One thread per order."""
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    try:
        result = graph.invoke({"message": message}, config)
        if "__interrupt__" in result:
            order = result["__interrupt__"][0].value["order"]
            answer = ask_owner(order)
            result = graph.invoke(Command(resume=answer), config)
        return result["reply"]
    except Exception as e:
        print("   (error:", e, ")")
        return "Sorry, I couldn't read that order. Please send name, item, quantity and date."


def run_checks() -> None:
    """The lesson's 'Test it like the owner': yes saves, no does not, a donut is stopped early."""
    def owner(answer):
        def ask(order):
            print("   OWNER, approve?", describe(order), "->", answer)
            return answer
        return ask

    def never_asked(order):
        raise AssertionError("The owner should not be asked about an invalid order")

    cases = [
        ("I'm Ravi, 2 eggless dry fruit cakes for 24 Dec", owner("yes"), +1, "approved order is saved"),
        ("I'm Sravani, 1 chocolate cake for 25 Dec", owner("no"), 0, "rejected order is NOT saved"),
        ("3 donuts for Friday", never_asked, 0, "invalid item stopped before the owner is asked"),
    ]
    passed = 0
    for message, ask_owner, expected_change, label in cases:
        before = count_orders()
        print("\nCustomer:", message)
        print("Bot:", handle(message, ask_owner))
        change = count_orders() - before
        ok = change == expected_change
        passed += ok
        print(("PASS" if ok else "FAIL"), f"| {label} (rows {before} -> {before + change})")
    print(f"\n{passed}/{len(cases)} checks passed")


def main() -> None:
    while True:
        message = input("\nCustomer (or 'quit'): ").strip()
        if message.lower() == "quit":
            break
        reply = handle(message, lambda order: input(f"OWNER, approve? {describe(order)}\nyes / no: "))
        print("Bot:", reply)


if __name__ == "__main__":
    run_checks() if "--checks" in sys.argv else main()
