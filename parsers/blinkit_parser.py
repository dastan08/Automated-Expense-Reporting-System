"""
Blinkit (formerly Grofers) grocery parser.

Known senders:
  - noreply@blinkit.com
  - orders@blinkit.com
  - noreply@grofers.com  (legacy)

Known subject patterns:
  - "Your Blinkit order is confirmed"
  - "Order delivered - Blinkit"
  - "Invoice #<ID>"
"""

import re
from typing import Optional, Dict, Any
from parsers.base_parser import BaseParser


class BlinkitParser(BaseParser):
    PLATFORM_NAME = "Blinkit"
    ORDER_TYPE = "Grocery"

    ORDER_ID_PATTERNS = [
        r'order\s*(?:id|#|no\.?)[:\s]*([A-Z0-9\-]+)',
        r'invoice\s*#([A-Z0-9\-]+)',
        r'blinkit\s+order\s+([A-Z0-9\-]+)',
        r'#([0-9]{6,})',
    ]

    def can_parse(self, subject: str, sender: str, body_text: str) -> bool:
        sender_match = any(s in sender.lower() for s in ["blinkit.com", "grofers.com"])
        keyword_match = "blinkit" in subject.lower() or "grofers" in subject.lower()
        body_match = "blinkit" in body_text.lower() or "grofers" in body_text.lower()
        return sender_match or keyword_match or body_match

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

            amount = self.find_amount(combined)
            payment_method = self.find_payment_method(combined)

            payment_id = (
                self.find_first(r'payment\s*(?:id|reference)[:\s]+([A-Z0-9]+)', combined) or
                self.find_first(r'transaction\s*(?:id|no)[:\s]+([A-Z0-9]+)', combined) or
                self.find_first(r'upi\s*(?:ref|transaction)[:\s]+([A-Z0-9]+)', combined)
            )

            # Blinkit dark store name
            store = (
                self.find_first(r'store[:\s]+(.+?)[\n<]', combined) or
                self.find_first(r'fulfilled by[:\s]+(.+?)[\n<]', combined) or
                "Blinkit"
            )

            status = self.detect_cancellation(combined)
            address = self.find_first(r'deliver(?:ed|y|ing)?\s+(?:to|address)[:\s]+(.+?)(?:\n|<)', combined)

            return self.build_order(
                message_id=message_id,
                order_id=order_id,
                payment_id=payment_id,
                payment_method=payment_method,
                amount=amount,
                order_date=self.parse_date(date_str),
                restaurant_store=self.clean_text(store),
                delivery_address=self.clean_text(address) if address else None,
                status=status,
                raw_subject=subject,
                raw_snippet=text[:200],
            )
        except Exception as e:
            self.logger.error(f"Blinkit parse error [{message_id}]: {e}")
            return None
