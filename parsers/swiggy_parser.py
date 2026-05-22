"""
Swiggy email parser (food delivery only).
For Swiggy Instamart (grocery), see instamart_parser.py.

Known sender patterns:
  - noreply@swiggy.in
  - no-reply@swiggy.in

Known subject patterns:
  - "Your order has been placed"
  - "Swiggy Order Confirmed"
  - "Order #<ID> is on its way"
"""

import re
from typing import Optional, Dict, Any
from parsers.base_parser import BaseParser


class SwiggyParser(BaseParser):
    PLATFORM_NAME = "Swiggy"
    ORDER_TYPE = "Food"

    ORDER_ID_PATTERNS = [
        r'order\s*(?:id|#|no\.?)[:\s]*([A-Z0-9\-]+)',
        r'#([0-9]{7,})',
        r'swiggy\s+order\s+([A-Z0-9\-]+)',
    ]

    RESTAURANT_PATTERNS = [
        r'ordered from (.+?)[\.\n<,]',
        r'your order from (.+?) is',
        r'from (.+?) has been',
        r'restaurant[:\s]+(.+?)[\n<]',
    ]

    def can_parse(self, subject: str, sender: str, body_text: str) -> bool:
        # Distinguish from Instamart
        is_swiggy = any(s in sender.lower() for s in ["swiggy.in"]) or "swiggy" in subject.lower()
        is_instamart = "instamart" in subject.lower() or "instamart" in body_text.lower()
        return is_swiggy and not is_instamart

    def parse_order(self, message_id: str, subject: str, sender: str,
                    body_text: str, body_html: str, date_str: str) -> Optional[Dict[str, Any]]:
        try:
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

            if not restaurant and body_html:
                soup = self.get_soup(body_html)
                for tag in soup.find_all(["h1", "h2", "h3", "strong"]):
                    txt = tag.get_text(strip=True)
                    if txt and 3 < len(txt) < 80 and not any(w in txt.lower() for w in
                            ["swiggy", "order", "payment", "track", "placed", "confirm"]):
                        restaurant = txt
                        break

            amount = self.find_amount(combined)
            payment_method = self.find_payment_method(combined)

            payment_id = (
                self.find_first(r'payment\s*(?:id|ref(?:erence)?)[:\s]+([A-Z0-9]+)', combined) or
                self.find_first(r'transaction\s*(?:id|no)[:\s]+([A-Z0-9]+)', combined)
            )

            status = self.detect_cancellation(combined)

            address = (
                self.find_first(r'delivery\s+address[:\s]+(.+?)(?:\n|<)', combined) or
                self.find_first(r'deliver(?:ing)?\s+to[:\s]+(.+?)(?:\n|<)', combined)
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
            self.logger.error(f"Swiggy parse error [{message_id}]: {e}")
            return None
