"""Day 9 - agents.py: the Day 8 team. Only Operations changed: it also emails the invoice."""
import logging
import os
from typing import Literal, Optional

from langchain.agents import create_agent
from langgraph.types import interrupt
from pydantic import BaseModel, Field

from tools import MENU, get_price, is_open, llm, save_order, search_faq, send_email

log = logging.getLogger("team")


class Order(BaseModel):
    name: str = Field(description="Customer's first name")
    item: Literal["dry fruit cake", "chocolate cake", "osmania biscuits", "haleem", "double ka meetha"] = Field(
        description="Menu item")
    qty: int = Field(description="How many", ge=1)
    date: str = Field(description="Pickup date as the customer said it")
    eggless: bool = Field(description="True if the customer asked for eggless (cakes only)")


class OrderCheck(BaseModel):
    complete: bool = Field(description="True only if name, item, quantity and pickup date are ALL given")
    order: Optional[Order] = Field(default=None, description="Fill only when complete is true")


# ---------- Role 1: Sales & Support (writes: reply, order) ----------
SALES_PROMPT = """You are Sales & Support for Pista House (bakery and sweets).
Use get_price, is_open and search_faq; never guess. If the customer wants to order,
make sure you have name, item, quantity, pickup date and eggless (cakes only); ask for anything missing.
Never promise delivery times and never save orders yourself.
When an order is complete, tell them the total and that the owner will confirm it. Under 60 words."""

sales_agent = create_agent(model=llm, tools=[get_price, is_open, search_faq], system_prompt=SALES_PROMPT)
checker = llm.with_structured_output(OrderCheck)


def sales(state: dict) -> dict:
    result = sales_agent.invoke({"messages": [{"role": "user", "content": state["message"]}]})
    update = {"reply": result["messages"][-1].content, "done": state.get("done", []) + ["sales"]}
    check = checker.invoke(state["message"])
    if check.complete and check.order:
        o = check.order.model_dump()
        o["total"] = MENU[o["item"]] * o["qty"]
        update["order"] = o
    log.info("sales: order=%s", update.get("order"))
    return update


# ---------- Role 2: Marketing (writes: post, reply) - drafts only, never posts ----------
def marketing(state: dict) -> dict:
    post = llm.invoke([
        ("system", "You write short, warm Instagram posts for Pista House (bakery and sweets). "
                   "Under 40 words. Never invent prices or offers the owner didn't give."),
        ("human", state["message"])]).content
    log.info("marketing: draft post written")
    return {"post": post, "reply": "Draft post for you to review:\n" + post,
            "done": state.get("done", []) + ["marketing"]}


# ---------- Approval step: a human says yes or no (writes: approved) ----------
def owner_approval(state: dict) -> dict:
    decision = interrupt({"question": "Approve this order?", "order": state["order"]})
    approved = str(decision).strip().lower() in ("yes", "y")
    log.info("owner_approval: approved=%s", approved)
    return {"approved": approved}


# ---------- Role 3: Operations (writes: invoice, reply) - only runs after approval ----------
def operations(state: dict) -> dict:
    o = state["order"]
    save_order(o)
    invoice = (f"INVOICE · Pista House\n{o['name']} · {o['qty']} x {o['item']}"
               f"{' (eggless)' if o['eggless'] else ''} · pickup {o['date']}\nTotal: Rs {o['total']}")
    send_email(os.environ.get("OWNER_EMAIL", ""), f"Invoice: {o['name']} · Rs {o['total']}", invoice)   # new
    log.info("operations: saved and invoiced Rs %s", o["total"])   # no secrets in logs
    return {"invoice": invoice, "reply": f"Confirmed, {o['name']}!\n{invoice}",
            "done": state.get("done", []) + ["operations"]}


def decline(state: dict) -> dict:
    log.info("decline: owner said no")
    return {"reply": "Sorry, we can't confirm this order right now. The owner will contact you shortly."}
