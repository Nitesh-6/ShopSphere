from __future__ import annotations

import inspect
import re
from typing import Any, Callable, get_type_hints

from langchain_core.tools import BaseTool
from langchain_core.tools import tool


def _parse_args_descriptions(docstring: str) -> dict[str, str]:
    args_descriptions: dict[str, str] = {}
    in_args = False
    for raw_line in docstring.splitlines():
        line = raw_line.strip()
        if line.startswith("Args:"):
            in_args = True
            continue
        if in_args and (line.startswith("Returns:") or line.startswith("Raises:")):
            break
        if in_args and ":" in line:
            name, desc = line.split(":", 1)
            args_descriptions[name.strip()] = desc.strip()
    return args_descriptions


def inspect_tool(func: Callable[..., Any] | BaseTool) -> dict[str, Any]:
    """Build a metadata object similar to LangChain's tool inspection."""
    if isinstance(func, BaseTool):
        schema = func.args_schema.model_json_schema() if func.args_schema else {"properties": {}}
        properties = schema.get("properties", {})
        required = set(schema.get("required", []))
        args_schema = {
            name: {
                "type": str(spec.get("type", "any")),
                "description": str(spec.get("description", "No description.")),
                "required": str(name in required),
            }
            for name, spec in properties.items()
        }
        return {
            "name": func.name,
            "description": func.description,
            "args_schema": args_schema,
            "fn": func,
        }

    docstring = inspect.getdoc(func) or ""
    summary = docstring.splitlines()[0] if docstring else ""
    type_hints = get_type_hints(func)
    signature = inspect.signature(func)
    arg_docs = _parse_args_descriptions(docstring)
    args_schema: dict[str, dict[str, str]] = {}

    for arg_name, parameter in signature.parameters.items():
        annotation = type_hints.get(arg_name, Any)
        args_schema[arg_name] = {
            "type": getattr(annotation, "__name__", str(annotation)),
            "description": arg_docs.get(arg_name, "No description."),
            "required": str(parameter.default is inspect.Signature.empty),
        }

    return {"name": func.__name__, "description": summary, "args_schema": args_schema, "fn": func}


@tool
def search_products(query: str, category: str, max_price: float) -> dict[str, Any]:
    """Search products in the local ShopSphere catalog.

    Args:
        query: Free-text product query entered by the customer.
        category: Product category filter such as shoes, electronics, apparel.
        max_price: Maximum acceptable price in USD.

    Returns:
        Dictionary containing filtered product matches and query context.
    """
    catalog = [
        # Running Shoes
        {"sku": "RUN-101", "name": "AeroRun Pro", "category": "shoes", "price": 129.99, "brand": "AeroTech"},
        {"sku": "RUN-102", "name": "StrideFlex", "category": "shoes", "price": 89.99, "brand": "FlexFit"},
        {"sku": "RUN-103", "name": "CloudWalk Ultra", "category": "shoes", "price": 159.99, "brand": "CloudTech"},
        {"sku": "RUN-104", "name": "SpeedDash Max", "category": "shoes", "price": 109.99, "brand": "SpeedCo"},
        {"sku": "RUN-105", "name": "GroundGrip Elite", "category": "shoes", "price": 99.99, "brand": "GripTech"},
        # Sports Shoes
        {"sku": "SPORT-201", "name": "BasketballPro", "category": "shoes", "price": 119.99, "brand": "SPort"},
        {"sku": "SPORT-202", "name": "TennisAce", "category": "shoes", "price": 109.99, "brand": "Racquet"},
        # Electronics
        {"sku": "EL-220", "name": "PulseBuds X", "category": "electronics", "price": 149.99, "brand": "PulseTech"},
        {"sku": "EL-221", "name": "SoundWave Pro", "category": "electronics", "price": 199.99, "brand": "AudioMax"},
        {"sku": "EL-222", "name": "FitWatch Elite", "category": "electronics", "price": 249.99, "brand": "WatchTech"},
        {"sku": "EL-223", "name": "SmartBand Plus", "category": "electronics", "price": 79.99, "brand": "BandTech"},
        # Apparel
        {"sku": "APP-301", "name": "AeroJacket Pro", "category": "apparel", "price": 89.99, "brand": "AeroWear"},
        {"sku": "APP-302", "name": "ComfortTee", "category": "apparel", "price": 34.99, "brand": "ComfortCo"},
        {"sku": "APP-303", "name": "PerformanceShorts", "category": "apparel", "price": 54.99, "brand": "SportWear"},
    ]
    lowered_query = query.lower()
    tokens = [token for token in re.findall(r"[a-zA-Z]+", lowered_query) if len(token) > 2]
    stopwords = {"find", "need", "show", "with", "under", "budget", "for", "the", "and"}
    useful_tokens = [token for token in tokens if token not in stopwords]

    def _matches(product: dict[str, Any]) -> bool:
        searchable = f"{product['name']} {product['sku']} {product['category']}".lower()
        if "trending" in lowered_query:
            return True
        if useful_tokens:
            return any(token in searchable for token in useful_tokens)
        return category.lower() in searchable

    results = [
        p
        for p in catalog
        if p["category"] == category.lower()
        and p["price"] <= max_price
        and _matches(p)
    ]
    return {"count": len(results), "items": results, "query": query, "category": category, "max_price": max_price}


