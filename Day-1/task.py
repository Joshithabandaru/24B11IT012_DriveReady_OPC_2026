"""Day 1 - How LLMs work and your first API call.

Business case: Sweet Crumbs Home Bakery.
Runs the four Day-1 experiments: system prompt, temperature, hallucination, no memory.

Setup:
    pip install langchain-groq langchain-google-genai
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

SYSTEM = """You are the assistant for Sweet Crumbs Home Bakery.
Facts: we bake to order; orders need 24 hours' notice; all cakes have eggless versions.
Rules: never promise delivery times; if you do not know, say so.
Format: reply politely in under 60 words."""


def make_llm(temperature: float = 0, model_groq: str = "openai/gpt-oss-120b"):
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


def ask(question: str, system: str = SYSTEM, temperature: float = 0) -> str:
    """One stateless call: system prompt + one user question."""
    return make_llm(temperature).invoke([("system", system), ("human", question)]).content


def experiment_system_prompt():
    print("\n=== 1. First call with a system prompt ===")
    print(ask("can i get my order tommorrow"))


def experiment_temperature():
    print("\n=== 2. Temperature: tagline x3 at 0.2, x3 at 1.2 ===")
    for temp in (0.2, 1.2):
        print(f"-- temperature {temp}")
        for _ in range(3):
            print("  ", ask("Write a tagline for Sweet Crumbs", temperature=temp))


def experiment_hallucination():
    print("\n=== 3. Hallucination: no FACTS, ask about Kakinada delivery ===")
    print(ask("Do you deliver to Kakinada?", system="You are a bakery assistant."))
    print("-- with FACTS and rules:")
    print(ask("Do you deliver to Kakinada?"))


def experiment_no_memory():
    print("\n=== 4. No memory: separate calls vs one messages list ===")
    llm = make_llm()
    print("Call 1:", llm.invoke([("human", "My name is Ravi")]).content)
    print("Call 2 (separate):", llm.invoke([("human", "What is my name?")]).content)
    together = [
        ("human", "My name is Ravi"),
        ("ai", "Nice to meet you, Ravi!"),
        ("human", "What is my name?"),
    ]
    print("Together:", llm.invoke(together).content)


if __name__ == "__main__":
    experiment_system_prompt()
    experiment_temperature()
    experiment_hallucination()
    experiment_no_memory()
