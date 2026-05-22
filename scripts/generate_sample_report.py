"""
Generates realistic sample order data for demo/testing purposes.
Run directly to create a sample Excel report without Gmail access.

Usage: python scripts/generate_sample_report.py
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import random
from datetime import datetime, timedelta


def generate_sample_orders(n: int = 80):
    """Generate n realistic synthetic orders across all platforms."""
    platforms = [
        ("Zomato",           "Food",    ["Burger King", "McDonald's", "Domino's", "KFC", "Pizza Hut", "Subway"]),
        ("Swiggy",           "Food",    ["Behrouz Biryani", "Faasos", "Chinese Wok", "Box8", "FreshMenu"]),
        ("Swiggy Instamart", "Grocery", ["Swiggy Instamart", "Instamart Store"]),
        ("Blinkit",          "Grocery", ["Blinkit", "Blinkit Dark Store"]),
        ("Zepto",            "Grocery", ["Zepto Hub", "Zepto Store"]),
    ]

    payment_methods = ["UPI", "Credit Card", "Debit Card", "Wallet", "COD"]
    statuses = ["Confirmed"] * 15 + ["Cancelled"] * 2 + ["Refunded"] * 1

    orders = []
    base_date = datetime(2024, 1, 1)

    for i in range(n):
        platform, order_type, stores = random.choice(platforms)
        days_offset = random.randint(0, 365)
        order_date = base_date + timedelta(days=days_offset, hours=random.randint(9, 23),
                                            minutes=random.choice([0, 15, 30, 45]))

        if order_type == "Food":
            amount = round(random.uniform(150, 800), 2)
        else:
            amount = round(random.uniform(200, 2000), 2)

        orders.append({
            "message_id":       f"sample_{i:04d}",
            "platform":         platform,
            "order_id":         f"{platform[:2].upper()}{random.randint(10000000, 99999999)}",
            "payment_id":       f"TXN{random.randint(100000000, 999999999)}",
            "payment_method":   random.choice(payment_methods),
            "amount":           amount,
            "currency":         "INR",
            "order_date":       order_date.strftime("%Y-%m-%d %H:%M:%S"),
            "restaurant_store": random.choice(stores),
            "order_type":       order_type,
            "delivery_address": random.choice([
                "42 Park Street, Kolkata 700016",
                "Salt Lake Sector V, Kolkata 700091",
                "New Alipore, Kolkata 700053",
            ]),
            "status":           random.choice(statuses),
            "raw_subject":      f"Your {platform} order is confirmed",
            "raw_snippet":      f"Order from {random.choice(stores)} confirmed",
        })

    return orders


if __name__ == "__main__":
    from reports import ExcelReportGenerator, CSVExporter

    print("🎲 Generating sample order data...")
    orders = generate_sample_orders(80)

    print(f"📊 Creating Excel report with {len(orders)} sample orders...")
    path = ExcelReportGenerator().generate(orders, filename="sample_report.xlsx")
    print(f"✅ Excel report: {path}")

    print("📤 Exporting CSVs...")
    files = CSVExporter().export_all(orders)
    print(f"✅ {len(files)} CSV files created.")

    print("\nDone! Check the reports/ and exports/ directories.")