@tool
def get_order_status(order_id: str, customer_email: str) -> dict[str, str]:
    """Fetch an order's fulfillment status from ShopSphere OMS.

    Args:
        order_id: ShopSphere order identifier (e.g. SS-4821).
        customer_email: Email associated with the order.

    Returns:
        Dictionary with order_id, status, and estimated delivery.
    """
    if not re.match(r"^[A-Z]{2}-\d{4}$", order_id):
        return {"order_id": order_id, "status": "NOT_FOUND", "eta": "unknown"}
    
    # Dummy order database with realistic data
    orders_db = {
        "SS-4821": {"status": "IN_TRANSIT", "eta": "2026-05-16", "items": "2x AeroRun Pro"},
        "SS-4822": {"status": "DELIVERED", "eta": "2026-05-12", "items": "1x PulseBuds X"},
        "SS-4823": {"status": "PROCESSING", "eta": "2026-05-17", "items": "1x CloudWalk Ultra, 1x ComfortTee"},
        "SS-4824": {"status": "SHIPPED", "eta": "2026-05-15", "items": "1x FitWatch Elite"},
        "SS-4825": {"status": "CANCELLED", "eta": "N/A", "items": "1x PerformanceShorts"},
        "CC-4821": {"status": "DELIVERED", "eta": "2026-05-11", "items": "1x AeroJacket Pro"},
    }
    
    order_info = orders_db.get(order_id)
    if not order_info:
        return {"order_id": order_id, "status": "NOT_FOUND", "eta": "unknown", "message": "Order not found in system"}
    
    masked_email = customer_email.split("@")[0][:2] + "***@" + customer_email.split("@")[-1]
    return {
        "order_id": order_id,
        "status": order_info["status"],
        "eta": order_info["eta"],
        "items": order_info["items"],
        "customer": masked_email
    }


@tool
def apply_coupon(code: str, cart_total: float) -> dict[str, Any]:
    """Apply a promo code and calculate discounted cart value.

    Args:
        code: Coupon code entered by the shopper.
        cart_total: Cart subtotal before discount.

    Returns:
        Dictionary with coupon validity, discount amount, and final total.
    """
    coupons = {
        "SUMMER20": {"discount": 0.20, "description": "Summer Sale - 20% off"},
        "WELCOME10": {"discount": 0.10, "description": "Welcome - 10% off"},
        "SPRING15": {"discount": 0.15, "description": "Spring Festival - 15% off"},
        "MEGA25": {"discount": 0.25, "description": "Mega Sale - 25% off"},
        "FIRST50": {"discount": 0.50, "description": "First Purchase - 50% off"},
        "LOYALTY5": {"discount": 0.05, "description": "Loyalty Member - 5% off"},
    }
    normalized = code.strip().upper()
    if normalized not in coupons:
        return {
            "valid": False,
            "code": normalized,
            "message": f"Coupon '{code}' is not valid. Try SUMMER20, WELCOME10, or SPRING15.",
            "final_total": cart_total
        }
    
    coupon_info = coupons[normalized]
    discount_rate = coupon_info["discount"]
    discount = round(cart_total * discount_rate, 2)
    final_total = round(cart_total - discount, 2)
    
    return {
        "valid": True,
        "code": normalized,
        "description": coupon_info["description"],
        "discount_rate": f"{discount_rate * 100:.0f}%",
        "discount": discount,
        "final_total": final_total
    }


