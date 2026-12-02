# Day 7 - VS Code, hand-offs and owner approval

## Task
Move the project from Colab into VS Code, split Pista House into two parts (Sales & Support and
Operations) and put the owner's approval between them: the graph stops, waits for a yes or no,
then carries on.

> The menu and prices are sample data for the case study, not Pista House's real data.

## Graph
```
START -> sales -> owner_approval (interrupt) --yes--> operations -> END
                                             --no---> decline    -> END
```
- **Hand-off:** sales writes a checked order (Pydantic `Order` + total) into the state; operations only saves it.
- **Human in the loop:** `owner_approval` calls `interrupt(...)`; the program asks the owner and resumes with
  `Command(resume="yes" | "no")`. There is no path to `save_order` except through approval.
- **Checkpointer:** `InMemorySaver()` with one `thread_id` per order, which `interrupt()` needs.

## My two roles
- **Sales & Support:** talks to the customer, understands the message and prepares a checked draft order.
- **Operations:** records the order, only after the owner has approved it.

## Run (VS Code terminal, .venv active)
```bash
pip install langchain langchain-groq langchain-google-genai langgraph pydantic python-dotenv
python Day-7/task.py            # interactive: I am the customer and the owner
python Day-7/task.py --checks   # automatic yes / no / donut checks with row counts
```
Keys go in a local `.env` file (see `.env.example`), never in the code or on GitHub.
Approved orders are saved to `Day-7/data/orders.csv` (ignored by git).

## Test it like the owner

| Message | Owner says | Expected | My result |
|---|---|---|---|
| I'm Ravi, 2 eggless dry fruit cakes for 24 Dec | yes | Row added to `orders.csv`, confirmation reply | _fill in_ |
| I'm Sravani, 1 chocolate cake for 25 Dec | no | File unchanged, polite decline | _fill in_ |
| 3 donuts for Friday | not asked | Pydantic stops it before the owner is asked | _fill in_ |

## Break it on purpose
Move `save_order(...)` above `interrupt(...)` inside `owner_approval`, approve once, and count the rows.

**What I saw and why:** _fill in_

Hint: on resume, a paused node runs again from its first line, so anything before `interrupt()` can run
twice. That is why saving must stay in `operations`, after the approval. (Move it back afterwards.)

## Key learnings
- A real project is a folder: `.py` files, `.venv`, `requirements.txt`, `.env`, `.gitignore`.
- Write `.gitignore` before the first commit; `.env` and `credentials.json` must never reach GitHub.
- Split an agent only when tools, rules, permissions or a human step differ; each hand-off costs tokens.
- The hand-off should be a fixed, validated shape so the next step does not have to guess.
- `interrupt()` pauses and asks; `Command(resume=...)` continues; code before `interrupt()` must be safe to repeat.

## Before Day 8: one-line job for each role at Pista House
- **Marketing** (brings customers in): drafts festival offers and daily menu posts for the owner to approve.
- **Sales & Support** (talks to them): answers questions about prices, timings and policies and collects complete orders.
- **Operations** (records and delivers): saves approved orders and writes the invoice.
