from __future__ import annotations

from typing import Any, Callable

from .agent_core import create_agent
from .tools import (
    apply_coupon,
    cancel_order,
    check_inventory,
    get_order_status,
    get_product_details,
    get_recommendations,
    process_return,
    search_products,
    track_shipment,
)


def build_product_agent() -> Callable[[str], dict[str, Any]]:
    return create_agent(tools=[search_products, get_product_details, check_inventory, get_recommendations, apply_coupon], llm=None)


def build_order_agent() -> Callable[[str], dict[str, Any]]:
    return create_agent(tools=[get_order_status, cancel_order, track_shipment, process_return], llm=None)


def keyword_router(query: str) -> str:
    order_keywords = ["order", "shipment", "track", "cancel", "return", "refund", "delivery"]
    product_keywords = ["product", "search", "inventory", "recommend", "sneaker", "shoe", "coupon"]
    lowered = query.lower()
    order_hits = sum(1 for k in order_keywords if k in lowered)
    product_hits = sum(1 for k in product_keywords if k in lowered)
    if order_hits > product_hits:
        return "order"
    return "product"


def orchestrate(query: str) -> dict[str, Any]:
    product_agent = build_product_agent()
    order_agent = build_order_agent()
    route = keyword_router(query)
    if route == "order":
        result = order_agent(query)
        return {"agent_used": "order_agent", "route": route, "result": result}

    if "order" in query.lower() and "inventory" in query.lower():
        fallback = "Ambiguous query routed to product_agent by default. Add order id for precise order actions."
        result = product_agent(query + " " + fallback)
        return {"agent_used": "product_agent", "route": route, "fallback": fallback, "result": result}

    result = product_agent(query)
    return {"agent_used": "product_agent", "route": route, "result": result}

