# Day 6 - Workflows, planning and LangGraph

## Task
Turn the single Sweet Crumbs agent into a **workflow**: sort each message once, then send it
down the right path to a focused agent.

## Workflow (my drawing)
```
START -> classify --order--> order agent  --> END
                  --faq----> faq agent    --> END
                  --other--> fixed reply  --> END
```
Decision diamond: *what does the customer want?* (order, faq or other)

## Part 1 - `task.py` (Sweet Crumbs router)
- **State**: `BakeryState` (`message`, `intent`, `reply`); nodes return only what they change.
- **Classifier**: `llm.with_structured_output(Intent)` with `Literal["order", "faq", "other"]`
  and a clear field description.
- **Two focused agents**: `faq_agent` (search_faq, get_price, is_open) and
  `order_agent` (get_price, log_order); the "other" path is a fixed reply.
- **Nodes and edges**: `add_node`, `add_edge`, `add_conditional_edges` with a `route` function, `compile()`.
- **See it**: `show_graph()` prints the Mermaid diagram (and saves `graph.png` when online).
- **Test every path**: `run()` streams one update per step; `run_route_tests()` checks
  hard-to-sort messages from `test.csv` ("can you make 2 cakes by tomorrow?", "hi", Telugu-English mix).

```bash
pip install langchain langchain-groq langchain-google-genai langgraph chromadb pydantic
export GOOGLE_API_KEY="your_gemini_key"   # or GROQ_API_KEY="your_groq_key" (Groq is used first if set)
python task.py
```

## Part 2 - `chatbot_with_tools.py` (LangGraph chatbot with a Wikipedia tool)
`START -> chatbot -> tools -> chatbot -> END`: the model decides when to call the tool;
`ToolNode` runs it and `tools_condition` picks the next edge.

```bash
pip install langgraph langchain langchain-groq langchain-google-genai langchain-community wikipedia
python chatbot_with_tools.py
```

## Key learnings
- Workflow = I fix the path; agent = the model chooses the path. Routers are cheaper and more predictable.
- State is one shared dict; each node returns only the keys it changes.
- A conditional edge is a function that picks the next node.
- A workflow routes; the focused agent then handles the message it was given.
- This graph has no conversation memory yet: each message is handled on its own (Day 7 adds a checkpointer).

## Test results
| Branch | Message | Routed to | Correct? |
|--------|---------|-----------|----------|
| faq | _fill in after running_ | | |
| order | | | |
| other | | | |

## Before Day 7
Install Python and VS Code, make sure I can open this GitHub repository there, and list the steps
in my business where the owner must say yes before anything happens.
