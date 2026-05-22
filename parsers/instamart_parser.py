"""
Swiggy Instamart grocery parser.
Instamart emails come from the same @swiggy.in domain but contain
'instamart' in subject/body and refer to grocery items.
"""

import re
from typing import Optional, Dict, Any
from parsers.base_parser import BaseParser


class InstamartParser(BaseParser):
    PLATFORM_NAME = "Swiggy Instamart"
    ORDER_TYPE = "Grocery"

    ORDER_ID_PATTERNS = [
        r'order\s*(?:id|#|no\.?)[:\s]*([A-Z0-9\-]+)',
        r'instamart\s+order\s+([A-Z0-9\-]+)',
        r'#([0-9]{7,})',
    ]

    def can_parse(self, subject: str, sender: str, body_text: str) -> bool:
        is_swiggy_sender = "swiggy.in" in sender.lower()
        has_instamart = (
            "instamart" in subject.lower() or
            "instamart" in body_text.lower() or
            "grocery" in subject.lower()
        )
        return is_swiggy_sender and has_instamart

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
                self.find_first(r'payment\s*(?:id|ref)[:\s]+([A-Z0-9]+)', combined) or
                self.find_first(r'transaction\s*(?:id|no)[:\s]+([A-Z0-9]+)', combined)
            )

            status = self.detect_cancellation(combined)

            # Instamart store name (usually "Swiggy Instamart" or a dark store)
            store = (
                self.find_first(r'store[:\s]+(.+?)[\n<]', combined) or
                "Swiggy Instamart"
            )

            address = self.find_first(r'delivery\s+address[:\s]+(.+?)(?:\n|<)', combined)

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
            self.logger.error(f"Instamart parse error [{message_id}]: {e}")
            return None
