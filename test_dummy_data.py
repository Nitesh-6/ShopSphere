#!/usr/bin/env python3
"""
Test script to showcase all the dummy data in ShopSphere basic agent.
Run this to verify the data is working correctly.
"""

import os
import sys
from pathlib import Path

# Add src to path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from shopsphere.tools import search_products, get_order_status, apply_coupon, get_store_hours


def test_products():
    """Test product search with different categories."""
    print("\n" + "="*60)
    print("TEST 1: Product Search")
    print("="*60)
    
    # Test shoes
    print("\n📍 Searching for running shoes under $150:")
    result = search_products.invoke({"query": "running shoes", "category": "shoes", "max_price": 150.0})
    for item in result["items"]:
        print(f"  - {item['name']} ({item['sku']}): ${item['price']:.2f}")
    
    # Test electronics
    print("\n📍 Searching for electronics under $200:")
    result = search_products.invoke({"query": "headphones watch", "category": "electronics", "max_price": 200.0})
    for item in result["items"]:
        print(f"  - {item['name']} ({item['sku']}): ${item['price']:.2f}")


def test_orders():
    """Test order status lookup."""
    print("\n" + "="*60)
    print("TEST 2: Order Status Lookup")
    print("="*60)
    
    test_orders_ids = ["SS-4821", "SS-4822", "SS-4823", "SS-4824", "SS-4825", "CC-4821"]
    
    for order_id in test_orders_ids:
        result = get_order_status.invoke({"order_id": order_id, "customer_email": "customer@shopsphere.com"})
        status_icon = {
            "IN_TRANSIT": "📦",
            "DELIVERED": "✅",
            "PROCESSING": "⏳",
            "SHIPPED": "🚚",
            "CANCELLED": "❌",
        }.get(result.get("status"), "❓")
        
        print(f"\n{status_icon} Order {order_id}:")
        print(f"   Status: {result.get('status')}")
        print(f"   Items: {result.get('items', 'N/A')}")
        print(f"   ETA: {result.get('eta', 'N/A')}")


def test_coupons():
    """Test coupon application."""
    print("\n" + "="*60)
    print("TEST 3: Coupon Application")
    print("="*60)
    
    test_coupons = ["SUMMER20", "WELCOME10", "SPRING15", "MEGA25", "FIRST50", "INVALID"]
    cart_total = 200.0
    
    print(f"\nCart Total: ${cart_total:.2f}")
    print("\nTesting coupons:")
    
    for coupon in test_coupons:
        result = apply_coupon.invoke({"code": coupon, "cart_total": cart_total})
        if result.get("valid"):
            print(
                f"  ✅ {coupon:15} - {result.get('description', 'Discount'):30} "
                f"Save: ${result['discount']:.2f} → Final: ${result['final_total']:.2f}"
            )
        else:
            print(f"  ❌ {coupon:15} - Invalid coupon")


def test_stores():
    """Test store hours lookup."""
    print("\n" + "="*60)
    print("TEST 4: Store Hours")
    print("="*60)
    
    test_locations = ["Bangalore", "Delhi", "Mumbai", "Hyderabad", "Pune", "Kolkata", "Chennai"]
    
    for location in test_locations:
        result = get_store_hours.invoke({"location": location})
        if result.get("found", False):
            print(
                f"\n🏪 {result['location']:15} "
                f"| Weekdays: {result['weekday']:12} | Weekends: {result['weekend']:12} | {result['phone']}"
            )
        else:
            print(f"\n❌ {location:15} - Store not found")


if __name__ == "__main__":
    print("\n" + "🛍️ "*10)
    print("ShopSphere Dummy Data Test Suite")
    print("🛍️ "*10)
    
    try:
        test_products()
        test_orders()
        test_coupons()
        test_stores()
        
        print("\n" + "="*60)
        print("✅ All tests completed successfully!")
        print("="*60 + "\n")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)
