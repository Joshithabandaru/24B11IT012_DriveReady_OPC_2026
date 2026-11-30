"""Day 6 - Workflows, planning and LangGraph.

Pista House router as a LangGraph workflow:
    START -> classify -> (greeting | order -> review_order | faq | complaint | other) -> END
Greetings are caught by a free shortcut (no LLM call); otherwise a classifier sorts each message
once and a focused agent (or a fixed reply) handles it. Complaints are saved for the owner and
big orders are flagged by review_order.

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


BULK_LIMIT = 10          # this many items or more = bulk order, owner must review
LAST_ORDER: dict = {}    # filled by log_order so review_order can check the saved order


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
    LAST_ORDER.clear()
    LAST_ORDER.update(name=order.name, item=order.item, qty=order.qty, total=total)
    return f"Saved: {order.qty} x {order.item} for {order.name} on {order.date}, Rs {total}."


# ---------- Knowledge: one fact per chunk in ChromaDB ----------
import chromadb  # noqa: E402

FAQS = {
    "delivery":     "We deliver within 5 km of our nearest outlet. Delivery is Rs 50, free for orders above Rs 1,000.",
    "payment":      "We accept UPI and cash. Orders above Rs 1,000 need a 50% advance by UPI.",
    "cancellation": "Cancellation is free up to 12 hours before pickup. After that, the advance is not refunded.",
    "photo_cake":   "Photo cakes and custom designs need 48 hours' notice.",
    "notice":       "Regular orders need 24 hours' notice.",
    "eggless":      "All our cakes have eggless versions at the same price.",
    "allergens":    "Dry fruit cake and double ka meetha contain nuts. Chocolate cake and Osmania biscuits are nut-free.",
    "storage":      "Keep cakes in the fridge and eat them within 3 days.",
    "message":      "A message on the cake is free, up to 20 letters.",
    "candles":      "Candles are free with every cake.",
    "discounts":    "Bulk-order discounts need the owner's approval.",
    "haleem":       "Haleem is made fresh daily in season. Bulk haleem orders need 24 hours' notice.",
    "complaints":   "For a wrong or late order, share your name and order details; the owner replies within 24 hours.",
    "bulk":         "Orders of 10 or more items are bulk orders and are confirmed by the owner.",
    "gift_box":     "Sweets and dry fruit cakes can be gift-boxed for Rs 50.",
    "pickup":       "Pickup is during opening hours: Monday to Saturday 9 am to 8 pm, Sunday 10 am to 6 pm.",
}

chroma = chromadb.Client()  # in-memory database
faq = chroma.get_or_create_collection(name="pista_house_faq")
faq.upsert(ids=list(FAQS.keys()), documents=list(FAQS.values()))  # add or update


@tool
def search_faq(question: str) -> str:
    """Search Pista House's policies and FAQs: delivery, payment, cancellation,
    photo cakes, allergens, storage, candles and messages on cakes.
    Use for any question about rules or policies, not for prices or opening hours."""
    results = faq.query(query_texts=[question], n_results=3)
    return "\n".join(results["documents"][0])


# ---------- State: one shared dict; nodes return only what they change ----------
from typing_extensions import TypedDict  # noqa: E402

from langchain.agents import create_agent  # noqa: E402
from langgraph.graph import END, START, StateGraph  # noqa: E402


class ShopState(TypedDict):
    message: str  # what the customer wrote
    intent: str   # filled in by the classify step
    reply: str    # filled in by whichever path handles it
    flag: str     # set by review_order when the owner must look at the order


# ---------- Classifier: structured output with fixed intents ----------
class Intent(BaseModel):
    intent: Literal["order", "faq", "complaint", "other"] = Field(
        description="order = wants to buy or book items; faq = asks about prices, timings or "
                    "policies, or only asks whether something is possible; "
                    "complaint = unhappy about a past order (late, wrong, cold, broken); "
                    "other = anything unrelated to the shop")


classifier = llm.with_structured_output(Intent)

# ---------- Two focused agents ----------
FAQ_PROMPT = """You answer questions for Pista House.
Use get_price for prices, is_open for timings and search_faq for policies. Never guess.
If the answer isn't found, say "I'll check with the owner." Under 50 words."""

