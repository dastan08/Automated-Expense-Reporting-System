"""
Unit tests for all platform parsers.
Uses synthetic email content — no real Gmail access needed.

Run with: python -m pytest tests/ -v
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
from parsers.zomato_parser import ZomatoParser
from parsers.swiggy_parser import SwiggyParser
from parsers.instamart_parser import InstamartParser
from parsers.blinkit_parser import BlinkitParser
from parsers.zepto_parser import ZeptoParser
from parsers.base_parser import BaseParser


# ── Fixtures ─────────────────────────────────────────────────────────────────

ZOMATO_EMAIL = {
    "subject": "Your order from Burger King is confirmed! Order #12345678",
    "sender":  "noreply@zomato.com",
    "html": """
        <html><body>
        <h2>Burger King</h2>
        <p>Your order <strong>#12345678</strong> has been confirmed.</p>
        <p>Total Amount: ₹345.00</p>
        <p>Paid via UPI (Google Pay)</p>
        <p>Transaction ID: TXN9876543210</p>
        <p>Delivering to: 42 Park Street, Kolkata 700016</p>
        </body></html>
    """,
    "text":    "Your order #12345678 from Burger King. Total: ₹345.00. Paid via GPay.",
    "date":    "Mon, 01 Jan 2024 12:30:00 +0530",
    "msg_id":  "zomato_test_001",
}

SWIGGY_EMAIL = {
    "subject": "Order Placed! Your Swiggy order from Pizza Hut",
    "sender":  "noreply@swiggy.in",
    "html": """
        <html><body>
        <h1>Pizza Hut</h1>
        <p>Order ID: SW987654321</p>
        <p>Grand Total: ₹520.00</p>
        <p>Payment Method: Credit Card</p>
        <p>Delivery Address: MG Road, Bangalore 560001</p>
        </body></html>
    """,
    "text":    "Swiggy order SW987654321 from Pizza Hut. Total ₹520. Credit Card.",
    "date":    "Tue, 15 Feb 2024 19:45:00 +0530",
    "msg_id":  "swiggy_test_001",
}

INSTAMART_EMAIL = {
    "subject": "Your Swiggy Instamart order is confirmed",
    "sender":  "noreply@swiggy.in",
    "html": """
        <html><body>
        <p>Instamart Order #IM123456</p>
        <p>Total: ₹890.00</p>
        <p>UPI Payment</p>
        </body></html>
    """,
    "text":    "Swiggy Instamart order IM123456. Total ₹890. UPI.",
    "date":    "Wed, 20 Mar 2024 10:15:00 +0530",
    "msg_id":  "instamart_test_001",
}

BLINKIT_EMAIL = {
    "subject": "Your Blinkit order is confirmed!",
    "sender":  "noreply@blinkit.com",
    "html": """
        <html><body>
        <p>Order #BL567890</p>
        <p>Amount Paid: ₹1,234.00</p>
        <p>Debit Card</p>
        <p>Transaction ID: BLKTXN111222</p>
        </body></html>
    """,
    "text":    "Blinkit order BL567890. Amount ₹1,234. Debit Card.",
    "date":    "Thu, 11 Apr 2024 14:00:00 +0530",
    "msg_id":  "blinkit_test_001",
}

ZEPTO_EMAIL = {
    "subject": "Zepto Order Confirmed! #ZPT999",
    "sender":  "noreply@zepto.app",
    "html": """
        <html><body>
        <p>Order ID: ZPT999888</p>
        <p>Total: ₹456.00</p>
        <p>UPI (PhonePe)</p>
        </body></html>
    """,
    "text":    "Zepto order ZPT999888. Total ₹456. PhonePe.",
    "date":    "Fri, 05 May 2024 08:30:00 +0530",
    "msg_id":  "zepto_test_001",
}


# ── Zomato ────────────────────────────────────────────────────────────────────

class TestZomatoParser:
    def setup_method(self):
        self.parser = ZomatoParser()

    def test_can_parse_by_sender(self):
        assert self.parser.can_parse("", "noreply@zomato.com", "") is True

    def test_can_parse_by_subject(self):
        assert self.parser.can_parse("Zomato order confirmed", "", "") is True

    def test_cannot_parse_unrelated(self):
        assert self.parser.can_parse("Bank Statement", "bank@sbi.co.in", "Your account") is False

    def test_parse_order_returns_dict(self):
        e = ZOMATO_EMAIL
        order = self.parser.parse_order(e["msg_id"], e["subject"], e["sender"],
                                         e["text"], e["html"], e["date"])
        assert order is not None
        assert isinstance(order, dict)

    def test_platform_name(self):
        e = ZOMATO_EMAIL
        order = self.parser.parse_order(e["msg_id"], e["subject"], e["sender"],
                                         e["text"], e["html"], e["date"])
        assert order["platform"] == "Zomato"

    def test_amount_extracted(self):
        e = ZOMATO_EMAIL
        order = self.parser.parse_order(e["msg_id"], e["subject"], e["sender"],
                                         e["text"], e["html"], e["date"])
        assert order["amount"] == 345.0

    def test_payment_method_upi(self):
        e = ZOMATO_EMAIL
        order = self.parser.parse_order(e["msg_id"], e["subject"], e["sender"],
                                         e["text"], e["html"], e["date"])
        assert order["payment_method"] == "UPI"

    def test_order_type_food(self):
        e = ZOMATO_EMAIL
        order = self.parser.parse_order(e["msg_id"], e["subject"], e["sender"],
                                         e["text"], e["html"], e["date"])
        assert order["order_type"] == "Food"


# ── Swiggy ────────────────────────────────────────────────────────────────────

class TestSwiggyParser:
    def setup_method(self):
        self.parser = SwiggyParser()

    def test_can_parse(self):
        assert self.parser.can_parse("Swiggy Order Placed", "noreply@swiggy.in", "") is True

    def test_does_not_match_instamart(self):
        """SwiggyParser should NOT match Instamart emails."""
        assert self.parser.can_parse("Swiggy Instamart order", "noreply@swiggy.in",
                                      "instamart grocery order") is False

    def test_parse_order(self):
        e = SWIGGY_EMAIL
        order = self.parser.parse_order(e["msg_id"], e["subject"], e["sender"],
                                         e["text"], e["html"], e["date"])
        assert order is not None
        assert order["platform"] == "Swiggy"
        assert order["amount"] == 520.0

    def test_credit_card_payment(self):
        e = SWIGGY_EMAIL
        order = self.parser.parse_order(e["msg_id"], e["subject"], e["sender"],
                                         e["text"], e["html"], e["date"])
        assert order["payment_method"] == "Credit Card"


# ── Instamart ─────────────────────────────────────────────────────────────────

class TestInstamartParser:
    def setup_method(self):
        self.parser = InstamartParser()

    def test_can_parse_instamart(self):
        assert self.parser.can_parse("Swiggy Instamart order", "noreply@swiggy.in", "instamart") is True

    def test_grocery_order_type(self):
        e = INSTAMART_EMAIL
        order = self.parser.parse_order(e["msg_id"], e["subject"], e["sender"],
                                         e["text"], e["html"], e["date"])
        assert order["order_type"] == "Grocery"

    def test_amount(self):
        e = INSTAMART_EMAIL
        order = self.parser.parse_order(e["msg_id"], e["subject"], e["sender"],
                                         e["text"], e["html"], e["date"])
        assert order["amount"] == 890.0


# ── Blinkit ───────────────────────────────────────────────────────────────────

class TestBlinkitParser:
    def setup_method(self):
        self.parser = BlinkitParser()

    def test_can_parse_by_sender(self):
        assert self.parser.can_parse("", "noreply@blinkit.com", "") is True

    def test_can_parse_grofers_legacy(self):
        assert self.parser.can_parse("", "noreply@grofers.com", "") is True

    def test_parse_order(self):
        e = BLINKIT_EMAIL
        order = self.parser.parse_order(e["msg_id"], e["subject"], e["sender"],
                                         e["text"], e["html"], e["date"])
        assert order is not None
        assert order["platform"] == "Blinkit"
        assert order["amount"] == 1234.0

    def test_debit_card_payment(self):
        e = BLINKIT_EMAIL
        order = self.parser.parse_order(e["msg_id"], e["subject"], e["sender"],
                                         e["text"], e["html"], e["date"])
        assert order["payment_method"] == "Debit Card"


# ── Zepto ─────────────────────────────────────────────────────────────────────

class TestZeptoParser:
    def setup_method(self):
        self.parser = ZeptoParser()

    def test_can_parse(self):
        assert self.parser.can_parse("Zepto Order Confirmed", "noreply@zepto.app", "") is True

    def test_parse_order(self):
        e = ZEPTO_EMAIL
        order = self.parser.parse_order(e["msg_id"], e["subject"], e["sender"],
                                         e["text"], e["html"], e["date"])
        assert order is not None
        assert order["platform"] == "Zepto"
        assert order["amount"] == 456.0

    def test_grocery_type(self):
        e = ZEPTO_EMAIL
        order = self.parser.parse_order(e["msg_id"], e["subject"], e["sender"],
                                         e["text"], e["html"], e["date"])
        assert order["order_type"] == "Grocery"


# ── Base parser utilities ─────────────────────────────────────────────────────

class TestBaseParserUtils:
    def setup_method(self):
        self.parser = ZomatoParser()  # Use any concrete parser

    def test_find_amount_rupee_symbol(self):
        assert self.parser.find_amount("Total: ₹1,234.56") == 1234.56

    def test_find_amount_rs(self):
        assert self.parser.find_amount("Amount: Rs. 450") == 450.0

    def test_find_amount_inr(self):
        assert self.parser.find_amount("INR 2000") == 2000.0

    def test_find_amount_none(self):
        assert self.parser.find_amount("No amount here") is None

    def test_payment_upi(self):
        assert self.parser.find_payment_method("Paid via UPI") == "UPI"

    def test_payment_gpay(self):
        assert self.parser.find_payment_method("Google Pay") == "UPI"

    def test_payment_credit_card(self):
        assert self.parser.find_payment_method("credit card used") == "Credit Card"

    def test_payment_cod(self):
        assert self.parser.find_payment_method("Cash on Delivery") == "COD"

    def test_detect_cancelled(self):
        assert self.parser.detect_cancellation("Your order has been cancelled") == "Cancelled"

    def test_detect_refunded(self):
        assert self.parser.detect_cancellation("Refund initiated for your order") == "Refunded"

    def test_detect_confirmed(self):
        assert self.parser.detect_cancellation("Order confirmed and on the way") == "Confirmed"

    def test_html_to_text(self):
        html = "<html><body><h1>Hello</h1><p>World</p></body></html>"
        text = BaseParser.html_to_text(html)
        assert "Hello" in text
        assert "World" in text

    def test_parse_date_rfc2822(self):
        result = BaseParser.parse_date("Mon, 01 Jan 2024 12:30:00 +0530")
        assert "2024-01-01" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
