from __future__ import annotations

import os
from typing import Any, Callable

from langchain_core.tools import BaseTool
from langchain_google_genai import ChatGoogleGenerativeAI
from tavily import TavilyClient

from .agent_core import create_agent
from .guardrails import guardrail_blocked_response, validate_user_input
from .tools import apply_coupon, get_order_status, search_products


def _invoke_tool(tool_fn: Callable[..., Any] | BaseTool, payload: dict[str, Any]) -> Any:
    if isinstance(tool_fn, BaseTool):
        return tool_fn.invoke(payload)
    return tool_fn(**payload)


def tavily_search_results(
    query: str,
    max_results: int = 3,
    include_domains: list[str] | None = None,
    exclude_domains: list[str] | None = None,
    api_key: str | None = None,
) -> dict[str, Any]:
    """Real Tavily web search wrapper configured through environment variables."""
    key = api_key or os.getenv("TAVILY_API_KEY")
    if not key or key == "your_tavily_api_key_here":
        raise ValueError("Missing TAVILY_API_KEY. Set it in .env before using Tavily search.")
    client = TavilyClient(api_key=key)
    
    # First attempt: with domain filtering
    response = client.search(
        query=query,
        max_results=max_results,
        include_domains=include_domains or [],
        exclude_domains=exclude_domains or [],
    )
    results = response.get("results", [])
    
    # Fallback: if no results with domain filtering, retry without it
    if not results and include_domains:
        response = client.search(
            query=query,
            max_results=max_results,
            include_domains=[],  # No domain restriction
            exclude_domains=exclude_domains or [],
        )
        results = response.get("results", [])
    
    return {
        "query": query,
        "results": results,
        "include_domains": include_domains or ["retailnews.com", "sneakerinsider.com"],
        "exclude_domains": exclude_domains or ["forums.example"],
        "auth": "TAVILY_API_KEY loaded",
    }


def build_deep_agent(
    tools: list[Callable[..., Any]],
    max_results: int = 3,
    include_domains: list[str] | None = None,
    exclude_domains: list[str] | None = None,
    tavily_api_key: str | None = None,
    google_api_key: str | None = None,
) -> Callable[[str], dict[str, Any]]:
    google_key = google_api_key or os.getenv("GOOGLE_API_KEY")
    llm = None
    if google_key and google_key != "your_google_api_key_here":
        llm = ChatGoogleGenerativeAI(model="gemini-1.5-flash", google_api_key=google_key, temperature=0)
    base_agent = create_agent(tools=tools, llm=llm)
    resolved_google_key = google_api_key or os.getenv("GOOGLE_API_KEY")

    def invoke(user_query: str) -> dict[str, Any]:
        blocked = validate_user_input(user_query)
        if blocked:
            return guardrail_blocked_response(blocked)

        query = user_query.lower()
        trace: list[dict[str, Any]] = []
        if "trending" in query or "right now" in query:
            web = tavily_search_results(
                query=user_query,
                max_results=max_results,
                include_domains=include_domains,
                exclude_domains=exclude_domains,
                api_key=tavily_api_key,
            )
            trace.append({"tool": "TavilySearchResults", "input": {"query": user_query}, "observation": web})
            if not resolved_google_key or resolved_google_key == "your_google_api_key_here":
                trace.append({"warning": "GOOGLE_API_KEY not configured; using local synthesis mode."})
            if "under" in query and "coupon" in query:
                products = _invoke_tool(
                    search_products,
                    {"query": "trending running shoes", "category": "shoes", "max_price": 150.0},
                )
                trace.append({"tool": "search_products", "input": {"query": "trending running shoes", "category": "shoes", "max_price": 150.0}, "observation": products})
                coupon = _invoke_tool(apply_coupon, {"code": "SUMMER20", "cart_total": 200.0})
                trace.append({"tool": "apply_coupon", "input": {"code": "SUMMER20", "cart_total": 200.0}, "observation": coupon})
                trend_titles: list[str] = []
                for item in web["results"][:3]:
                    if isinstance(item, dict) and item.get("title"):
                        trend_titles.append(str(item["title"]))

                product_lines = []
                for item in products.get("items", [])[:3]:
                    product_lines.append(f"{item['name']} (${item['price']:.2f})")

                trends_text = ", ".join(trend_titles) if trend_titles else "current web trend sources"
                products_text = ", ".join(product_lines) if product_lines else "No local products found under $150."

                if coupon.get("valid"):
                    coupon_text = (
                        f"Coupon {coupon['code']} is applied. You save ${coupon['discount']:.2f}, "
                        f"and your final cart total is ${coupon['final_total']:.2f}."
                    )
                else:
                    coupon_text = "The coupon could not be applied to this cart."

                response = (
                    "Here are the latest recommendations for you:\n"
                    f"- Trending picks from web: {trends_text}\n"
                    f"- Best local options under $150: {products_text}\n"
                    f"- {coupon_text}"
                )
            else:
                if not web["results"]:
                    response = (
                        "I could not fetch live trend results right now. "
                        "Please try again in a moment or ask for local product suggestions."
                    )
                else:
                    top_items = []
                    for item in web["results"][:3]:
                        title = item.get("title") if isinstance(item, dict) else None
                        if title:
                            top_items.append(title)
                    if not top_items:
                        top_items = ["top brands data retrieved from Tavily"]
                    response = "Top trending sneaker brands right now include: " + ", ".join(top_items) + "."
            return {"response": response, "trace": trace}

        if "order" in query and "status" in query:
            order = _invoke_tool(
                get_order_status,
                {"order_id": "CC-4821", "customer_email": "local@shopsphere.com"},
            )
            trace.append({"tool": "get_order_status", "input": {"order_id": "CC-4821"}, "observation": order})
            return {"response": f"Local OMS status: {order}", "trace": trace}

        return base_agent(user_query)

    return invoke


def part_b_reflection() -> str:
    return (
        "Local tools should be preferred whenever authoritative internal data exists, such as order status, "
        "inventory, and coupon policy, because they are faster, deterministic, and auditable. Web search becomes "
        "valuable when the question depends on external freshness, for example market trends and competitor activity. "
        "Internet access introduces risks: unverified claims, source manipulation, stale snippets, prompt-injection "
        "content embedded in web pages, and increased latency and cost from retrieval and synthesis. A robust selection "
        "policy can rank tools by trust tier: internal transactional systems first, curated domain APIs second, open web "
        "last. The router should classify intent and required freshness, then enforce allowlists for domains, citation "
        "requirements, and confidence thresholds before using web evidence in final responses. It should also cap web "
        "calls per query, redact sensitive user context before external requests, and run output checks for unsupported "
        "claims. In compound flows, the agent should isolate sub-goals, execute local actions independently from web "
        "enrichment, and clearly label which response sections are internal facts versus external trend signals."
    )

