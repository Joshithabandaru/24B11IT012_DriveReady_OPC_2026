# Drive Ready - AI Agents | One Person Company (OPC) Initiative

Daily lab notebook for the **Drive Ready - AI Agents | OPC Initiative**, Department of Technical Training,
Aditya University.

**Student:** Joshitha | **Roll number:** 24B11IT012 | **Case study:** Pista House (bakery and sweets shop)

Each day has its own folder with `task.py` (source code), `README.md` (the task, how it works,
key learnings and my results) and, where needed, a `test.csv`.

> The menu, prices, opening hours and policies in the code are **sample data** for the case study,
> not Pista House's real data.

## Sprints and milestones

### Day 01 - First LLM API calls and safety guardrails
- **Domain:** Pista House assistant
- **Built:** system-prompt bot, experiments on temperature, hallucination and no memory, and a prompt-injection guard
- **Key learnings:** facts and rules in the prompt reduce hallucination; the model has no memory; untrusted messages are checked before they reach the model
- [Day-1 folder](Day-1)

### Day 02 - Agent foundations: memory, prompts and JSON
- **Domain:** Pista House chatbot with a menu dict
- **Built:** Role / Facts / Rules / Format prompt, `@log_call` decorator, trimmed memory (`MAX_TURNS`), error handling, few-shot intent classifier, JSON order extraction
- **Key learnings:** the app resends history; labelled examples improve classification; `json.loads` goes inside `try/except`
- [Day-2 folder](Day-2)

### Day 03 - LangChain chains and test suites
- **Domain:** Pista House assistant with automated tests
- **Built:** `prompt | llm | parser` chain with memory, CSV test runner with a pass rate
- **Key learnings:** a chatbot talks, an agent acts; tests with a pass rate make changes measurable
- [Day-3 folder](Day-3)

### Day 04 - Tools, structured output and Google Sheets
- **Domain:** Pista House ordering agent
- **Built:** `get_price`, `is_open`, `log_order` tools, Pydantic `Order`, orders saved to a sheet or `orders.csv`
- **Key learnings:** docstrings are the model's manual; validate before saving
- [Day-4 folder](Day-4)

### Day 05 - Memory and RAG
- **Domain:** Pista House agent with 16 FAQs, plus a PDF question-answering lab
- **Built:** ChromaDB `search_faq` tool, thread memory with `InMemorySaver`, `rag_pdf.py` (FAISS) over `The_Little_Lantern.pdf`
- **Key learnings:** search first and send only what matters; "not found" is an allowed answer
- [Day-5 folder](Day-5)

### Day 06 - Workflows, planning and LangGraph
- **Domain:** Pista House router with five branches
- **Built:** classify, then greeting (no LLM), order + `review_order` (flags bulk orders), faq, complaint, other; a Wikipedia tool chatbot
- **Key learnings:** workflow = I fix the path; state is one shared dict; conditional edges pick the next node
- [Day-6 folder](Day-6)

## Results

_Filled in from my own runs (see each day's README for the full tables)._

| Day | Test | Result |
|-----|------|--------|
| Day-3 | `test.csv` pass rate | _fill in_ |
| Day-4 | Edge cases (donut, missing date, 0 packs of Osmania biscuits) | _fill in_ |
| Day-5 | `test.csv` pass rate (target 80% or more) | _fill in_ |
| Day-6 | Routing tests (`run_route_tests`) | _fill in_ |

## How to run

**Local (VS Code)**
```bash
git clone https://github.com/Joshithabandaru/24B11IT012_DriveReady_OPC_2026.git
cd 24B11IT012_DriveReady_OPC_2026
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install openai langchain langchain-groq langchain-google-genai langgraph chromadb pydantic python-dotenv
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
├── .env.example
├── .gitignore
└── README.md
```