ORDER_PROMPT = """You take orders for Pista House.
Use get_price for totals. Before log_order, make sure you have name, item, quantity and
pickup date; ask for anything missing. After saving, read the order back. Under 60 words."""

faq_agent = create_agent(model=llm, tools=[search_faq, get_price, is_open], system_prompt=FAQ_PROMPT)
order_agent = create_agent(model=llm, tools=[get_price, log_order], system_prompt=ORDER_PROMPT)


# ---------- Nodes ----------
GREETINGS = {"hi", "hello", "hey", "good morning", "good afternoon", "good evening",
             "namaste", "namaskaram", "salam", "assalamualaikum"}


def shortcut_intent(message: str) -> str | None:
    """Zero-cost shortcut: plain greetings never need the LLM."""
    cleaned = message.lower().strip(" !.?,")
    return "greeting" if cleaned in GREETINGS else None


def classify_message(message: str) -> str:
    return shortcut_intent(message) or classifier.invoke(message).intent


def classify(state: ShopState) -> dict:
    return {"intent": classify_message(state["message"])}


def ask_agent(agent, message: str) -> str:
    result = agent.invoke({"messages": [{"role": "user", "content": message}]})
    return result["messages"][-1].content


def answer_faq(state: ShopState) -> dict:
    return {"reply": ask_agent(faq_agent, state["message"])}


def take_order(state: ShopState) -> dict:
    return {"reply": ask_agent(order_agent, state["message"])}


def other(state: ShopState) -> dict:
    return {"reply": "Hello from Pista House! I can help with cakes, sweets, haleem, prices, orders and our policies."}


def greeting(state: ShopState) -> dict:
    return {"reply": "Hello! Welcome to Pista House. How can I help you today?"}


def handle_complaint(state: ShopState) -> dict:
    """Save the complaint for the owner and reply politely (no LLM needed)."""
    path = os.path.join(HERE, "complaints.csv")
    new_file = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(["message"])
        writer.writerow([state["message"]])
    return {"reply": "I'm sorry about that. I've passed your complaint to the owner, "
                     "who will reply within 24 hours. Please share your name and order details."}


def review_order(state: ShopState) -> dict:
    """After an order is saved, flag bulk orders so the owner can approve them."""
    if LAST_ORDER and LAST_ORDER.get("qty", 0) >= BULK_LIMIT:
        note = (f"Bulk order ({LAST_ORDER['qty']} x {LAST_ORDER['item']}, Rs {LAST_ORDER['total']}): "
                "the owner will confirm it.")
        LAST_ORDER.clear()
        return {"flag": "owner_review", "reply": state["reply"] + "\n" + note}
    LAST_ORDER.clear()
    return {"flag": "ok"}


def route(state: ShopState) -> str:
    """Conditional edge: the function picks the next node."""
    return state["intent"]


# ---------- Edges and compile ----------
builder = StateGraph(ShopState)
builder.add_node("classify", classify)
builder.add_node("faq", answer_faq)
builder.add_node("order", take_order)
builder.add_node("other", other)
builder.add_node("greeting", greeting)
builder.add_node("complaint", handle_complaint)
builder.add_node("review_order", review_order)
builder.add_edge(START, "classify")
builder.add_conditional_edges("classify", route, {
    "order": "order", "faq": "faq", "complaint": "complaint",
    "greeting": "greeting", "other": "other"})
builder.add_edge("faq", END)
builder.add_edge("order", "review_order")
builder.add_edge("review_order", END)
builder.add_edge("complaint", END)
builder.add_edge("greeting", END)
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
        got = classify_message(row["message"])
        ok = got == row["expected_intent"]
        passed += ok
        print("PASS" if ok else "FAIL", f"| {row['message']!r}: expected {row['expected_intent']}, got {got}")
    print(f"\n{passed}/{len(rows)} routed correctly ({passed / len(rows):.0%})")
    return passed / len(rows)


if __name__ == "__main__":
    show_graph()
    for msg in [
        "Do you deliver to my area?",
        "I'm Ravi, book 2 eggless dry fruit cakes for 24 Dec",
        "Good morning!",
        "Is the dry fruit cake nut-free?",
        "My haleem was cold and the order was late",
        "I'm Ravi, book 12 packs of Osmania biscuits for 24 Dec",
    ]:
        run(msg)
    print("\n--- Hard-to-sort messages: routing tests ---")
    run_route_tests()
