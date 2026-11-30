"""Day 6 - Workflows, planning and LangGraph.

Sweet Crumbs router as a LangGraph workflow:
    START -> classify -> (order | faq | other) -> END
A classifier sorts each message once; then a focused agent (or a fixed reply) handles it.

Setup:
    pip install langchain langchain-groq langchain-google-genai langgraph chromadb pydantic
    Set ONE key (Windows: use `set` instead of `export`):
        export GOOGLE_API_KEY="your_gemini_key"   (free: aistudio.google.com/apikey)
        export GROQ_API_KEY="your_groq_key"       (used first if both are set)
Optional Google Sheets: see Day-4 (GOOGLE_SERVICE_ACCOUNT_FILE); else orders.csv is used.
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
            sh = gc.open("Sweet Crumbs Orders")
        except gspread.SpreadsheetNotFound:
            sh = gc.create("Sweet Crumbs Orders")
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
MENU = {"plum cake": 500, "chocolate cake": 650, "cupcake": 80}
HOURS = {
    "monday": "9 am to 8 pm", "tuesday": "9 am to 8 pm", "wednesday": "9 am to 8 pm",
    "thursday": "9 am to 8 pm", "friday": "9 am to 8 pm", "saturday": "9 am to 8 pm",
    "sunday": "10 am to 6 pm",
}


# ---------- Pydantic record: fields + types + rules ----------
class Order(BaseModel):
    """A cake order taken from a customer's chat message."""
    name: str = Field(description="Customer's first name")
    item: Literal["plum cake", "chocolate cake", "cupcake"] = Field(description="Menu item")
    qty: int = Field(description="How many", ge=1)
    date: str = Field(description="Pickup date as the customer said it")
    eggless: bool = Field(description="True if the customer asked for eggless")


# ---------- Tools ----------
@tool
def get_price(item: str, qty: int = 1) -> str:
    """Get the total price in rupees for a quantity of one menu item.

    Args:
        item: Menu item, e.g. "plum cake", "chocolate cake" or "cupcake"
        qty: How many the customer wants
    """
    price = MENU.get(item.lower().strip())
    if price is None:
        return f"'{item}' is not on the menu. We have: {', '.join(MENU)}."
    return f"{qty} x {item} = Rs {price * qty}"


@tool
def is_open(day: str) -> str:
    """Check the bakery's opening hours for a day of the week, e.g. "sunday"."""
    hours = HOURS.get(day.lower().strip())
    return f"Open {hours} on {day}." if hours else f"'{day}' is not a day of the week."


@tool
def log_order(name: str, item: str, qty: int, date: str, eggless: bool) -> str:
    """Save a confirmed cake order to the Orders sheet.
    Use only when the customer has given their name, item, quantity and pickup date."""
    try:
        order = Order(name=name, item=item.lower().strip(), qty=qty, date=date, eggless=eggless)
    except Exception as e:  # Pydantic rejects bad data before it reaches the sheet
        return f"Could not save the order: {e}. Ask the customer to correct it."
    total = MENU[order.item] * order.qty
    ws.append_row([order.name, order.item, order.qty, order.date,
                   "yes" if order.eggless else "no", total])
    return f"Saved: {order.qty} x {order.item} for {order.name} on {order.date}, Rs {total}."


# ---------- Knowledge: one fact per chunk in ChromaDB ----------
import chromadb  # noqa: E402

FAQS = {
    "delivery":     "We deliver within 5 km of the bakery. Delivery is Rs 50, free for orders above Rs 1,000.",
    "payment":      "We accept UPI and cash. Orders above Rs 1,000 need a 50% advance by UPI.",
    "cancellation": "Cancellation is free up to 12 hours before pickup. After that, the advance is not refunded.",
    "photo_cake":   "Photo cakes and custom designs need 48 hours' notice.",
    "notice":       "Regular orders need 24 hours' notice.",
    "eggless":      "All our cakes have eggless versions at the same price.",
    "allergens":    "Plum cake contains nuts and dried fruit. Cupcakes and chocolate cake are nut-free.",
    "storage":      "Keep cakes in the fridge and eat them within 3 days.",
    "message":      "A message on the cake is free, up to 20 letters.",
    "candles":      "Candles are free with every cake.",
    "discounts":    "Bulk-order discounts need the owner's approval.",
    "pickup":       "Pickup is during opening hours: Monday to Saturday 9 am to 8 pm, Sunday 10 am to 6 pm.",
}

chroma = chromadb.Client()  # in-memory database
faq = chroma.get_or_create_collection(name="sweet_crumbs_faq")
faq.upsert(ids=list(FAQS.keys()), documents=list(FAQS.values()))  # add or update


