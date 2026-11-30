"""Day 6 - LangGraph chatbot with tools (Wikipedia).

The classic LangGraph loop:  START -> chatbot -> (tools -> chatbot)* -> END
The model decides whether to call a tool; ToolNode runs it; tools_condition routes the edge.

Setup:
    pip install langgraph langchain langchain-groq langchain-google-genai langchain-community wikipedia
    Set ONE key (Windows: use `set` instead of `export`):
        export GOOGLE_API_KEY="your_gemini_key"   (free: aistudio.google.com/apikey)
        export GROQ_API_KEY="your_groq_key"       (used first if both are set)
"""
import os

try:  # optional: load keys from a local .env file (never commit it)
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass
from typing import Annotated

from langchain_community.tools import WikipediaQueryRun
from langchain_community.utilities import WikipediaAPIWrapper
from langgraph.graph import END, START, StateGraph  # noqa: F401
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from typing_extensions import TypedDict

def make_llm(temperature: float = 0.2, model_groq: str = "openai/gpt-oss-120b"):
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


# Tool: Wikipedia search (top result, first 300 characters)
wiki_tool = WikipediaQueryRun(api_wrapper=WikipediaAPIWrapper(top_k_results=1, doc_content_chars_max=300))
tools = [wiki_tool]

# State: a list of messages; add_messages appends instead of overwriting
class State(TypedDict):
    messages: Annotated[list, add_messages]


llm = make_llm(0.2)
llm_with_tools = llm.bind_tools(tools=tools)


def chatbot(state: State) -> dict:
    return {"messages": [llm_with_tools.invoke(state["messages"])]}


builder = StateGraph(State)
builder.add_node("chatbot", chatbot)
builder.add_node("tools", ToolNode(tools=tools))
builder.add_conditional_edges("chatbot", tools_condition)  # tool call -> "tools", otherwise END
builder.add_edge("tools", "chatbot")
builder.add_edge(START, "chatbot")
graph = builder.compile()


def ask(text: str) -> None:
    for event in graph.stream({"messages": [("user", text)]}, stream_mode="values"):
        event["messages"][-1].pretty_print()


if __name__ == "__main__":
    print(graph.get_graph().draw_mermaid())
    ask("Hi there! My name is Rajesh")
    ask("What is RLHF?")