@tool
def get_store_hours(location: str) -> dict[str, Any]:
    """Return ShopSphere store operating hours for a location.

    Args:
        location: City/location name of the requested store.

    Returns:
        Dictionary with weekday and weekend schedules.
    """
    stores = {
        "bangalore": {"weekday": "09:00-21:00", "weekend": "10:00-22:00", "phone": "080-1234-5678"},
        "delhi": {"weekday": "10:00-22:00", "weekend": "10:00-23:00", "phone": "011-1234-5678"},
        "mumbai": {"weekday": "09:30-21:30", "weekend": "10:00-22:30", "phone": "022-1234-5678"},
        "hyderabad": {"weekday": "09:00-21:00", "weekend": "10:00-22:00", "phone": "040-1234-5678"},
        "pune": {"weekday": "09:00-20:00", "weekend": "10:00-21:00", "phone": "020-1234-5678"},
        "kolkata": {"weekday": "10:00-20:00", "weekend": "10:00-21:00", "phone": "033-1234-5678"},
    }
    
    location_lower = location.strip().lower()
    store_info = stores.get(location_lower)
    
    if store_info:
        return {
            "location": location,
            "found": True,
            "weekday": store_info["weekday"],
            "weekend": store_info["weekend"],
            "phone": store_info["phone"]
        }
    else:
        available_stores = ", ".join(stores.keys())
        return {
            "location": location,
            "found": False,
            "message": f"Store not found. Available locations: {available_stores}"
        }


@tool
def get_product_details(sku: str) -> dict[str, Any]:
    """Fetch detailed attributes for a product SKU.

    Args:
        sku: Stock keeping unit value.

    Returns:
        Dictionary with SKU details for display and recommendation contexts.
    """
    products = {
        "RUN-101": {"title": "AeroRun Pro", "brand": "AeroTech", "material": "Mesh", "size_range": "6-13", "colors": "Black, White, Blue", "warranty": "12 months", "rating": "4.8/5"},
        "RUN-102": {"title": "StrideFlex", "brand": "FlexFit", "material": "Synthetic", "size_range": "5-14", "colors": "Red, Gray, Navy", "warranty": "6 months", "rating": "4.5/5"},
        "EL-220": {"title": "PulseBuds X", "brand": "PulseTech", "material": "Plastic, Silicone", "battery": "12 hours", "colors": "Black, White, Silver", "warranty": "24 months", "rating": "4.7/5"},
    }
    
    product = products.get(sku)
    if product:
        return {"sku": sku, "found": True, **product}
    else:
        return {"sku": sku, "found": False, "message": "Product not found"}


@tool
def check_inventory(sku: str, location: str) -> dict[str, Any]:
    """Check product inventory for a specific location.

    Args:
        sku: Stock keeping unit value.
        location: Warehouse or city identifier.

    Returns:
        Dictionary with available stock quantity.
    """
    inventory_db = {
        "RUN-101": {"bangalore": 15, "delhi": 8, "mumbai": 12, "hyderabad": 10},
        "RUN-102": {"bangalore": 25, "delhi": 18, "mumbai": 22, "hyderabad": 20},
        "EL-220": {"bangalore": 5, "delhi": 3, "mumbai": 7, "hyderabad": 4},
        "EL-221": {"bangalore": 2, "delhi": 1, "mumbai": 3, "hyderabad": 2},
    }
    
    location_lower = location.strip().lower()
    sku_upper = sku.strip().upper()
    
    if sku_upper in inventory_db:
        locations = inventory_db[sku_upper]
        if location_lower in locations:
            quantity = locations[location_lower]
            return {
                "sku": sku,
                "location": location,
                "in_stock": quantity > 0,
                "quantity": quantity,
                "status": "In Stock" if quantity > 5 else "Low Stock" if quantity > 0 else "Out of Stock"
            }
    
    return {
        "sku": sku,
        "location": location,
        "in_stock": False,
        "quantity": 0,
        "message": "Product or location not found in inventory"
    }


@tool
def get_recommendations(user_id: str) -> dict[str, list[str]]:
    """Generate personalized recommendations for a user.

    Args:
        user_id: User profile identifier.

    Returns:
        Dictionary with recommendation SKU list.
    """
    return {"user_id": user_id, "recommendations": ["RUN-101", "RUN-102", "EL-220"]}


@tool
def cancel_order(order_id: str, reason: str) -> dict[str, str]:
    """Cancel a submitted order if still eligible.

    Args:
        order_id: ShopSphere order identifier.
        reason: Reason supplied by the customer.

    Returns:
        Dictionary with cancellation result and state.
    """
    return {"order_id": order_id, "result": "CANCELLED", "reason": reason}


@tool
def track_shipment(tracking_number: str) -> dict[str, str]:
    """Track shipment using a logistics tracking number.

    Args:
        tracking_number: Carrier tracking reference.

    Returns:
        Dictionary with shipment state and latest checkpoint.
    """
    return {"tracking_number": tracking_number, "status": "Out for delivery", "checkpoint": "City Hub"}


@tool
def process_return(order_id: str, items: list[str]) -> dict[str, Any]:
    """Create a return request and provide RMA details.

    Args:
        order_id: Original order identifier.
        items: List of item SKUs requested for return.

    Returns:
        Dictionary with return authorization metadata.
    """
    return {"order_id": order_id, "items": items, "rma": "RMA-9982", "status": "CREATED"}

