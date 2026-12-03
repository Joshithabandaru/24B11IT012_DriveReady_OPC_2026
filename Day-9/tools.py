"""Day 9 - tools.py: Day 8 toolbox + the Google Sheets and Gmail adapters.

Setup:
    pip install -r requirements.txt
    Keys, tokens and passwords live in .env (never commit it). See .env.example.
"""
import csv
import os

from dotenv import load_dotenv

load_dotenv()  # reads GROQ_API_KEY / GOOGLE_API_KEY from .env

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")          # orders.csv and the Chroma database live here
BULK_LIMIT = 10                            # this many items or more = bulk order


def make_llm(temperature: float = 0.2):
    """Groq (openai/gpt-oss-120b) if GROQ_API_KEY is set, otherwise Google Gemini."""
    if os.environ.get("GROQ_API_KEY"):
        from langchain_groq import ChatGroq

        return ChatGroq(model="openai/gpt-oss-120b", temperature=temperature, max_retries=3)
    gemini_key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
    if gemini_key:
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(model="gemini-flash-latest", temperature=temperature,
                                      max_retries=3, google_api_key=gemini_key)
    raise SystemExit("Set GROQ_API_KEY or GOOGLE_API_KEY in your .env file first.")


llm = make_llm()

MENU = {"dry fruit cake": 500, "chocolate cake": 650, "osmania biscuits": 80,
        "haleem": 250, "double ka meetha": 180}


def save_order_csv(order: dict, path: str = os.path.join(DATA, "orders.csv")) -> None:
    """Backup: append one approved order to the local orders file."""
    os.makedirs(DATA, exist_ok=True)
    is_new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["name", "item", "qty", "date", "eggless", "total"])
        if is_new:
            writer.writeheader()
        writer.writerow(order)


# ---------- Day 4-5 tools ----------
import chromadb
from langchain.tools import tool

HOURS = {"monday": "9 am to 8 pm", "tuesday": "9 am to 8 pm", "wednesday": "9 am to 8 pm",
         "thursday": "9 am to 8 pm", "friday": "9 am to 8 pm", "saturday": "9 am to 8 pm",
         "sunday": "10 am to 6 pm"}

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

client = chromadb.PersistentClient(path=os.path.join(DATA, "chroma"))   # saved on disk this time
faq = client.get_or_create_collection(name="pista_house_faq")
faq.upsert(ids=list(FAQS.keys()), documents=list(FAQS.values()))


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
def search_faq(question: str) -> str:
    """Search Pista House's policies and FAQs: delivery, payment, cancellation,
    photo cakes, allergens, storage, haleem, bulk orders, candles and messages on cakes.
    Use for any question about rules or policies, not for prices or opening hours."""
    results = faq.query(query_texts=[question], n_results=3)
    return "\n".join(results["documents"][0])


# ---------- Day 9 adapters: Google Sheets (records) and Gmail (invoice copy) ----------
import logging
import smtplib
from email.message import EmailMessage

log = logging.getLogger("team")
_sheet = None


def get_sheet():
    """Connect to the Google Sheet the first time it is needed (not at import), so the
    team still starts, and falls back to the CSV, when credentials or the Sheet are missing."""
    global _sheet
    if _sheet is None:
        import gspread

        gc = gspread.service_account(filename=os.path.join(HERE, "credentials.json"))
        _sheet = gc.open_by_key(os.environ["SHEET_ID"]).sheet1
    return _sheet


def save_order(order: dict) -> None:
    """Save an approved order to the Google Sheet; on ANY failure keep it in data/orders.csv."""
    row = [order["name"], order["item"], order["qty"], order["date"], order["eggless"], order["total"]]
    try:
        get_sheet().append_row(row)
        log.info("sheets: row added for %s", order["name"])
    except Exception:
        log.exception("Sheets failed; saved to CSV instead")
        save_order_csv(order)


def send_email(to: str, subject: str, body: str) -> None:
    """Send an email through Gmail (App Password). Never raises: the order is already saved."""
    sender = os.environ.get("GMAIL_ADDRESS")
    password = os.environ.get("GMAIL_APP_PASSWORD")
    if not (sender and password and to):
        log.warning("gmail: skipped (GMAIL_ADDRESS, GMAIL_APP_PASSWORD or the recipient is not set)")
        return
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = sender, to, subject
    msg.set_content(body)
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as server:
            server.login(sender, password)
            server.send_message(msg)
        log.info("gmail: sent '%s'", subject)
    except Exception:
        log.exception("Email failed")       # the order is already saved; don't stop the team
