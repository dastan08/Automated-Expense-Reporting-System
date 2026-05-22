"""
Zomato email parser.
Handles order confirmation, invoice, and payment emails from Zomato.

Known sender patterns:
  - noreply@zomato.com
  - orders@zomato.com

Known subject patterns:
  - "Your order from <Restaurant> is confirmed"
  - "Order #<ID> placed"
  - "Invoice for your Zomato order"
  - "Your Zomato order has been delivered"
"""

import re
from typing import Optional, Dict, Any
from parsers.base_parser import BaseParser


class ZomatoParser(BaseParser):
    PLATFORM_NAME = "Zomato"
    ORDER_TYPE = "Food"

    # Zomato-specific regex patterns
    ORDER_ID_PATTERNS = [
        r'order\s*#?\s*([A-Z0-9\-]+)',
        r'order\s+id[:\s]+([A-Z0-9\-]+)',
        r'#([0-9]{6,})',
    ]

    RESTAURANT_PATTERNS = [
        r'your order from (.+?) is',
        r'order from (.+?) has',
        r'ordered from (.+?)[\.\n<]',
        r'restaurant[:\s]+(.+?)[\n<]',
    ]

    def can_parse(self, subject: str, sender: str, body_text: str) -> bool:
        sender_match = any(s in sender.lower() for s in ["zomato.com"])
        subject_match = "zomato" in subject.lower()
        body_match = "zomato" in body_text.lower()
        return sender_match or subject_match or body_match

    def parse_order(self, message_id: str, subject: str, sender: str,
                    body_text: str, body_html: str, date_str: str) -> Optional[Dict[str, Any]]:
        try:
            # Use HTML for richer extraction, fall back to plain text
            text = self.html_to_text(body_html) if body_html else body_text
            combined = f"{subject} {text}"

            order_id = None
            for pattern in self.ORDER_ID_PATTERNS:
                order_id = self.find_first(pattern, combined)
                if order_id:
                    break

            restaurant = None
            for pattern in self.RESTAURANT_PATTERNS:
                restaurant = self.find_first(pattern, combined)
                if restaurant:
                    restaurant = self.clean_text(restaurant)
                    break

            # Try HTML for restaurant from structured data
            if not restaurant and body_html:
                soup = self.get_soup(body_html)
                # Zomato often puts restaurant name in bold/h2/h3
                for tag in soup.find_all(["h2", "h3", "strong", "b"]):
                    txt = tag.get_text(strip=True)
                    if txt and 3 < len(txt) < 80 and not any(w in txt.lower() for w in
                            ["zomato", "order", "payment", "invoice", "track", "view", "delivery"]):
                        restaurant = txt
                        break

            amount = self.find_amount(combined)
            payment_method = self.find_payment_method(combined)

            # Zomato payment/transaction ID
            payment_id = (
                self.find_first(r'transaction\s*id[:\s]+([A-Z0-9]+)', combined) or
                self.find_first(r'payment\s*id[:\s]+([A-Z0-9]+)', combined) or
                self.find_first(r'txn\s*id[:\s]+([A-Z0-9]+)', combined)
            )

            status = self.detect_cancellation(combined)

            # Delivery address
            address = (
                self.find_first(r'deliver(?:ed|ing|y)?\s+to[:\s]+(.+?)(?:\n|<)', combined) or
                self.find_first(r'delivery address[:\s]+(.+?)(?:\n|<)', combined)
            )

            return self.build_order(
                message_id=message_id,
                order_id=order_id,
                payment_id=payment_id,
                payment_method=payment_method,
                amount=amount,
                order_date=self.parse_date(date_str),
                restaurant_store=restaurant,
                delivery_address=self.clean_text(address) if address else None,
                status=status,
                raw_subject=subject,
                raw_snippet=text[:200],
            )
        except Exception as e:
            self.logger.error(f"Zomato parse error [{message_id}]: {e}")
            return None