@tool
def search_faq(question: str) -> str:
    """Search Sweet Crumbs' policies and FAQs: delivery, payment, cancellation,
    photo cakes, allergens, storage, candles and messages on cakes.
    Use for any question about rules or policies, not for prices or opening hours."""
    results = faq.query(query_texts=[question], n_results=3)
    return "\n".join(results["documents"][0])


# ---------- State: one shared dict; nodes return only what they change ----------
from typing_extensions import TypedDict  # noqa: E402

from langchain.agents import create_agent  # noqa: E402
from langgraph.graph import END, START, StateGraph  # noqa: E402


class BakeryState(TypedDict):
    message: str  # what the customer wrote
    intent: str   # filled in by the classify step
    reply: str    # filled in by whichever path handles it


# ---------- Classifier: structured output with fixed intents ----------
class Intent(BaseModel):
    intent: Literal["order", "faq", "other"] = Field(
        description="order = wants to buy or book cakes; faq = asks about prices, timings or "
                    "policies, or only asks whether something is possible; "
                    "other = greetings or anything unrelated to the bakery")


classifier = llm.with_structured_output(Intent)

# ---------- Two focused agents ----------
FAQ_PROMPT = """You answer questions for Sweet Crumbs Home Bakery.
Use get_price for prices, is_open for timings and search_faq for policies. Never guess.
If the answer isn't found, say "I'll check with the owner." Under 50 words."""

ORDER_PROMPT = """You take cake orders for Sweet Crumbs Home Bakery.
Use get_price for totals. Before log_order, make sure you have name, item, quantity and
pickup date; ask for anything missing. After saving, read the order back. Under 60 words."""

faq_agent = create_agent(model=llm, tools=[search_faq, get_price, is_open], system_prompt=FAQ_PROMPT)
order_agent = create_agent(model=llm, tools=[get_price, log_order], system_prompt=ORDER_PROMPT)


# ---------- Nodes ----------
def classify(state: BakeryState) -> dict:
    return {"intent": classifier.invoke(state["message"]).intent}


def ask_agent(agent, message: str) -> str:
    result = agent.invoke({"messages": [{"role": "user", "content": message}]})
    return result["messages"][-1].content


def answer_faq(state: BakeryState) -> dict:
    return {"reply": ask_agent(faq_agent, state["message"])}


def take_order(state: BakeryState) -> dict:
    return {"reply": ask_agent(order_agent, state["message"])}


def other(state: BakeryState) -> dict:
    return {"reply": "Hello from Sweet Crumbs! I can help with cakes, prices, orders and our policies."}


def route(state: BakeryState) -> str:
    """Conditional edge: the function picks the next node."""
    return state["intent"]


# ---------- Edges and compile ----------
builder = StateGraph(BakeryState)
builder.add_node("classify", classify)
builder.add_node("faq", answer_faq)
builder.add_node("order", take_order)
builder.add_node("other", other)
builder.add_edge(START, "classify")
builder.add_conditional_edges("classify", route, {"order": "order", "faq": "faq", "other": "other"})
builder.add_edge("faq", END)
builder.add_edge("order", END)
builder.add_edge("other", END)
graph = builder.compile()  # compile before running


def show_graph() -> None:
    """Print the graph as Mermaid text (works offline) and try to save a PNG (needs internet)."""
    print(graph.get_graph().draw_mermaid())
    try:
        png = graph.get_graph().draw_mermaid_png()
        path = os.path.join(HERE, "graph.png")
        with open(path, "wb") as f:
            f.write(png)
        print("Saved", path)
    except Exception:
        print("(PNG not saved: draw_mermaid_png needs internet. Paste the Mermaid text into mermaid.live.)")


def run(message: str) -> None:
    """Send one message through the graph and print one update per step."""
    print("\nCustomer:", message)
    for step in graph.stream({"message": message}, stream_mode="updates"):
        print("  ", step)


def run_route_tests(path: str = os.path.join(HERE, "test.csv")) -> float:
    """Check only the classifier: does each message go down the expected branch?"""
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    passed = 0
    for row in rows:
        got = classifier.invoke(row["message"]).intent
        ok = got == row["expected_intent"]
        passed += ok
        print("PASS" if ok else "FAIL", f"| {row['message']!r}: expected {row['expected_intent']}, got {got}")
    print(f"\n{passed}/{len(rows)} routed correctly ({passed / len(rows):.0%})")
    return passed / len(rows)


if __name__ == "__main__":
    show_graph()
    for msg in [
        "Do you deliver to my area?",
        "I'm Ravi, book 2 eggless plum cakes for 24 Dec",
        "Good morning!",
        "Is the plum cake nut-free?",
    ]:
        run(msg)
    print("\n--- Hard-to-sort messages: routing tests ---")
    run_route_tests()
