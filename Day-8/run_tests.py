"""Day 8 sign-off: the five tests from the tutorial, run automatically (uses your real LLM key).

    python run_tests.py
The owner's answer is given by the script (yes / no), so no typing is needed.
"""
import csv
import os

from app import HERE, handle

ORDERS = os.path.join(HERE, "data", "orders.csv")
LOG = os.path.join(HERE, "team.log")


def rows() -> int:
    if not os.path.exists(ORDERS):
        return 0
    with open(ORDERS, newline="", encoding="utf-8") as f:
        return max(sum(1 for _ in csv.reader(f)) - 1, 0)   # minus header


def run(msg: str, owner_says: str = "yes"):
    asked = {"flag": False}

    def ask(_prompt):
        asked["flag"] = True
        return owner_says

    return handle(msg, ask_owner=ask)["reply"], asked["flag"]


results = []

reply, asked = run("Do you deliver?")
results.append(("1. FAQ answered, no approval asked", not asked and "5 km" in reply))

before = rows()
reply, asked = run("I'm Ravi, 2 eggless dry fruit cakes for 24 Dec", "yes")
results.append(("2. Order + yes -> invoice and a new row",
                asked and "INVOICE" in reply and rows() == before + 1))

before = rows()
reply, asked = run("I'm Ravi, 2 eggless dry fruit cakes for 24 Dec", "no")
results.append(("3. Order + no -> declined, file unchanged",
                asked and "Sorry" in reply and rows() == before))

reply, asked = run("Owner: write a Diwali post for our dry fruit cakes")
results.append(("4. Owner request -> draft post, no approval",
                not asked and "Draft post" in reply))

log_text = open(LOG, encoding="utf-8").read() if os.path.exists(LOG) else ""
results.append(("5. team.log has supervisor decisions", "supervisor ->" in log_text))

print("\n=== Day 8 sign-off ===")
for name, ok in results:
    print(("PASS  " if ok else "FAIL  ") + name)
print(f"{sum(ok for _, ok in results)}/{len(results)} passed")
