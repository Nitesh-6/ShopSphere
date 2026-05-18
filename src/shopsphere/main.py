from __future__ import annotations

from pprint import pprint
import os

from dotenv import load_dotenv

from .agent_core import part_a_demo
from .deep_agent import build_deep_agent, part_b_reflection
from .multi_agent import orchestrate
from .tools import apply_coupon, get_order_status, get_store_hours, search_products


def run_part_a() -> None:
    print("\n=== PART A: TOOL DEFINITIONS & BASIC AGENT ===")
    output = part_a_demo()
    print("\nTool metadata inspection:")
    for spec in output["tool_metadata"]:
        print(f"- name: {spec['name']}")
        print(f"  description: {spec['description']}")
        for field_name, field_spec in spec["args_schema"].items():
            print(f"  arg: {field_name} -> {field_spec}")
    print("\nAgent traces:")
    for run in output["agent_outputs"]:
        pprint(run)


def run_part_b() -> None:
    print("\n=== PART B: DEEP AGENT WITH TAVILY SEARCH ===")
    print(f"TAVILY_API_KEY loaded: {bool(os.getenv('TAVILY_API_KEY'))}")
    print(f"GOOGLE_API_KEY loaded: {bool(os.getenv('GOOGLE_API_KEY'))}")
    try:
        deep_agent = build_deep_agent(
            tools=[search_products, get_order_status, apply_coupon, get_store_hours],
            max_results=3,
            include_domains=["retailnews.com"],
            exclude_domains=["reddit.com"],
        )
    except ValueError as exc:
        print(f"Deep agent setup skipped: {exc}")
        print("\n200-word reflection:\n")
        print(part_b_reflection())
        return
    queries = [
        "What is the status of order #CC-4821?",
        "What are the top trending sneaker brands right now?",
        "Find me trending running shoes under $150 and apply coupon SUMMER20 to a $200 cart.",
    ]
    for q in queries:
        print(f"\nQuery: {q}")
        pprint(deep_agent(q))
    print("\n200-word reflection:\n")
    print(part_b_reflection())


def run_part_c() -> None:
    print("\n=== PART C: MULTI-AGENT ORCHESTRATION ===")
    queries = [
        "Search shoes under 120 dollars",
        "What is order SS-4821 status?",
        "I want to return item RUN-101 from order SS-4821",
        "Check inventory for RUN-101 and also tell my order status",
        "Can you help me with this purchase?",
    ]
    for q in queries:
        print(f"\nQuery: {q}")
        pprint(orchestrate(q))
    print(
        "\nReflection:\n"
        "Specialized agents reduce cognitive load, improve tool precision, and simplify policy boundaries compared to "
        "a 9-tool monolith where incorrect tool usage becomes more likely. Product-only and order-only scopes constrain "
        "action space, improving consistency and allowing targeted prompts, tests, and observability dashboards per "
        "domain. This separation also helps compliance: order operations can enforce stricter identity checks while "
        "product operations prioritize discovery.\n\n"
        "Routing introduces failure modes: ambiguous intents may go to the wrong specialist, mixed queries can require "
        "cross-domain execution, and keyword-only routers can miss paraphrases. A fallback strategy is essential: ask "
        "clarifying questions when confidence is low, or perform staged routing where the first agent can delegate.\n\n"
        "To evolve this into a LangGraph supervisor pattern, introduce a supervisor node that classifies intent with "
        "confidence scores, tracks conversation state, and can branch to multiple agents in sequence for compound tasks. "
        "Add shared memory, structured tool-call events, and recovery edges (re-route on tool error). This creates a "
        "stateful, inspectable workflow that preserves specialization while handling multi-step retail journeys robustly."
    )


if __name__ == "__main__":
    load_dotenv()
    run_part_a()
    run_part_b()
    run_part_c()

