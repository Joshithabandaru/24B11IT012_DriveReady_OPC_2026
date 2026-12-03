# 24B11IT012_DriveReady_OPC_2026

Daily tasks for the **Drive Ready - AI Agents | One Person Company (OPC) Initiative**,
Department of Technical Training, Aditya University.

**Student:** Joshitha | **Roll number:** 24B11IT012 | **Case study:** Pista House (bakery and sweets shop)

Each day has its own folder with `task.py` (source code) and `README.md` (the task, how it works,
key learnings and my results).

> The menu, prices, opening hours and policies in the code are sample data for the case study,
> not Pista House's real data.

## Progress

| Day | Topic | What I built | Key learnings |
|-----|-------|--------------|---------------|
| [Day-1](Day-1) | How LLMs work and your first API call | System-prompt bot and experiments (temperature, hallucination, no memory), plus a prompt-injection guard | Facts and rules in the prompt reduce hallucination; the model has no memory |
| [Day-2](Day-2) | Prompts, memory and the Python agents need | Chatbot with menu dict, decorator, trimmed memory, error handling, few-shot intent classifier, JSON orders | Role, Facts, Rules, Format; the app resends history; `json.loads` inside `try/except` |
| [Day-3](Day-3) | Your first agent: LangChain and testing | `prompt \| llm \| parser` chain with memory, CSV test runner | A chatbot talks, an agent acts; tests with a pass rate make changes measurable |
| [Day-4](Day-4) | Tools, structured output and Google Sheets | Agent with `get_price`, `is_open`, `log_order`; Pydantic `Order`; orders saved to a sheet | Docstrings are the model's manual; validate before saving |
| [Day-5](Day-5) | Memory and RAG | ChromaDB FAQ search tool (16 FAQs), thread memory, PDF question answering | Search first, send only what matters; "not found" is allowed |
| [Day-6](Day-6) | Workflows, planning and LangGraph | Router: greeting (no LLM), order + `review_order`, faq, complaint, other; LangGraph chatbot with a Wikipedia tool | Workflow = I fix the path; state is one shared dict; conditional edges pick the next node |
| [Day-7](Day-7) | VS Code, hand-offs and owner approval | Sales -> owner approval (`interrupt`) -> Operations graph; yes/no/donut checks | Validated hand-offs; nothing is saved until the owner says yes; keep secrets out of Git |
| [Day-8](Day-8) | An AI workforce with a supervisor | Pista House team: Marketing, Sales & Support, Operations; supervisor with code rules + model; owner approval (`interrupt`); recursion limit; `team.log` | One writer per state key; code rules first, model for judgement; a human approves before an order is saved |
| [Day-9](Day-9) | Capstone: your team meets the real world | Telegram bot with owner Approve / Decline buttons, Google Sheets orders (CSV backup), Gmail invoice copy, `/menu` | The team is the brain; adapters connect it to the world; secrets stay in `.env`; keep a backup path |

## Results

_Filled in from my own runs (see each day's README for the full tables)._

| Day | Test | Result |
|-----|------|--------|
| Day-1 | `python Day-1/task.py` (five experiments: system prompt, temperature, hallucination, no memory, injection guard) | _fill in_ |
| Day-2 | `python Day-2/task.py` (price check, intent classifier, JSON order extraction) | _fill in_ |
| Day-3 | `test.csv` pass rate | _fill in_ |
| Day-4 | Edge cases (donut, missing date, 0 packs of Osmania biscuits) | _fill in_ |
| Day-5 | `test.csv` pass rate (target 80% or more) | _fill in_ |
| Day-6 | Routing tests (`run_route_tests`) | _fill in_ |
| Day-7 | `python Day-7/task.py --checks` (yes saves, no does not, donut stopped) | _fill in_ |
| Day-8 | Five sign-off tests (`python Day-8/run_tests.py`) | _fill in_ |
| Day-9 | Five two-phone sign-off tests (see `Day-9/README.md`) | _fill in_ |

## How to run

**Local (VS Code)**
```bash
git clone https://github.com/Joshithabandaru/24B11IT012_DriveReady_OPC_2026.git
cd 24B11IT012_DriveReady_OPC_2026
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # Windows: copy .env.example .env, then add ONE key
python Day-1/task.py
```

**Google Colab**
1. Open the Secrets panel and add `GOOGLE_API_KEY` (free from https://aistudio.google.com/apikey)
   or `GROQ_API_KEY`, with **Notebook access** on.
2. In a cell:
   ```python
   import os
   from google.colab import userdata
   os.environ["GOOGLE_API_KEY"] = userdata.get("GOOGLE_API_KEY")
   !git clone https://github.com/Joshithabandaru/24B11IT012_DriveReady_OPC_2026.git
   %cd 24B11IT012_DriveReady_OPC_2026/Day-3
   !pip install -q langchain langchain-google-genai
   !python task.py
   ```

## Models and keys

Each `task.py` picks a model from the environment: **Groq** (`openai/gpt-oss-20b`) if `GROQ_API_KEY` is set,
otherwise **Google Gemini** (`gemini-flash-latest`) with `GOOGLE_API_KEY`. Keys live in a local `.env`
file or the environment and are never committed (see `.env.example`).

## Repository layout

```
24B11IT012_DriveReady_OPC_2026/
├── Day-1/  task.py  README.md
├── Day-2/  task.py  README.md
├── Day-3/  task.py  README.md  test.csv
├── Day-4/  task.py  README.md  test.csv
├── Day-5/  task.py  rag_pdf.py  README.md  test.csv  The_Little_Lantern.pdf
├── Day-6/  task.py  chatbot_with_tools.py  README.md  test.csv
├── Day-7/  task.py  README.md
├── Day-8/  tools.py  agents.py  team.py  app.py  run_tests.py  README.md  requirements.txt
├── Day-9/  tools.py  agents.py  team.py  bot.py  README.md  requirements.txt  .env.example
├── requirements.txt
├── .env.example
└── README.md
```