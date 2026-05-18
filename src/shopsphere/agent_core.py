from __future__ import annotations

import re
from typing import Any, Callable

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import BaseTool
from langgraph.prebuilt import create_react_agent

from .guardrails import guardrail_blocked_response, validate_user_input
from .tools import (
    apply_coupon,
    get_order_status,
    get_store_hours,
    inspect_tool,
    search_products,
)

def _extract_order_id(text: str) -> str | None:
    """Extract a valid order ID in format XX-#### or return None if not found."""
    match = re.search(r"[A-Z]{2}-\d{4}", text)
    return match.group(0) if match else None


def _extract_email(text: str) -> str | None:
    match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", text)
    return match.group(0) if match else None


def _extract_coupon(text: str) -> str | None:
    match = re.search(r"\b[A-Z0-9]{6,10}\b", text)
    return match.group(0) if match else None


def _extract_amount(text: str) -> float | None:
    currency_matches = re.findall(r"\$\s*(\d+(?:\.\d+)?)", text)
    if currency_matches:
        return float(currency_matches[-1])
    amount_keywords = re.findall(r"(?:total|cart|subtotal)\s*(?:is|of|=)?\s*(\d+(?:\.\d+)?)", text.lower())
    if amount_keywords:
        return float(amount_keywords[-1])
    return None


def _extract_location(text: str) -> str | None:
    match = re.search(r"in\s+([A-Za-z]+)", text)
    return match.group(1) if match else None


def _build_fallback_agent(tools: list[Callable[..., Any]]) -> Callable[[str], dict[str, Any]]:
    tool_map = {
        (t.name if isinstance(t, BaseTool) else getattr(t, "__name__", t.__class__.__name__)): t
        for t in tools
    }
    system_prompt = (
        "You are ShopSphere Retail Assistant. Use tools for factual operations. "
        "Never fabricate order status or discounts."
    )
    handle_parsing_errors = True

    def call_tool(name: str, payload: dict[str, Any]) -> Any:
        tool = tool_map[name]
        if isinstance(tool, BaseTool):
            return tool.invoke(payload)
        return tool(**payload)

    def invoke(user_query: str) -> dict[str, Any]:
        blocked = validate_user_input(user_query)
        if blocked:
            payload = guardrail_blocked_response(blocked)
            payload["system_prompt"] = system_prompt
            return payload

        trace: list[dict[str, Any]] = [{"thought": "Classifying intent and selecting tool."}]
        query = user_query.lower()
        try:
            if "status" in query and "order" in query:
                order_id = _extract_order_id(user_query)
                if order_id is None:
                    response = (
                        "I need a valid order ID to look up your status. "
                        "Order IDs are in the format XX-#### (example: SS-4821). "
                        "Could you provide your order ID?"
                    )
                    trace.append({"thought": "No valid order ID format found in query"})
                else:
                    email = _extract_email(user_query) or "customer@shopsphere.com"
                    obs = call_tool("get_order_status", {"order_id": order_id, "customer_email": email})
                    trace.append({"tool": "get_order_status", "input": {"order_id": order_id, "customer_email": email}, "observation": obs})
                    if obs.get("status") == "NOT_FOUND":
                        response = f"I could not find order {order_id}. Please verify the order ID format (example: SS-4821)."
                    else:
                        items_str = obs.get("items", "Items not available")
                        response = (
                            f"Order #{obs['order_id']} Status:\n"
                            f"  Status: {obs['status']}\n"
                            f"  Items: {items_str}\n"
                            f"  Expected Delivery: {obs.get('eta', 'unknown')}"
                        )
            elif "coupon" in query or "discount" in query:
                code = _extract_coupon(user_query) or "WELCOME10"
                total = _extract_amount(user_query) or 100.0
                obs = call_tool("apply_coupon", {"code": code, "cart_total": total})
                trace.append({"tool": "apply_coupon", "input": {"code": code, "cart_total": total}, "observation": obs})
                if obs.get("valid"):
                    response = (
                        f"  Coupon {obs['code']} applied successfully! ({obs.get('description', 'Discount')})\n"
                        f"  Original total: ${total:.2f}\n"
                        f"  Discount ({obs.get('discount_rate', '0%')}): -${obs['discount']:.2f}\n"
                        f"  Final total: ${obs['final_total']:.2f}"
                    )
                else:
                    response = obs.get("message", f"Coupon {code} is not valid for this cart. Your total remains ${float(obs.get('final_total', total)):.2f}.")
            elif "hours" in query or "store" in query:
                location = _extract_location(user_query) or "Bangalore"
                obs = call_tool("get_store_hours", {"location": location})
                trace.append({"tool": "get_store_hours", "input": {"location": location}, "observation": obs})
                if obs.get("found", False):
                    response = (
                        f"ShopSphere {obs['location']} Store Hours:\n"
                        f"  Weekdays: {obs['weekday']}\n"
                        f"  Weekends: {obs['weekend']}\n"
                        f"  Phone: {obs.get('phone', 'N/A')}"
                    )
                else:
                    response = obs.get("message", f"Store location '{location}' not found.")
            elif "all" in query and ("order" in query or "purchase" in query or "history" in query):
                # Handle "show all orders" type queries
                response = (
                    "I can help you check individual orders. Could you provide:\n"
                    "- An order ID (e.g., SS-4821) to check status\n"
                    "- Or specify what you'd like to know about your orders?"
                )
            elif any(k in query for k in ["my order", "my purchase", "my history", "list order", "list purchase", "show order", "show purchase"]):
                # Handle queries about personal orders/purchases
                response = (
                    "I can help you check individual orders. Could you provide:\n"
                    "- An order ID (e.g., SS-4821) to check status\n"
                    "- Or specify what you'd like to know about your orders?"
                )
            else:
                category = "shoes" if "shoe" in query or "sneaker" in query else "electronics"
                price = _extract_amount(user_query) or 150.0
                obs = call_tool("search_products", {"query": user_query, "category": category, "max_price": price})
                trace.append({"tool": "search_products", "input": {"query": user_query, "category": category, "max_price": price}, "observation": obs})
                if obs["count"] == 0:
                    response = (
                        f"I could not find matching {category} under ${price:.2f}. "
                        "Try a higher budget or a broader product keyword."
                    )
                else:
                    names = ", ".join(item["name"] for item in obs["items"][:3])
                    response = f"I found {obs['count']} matching {category}: {names}."
        except Exception as exc:  # pragma: no cover - defensive
            if not handle_parsing_errors:
                raise
            # Hide function names and provide user-friendly error message
            error_str = str(exc)
            if "'" in error_str:
                # Extract just the meaningful part, hide function names
                response = "I couldn't process your request at this moment. Please try rephrasing your question or ask about:"
                response += "\n- Order status (e.g., 'What is my order status?')"
                response += "\n- Product search (e.g., 'Find running shoes under $150')"
                response += "\n- Coupon application (e.g., 'Apply coupon SUMMER20')"
            else:
                response = "I couldn't process your request. Please try again."
            trace.append({"error": "Handled gracefully"})

        return {"response": response, "trace": trace, "system_prompt": system_prompt}

    return invoke


