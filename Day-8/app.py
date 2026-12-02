"""Day 8 - app.py: run the Pista House team in the terminal (the owner approves here)."""
import logging
import os
import uuid

from langgraph.errors import GraphRecursionError
from langgraph.types import Command

HERE = os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                    handlers=[logging.FileHandler(os.path.join(HERE, "team.log"), encoding="utf-8"),
                              logging.StreamHandler()])
from team import graph  # noqa: E402  (after logging is set up)
from tools import BULK_LIMIT  # noqa: E402

RECURSION_LIMIT = 15   # the "fuse": stop runaway loops (Day-8 exercise: try 6)


def handle(msg: str, ask_owner=input) -> dict:
    """Run one request through the team; pause for the owner when an order needs approval."""
    config = {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": RECURSION_LIMIT}
    result = graph.invoke({"message": msg, "done": []}, config)
    if "__interrupt__" in result:
        o = result["__interrupt__"][0].value["order"]
        bulk = " (BULK ORDER)" if o["qty"] >= BULK_LIMIT else ""
        print(f"OWNER, approve{bulk}? {o['name']} · {o['qty']} x {o['item']} · {o['date']} · Rs {o['total']}")
        result = graph.invoke(Command(resume=ask_owner("yes / no: ")), config)
    return result


if __name__ == "__main__":
    print("Type a customer message, or start with 'Owner:' for owner requests. 'quit' to stop.")
    while True:
        msg = input("\n> ").strip()
        if msg.lower() == "quit":
            break
        if not msg:
            continue
        try:
            print("Bot:", handle(msg)["reply"])
        except GraphRecursionError:
            print("Bot: Sorry, that took longer than expected. The owner will reply personally.")
        except Exception:
            logging.getLogger("team").exception("error")
            print("Bot: Sorry, something went wrong. Please try again.")
