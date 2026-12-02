# Day 8 - An AI workforce with a supervisor (Pista House)

Level 3 multi-agent sign-off. One customer message goes all the way:
**enquiry -> quote -> owner approval -> order -> invoice**, managed by a supervisor.

> Menu, prices, hours and policies are sample data for the case study, not Pista House's real data.

## 1. Design from the owner's problems

| Owner's problem | Group | Role |
|---|---|---|
| "I never have time to post festival offers (Ramzan haleem, Diwali sweets)" | Bringing customers in | **Marketing** |
| "I answer the same questions (delivery, nuts, timings) all day" | Talking to customers | **Sales & Support** |
| "Orders get lost in WhatsApp chats" | Talking to customers | **Sales & Support** |
| "I type invoices late at night" | Recording and delivering | **Operations** |

## 2. Role cards

| | Marketing | Sales & Support | Operations |
|---|---|---|---|
| **Job** | Draft posts and offers for the owner | Answer customers; collect complete orders | Save approved orders; write invoices |
| **Tools** | None (writing only) | `get_price`, `is_open`, `search_faq` | `save_order` |
| **Reads** | `message` | `message` | `order` |
| **Writes** | `post`, `reply` | `reply`, `order` | `invoice`, `reply` |
| **Needs approval?** | Yes, the owner reviews before anything is posted | Only for discounts (bulk discounts need the owner) | Yes, always, via the `owner_approval` step before saving |
| **Never** | Invent prices or offers | Promise delivery times; save orders | Talk to customers about anything except the confirmation |

The **supervisor** only decides who works next (`next`); it has no tools and writes no business data.

## 3. The shared-state contract (`TeamState` in `team.py`)

| Key | Written by | Read by |
|---|---|---|
| `message` | the app | supervisor, sales, marketing |
| `reply` | each agent | the app |
| `order` | **sales only** | owner_approval, operations |
| `approved` | **owner_approval only** | supervisor, `after_approval` |
| `invoice` | **operations only** | the app |
| `post` | **marketing only** | the owner |
| `done` | each agent adds its name | supervisor |
| `next` | **supervisor only** | the routing edge |

## 4. Project structure (one file per job)

```
Day-8/
├── tools.py      # LLM, MENU, HOURS, 16 FAQs, ChromaDB (saved in data/chroma), save_order
├── agents.py     # sales, marketing, owner_approval, operations, decline
├── team.py       # TeamState, supervisor, the graph (InMemorySaver checkpointer)
├── app.py        # terminal app: runs the team and asks the owner yes / no
├── run_tests.py  # the five sign-off tests, automatic
└── requirements.txt
```

## 5-8. How the team works

```
START -> supervisor --sales--------> sales ---------+
                    --marketing----> marketing -----+--> back to supervisor
                    --operations---> owner_approval -> operations / decline --> back to supervisor
                    --FINISH-------> END
```
- **Supervisor = code rules first, model for judgement.** Rules handle the obvious cases
  (`approved` exists -> FINISH, marketing done -> FINISH, sales done with no order -> FINISH);
  the model is asked only for the open choice (marketing, sales or operations).
- **Owner approval:** `interrupt()` pauses the graph; `app.py` shows the order (and **BULK ORDER** for
  10+ items) and resumes with `Command(resume="yes" | "no")`. Operations can never run without it.
- **Recursion limit:** `recursion_limit=15` in `app.py` is the fuse; `GraphRecursionError` is caught and the
  customer gets a polite message.
- **Logging:** every step and the supervisor's reason go to `team.log`. No keys or personal data are logged.

## Run it

```bash
cd Day-8
pip install -r requirements.txt
# put ONE key in a .env file here (never commit it): GROQ_API_KEY=...  or  GOOGLE_API_KEY=...
python app.py          # chat as customer or "Owner: ..."
python run_tests.py    # the five sign-off tests
```

## Sign-off tests (results from my own run)

| # | Test | Expected | My result |
|---|---|---|---|
| 1 | "Do you deliver?" | sales answers, FINISH, no approval | _fill in_ |
| 2 | "I'm Ravi, 2 eggless dry fruit cakes for 24 Dec", owner says **yes** | approval -> operations -> invoice, row in `data/orders.csv` | _fill in_ |
| 3 | Same order, owner says **no** | decline, file unchanged | _fill in_ |
| 4 | "Owner: write a Diwali post for our dry fruit cakes" | marketing -> draft post | _fill in_ |
| 5 | Open `team.log` | every step + supervisor reasons | _fill in_ |

## Break it on purpose (my 50%)
1. In `team.py`, comment out the three code rules in `supervisor()` so the model decides every time.
2. In `app.py`, set `RECURSION_LIMIT = 6`.
3. Run test 2 and read `team.log`.

**What happened:** _fill in (does the supervisor loop? does `GraphRecursionError` fire? what does the log show?)_

Restore the rules and `RECURSION_LIMIT = 15` afterwards.

## Key learnings
- Design from the owner's problems; three clear roles beat five vague ones.
- One writer per important key keeps the team from overwriting each other.
- Code rules for the obvious, the model for judgement, and a recursion limit as a safety fuse.
- A human approval step (`interrupt`) sits between "collect the order" and "save it".

## Known limits (Day 9 fixes these)
- Each message is a new request (new `thread_id`), so an order has to arrive in **one message**; there is
  no multi-turn memory yet. Day 9 adds Telegram, which gives each customer a conversation.
- Orders go to `data/orders.csv`; Google Sheets and Gmail come in the Capstone.