def create_agent(tools: list[BaseTool], llm: Any = None) -> Callable[[str], dict[str, Any]]:
    """Create a LangGraph ReAct agent, with deterministic fallback for local demo/tests."""
    if llm is None:
        return _build_fallback_agent(tools)

    graph = create_react_agent(
        model=llm,
        tools=tools,
        prompt=(
            "You are ShopSphere Retail Assistant. "
            "Prefer local tools for orders/coupons/store data."
        ),
    )

    def invoke(user_query: str) -> dict[str, Any]:
        blocked = validate_user_input(user_query)
        if blocked:
            return guardrail_blocked_response(blocked)

        result = graph.invoke(
            {
                "messages": [
                    SystemMessage(
                        content=(
                            "Respond concisely. Show tool-grounded answers. "
                            "Avoid unsupported claims."
                        )
                    ),
                    HumanMessage(content=user_query),
                ]
            }
        )
        messages = result.get("messages", [])
        final_text = ""
        for message in reversed(messages):
            content = getattr(message, "content", "")
            if isinstance(content, str) and content.strip():
                final_text = content
                break
        return {"response": final_text or "No response generated.", "trace": messages}

    return invoke


def part_a_demo() -> dict[str, Any]:
    tools = [search_products, get_order_status, apply_coupon, get_store_hours]
    metadata = [inspect_tool(t) for t in tools]
    agent = create_agent(tools, llm=None)
    queries = [
        "Find running shoes under $140",
        "What is the status of order SS-4821 for user alex@sample.com?",
        "Apply coupon SUMMER20 to a $200 cart",
    ]
    outputs = [agent(q) for q in queries]
    return {"tool_metadata": metadata, "agent_outputs": outputs}

