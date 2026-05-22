"""
Base parser class that all platform parsers inherit from.
Provides shared utilities: HTML parsing, regex helpers, text cleaning.
"""

import re
import base64
import email
import quopri
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional, Dict, Any, List
from bs4 import BeautifulSoup

from config.logger import get_logger


class BaseParser(ABC):
    """
    Abstract base class for all platform email parsers.
    Subclass and implement `parse_order()` for each platform.
    """

    PLATFORM_NAME: str = "unknown"
    ORDER_TYPE: str = "Food"  # Override to 'Grocery' etc.

    # Common payment method patterns
    PAYMENT_PATTERNS = [
        (r'\bUPI\b',                          "UPI"),
        (r'PhonePe|GPay|Google Pay|Paytm|BHIM', "UPI"),
        (r'credit\s*card',                    "Credit Card"),
        (r'debit\s*card',                     "Debit Card"),
        (r'wallet',                           "Wallet"),
        (r'cash\s*on\s*delivery|COD',         "COD"),
        (r'net\s*banking',                    "Net Banking"),
        (r'EMI',                              "EMI"),
    ]

    def __init__(self):
        self.logger = get_logger(f"parser.{self.PLATFORM_NAME}")

    # ------------------------------------------------------------------ #
    #  Abstract interface
    # ------------------------------------------------------------------ #

    @abstractmethod
    def can_parse(self, subject: str, sender: str, body_text: str) -> bool:
        """Return True if this parser can handle the given email."""
        ...

    @abstractmethod
    def parse_order(self, message_id: str, subject: str, sender: str,
                    body_text: str, body_html: str, date_str: str) -> Optional[Dict[str, Any]]:
        """
        Extract order data from email content.
        Returns a dict conforming to the unified schema, or None if not parseable.
        """
        ...

    # ------------------------------------------------------------------ #
    #  Gmail message decoding helpers
    # ------------------------------------------------------------------ #

    @staticmethod
    def decode_gmail_message(msg_payload: Dict) -> tuple[str, str]:
        """
        Recursively decode a Gmail message payload.
        Returns (plain_text, html_text).
        """
        plain_text = ""
        html_text = ""

        def _extract(part):
            nonlocal plain_text, html_text
            mime = part.get("mimeType", "")
            data = part.get("body", {}).get("data", "")

            if data:
                try:
                    decoded = base64.urlsafe_b64decode(data + "==").decode("utf-8", errors="replace")
                except Exception:
                    decoded = ""

                if mime == "text/plain":
                    plain_text += decoded
                elif mime == "text/html":
                    html_text += decoded

            # Recurse into nested parts
            for sub in part.get("parts", []):
                _extract(sub)

        _extract(msg_payload)
        return plain_text, html_text

    # ------------------------------------------------------------------ #
    #  Text extraction helpers
    # ------------------------------------------------------------------ #

    @staticmethod
    def html_to_text(html: str) -> str:
        """Strip HTML tags and return clean text."""
        if not html:
            return ""
        soup = BeautifulSoup(html, "lxml")
        # Remove script/style
        for tag in soup(["script", "style", "head"]):
            tag.decompose()
        return soup.get_text(separator=" ", strip=True)

    @staticmethod
    def get_soup(html: str) -> BeautifulSoup:
        return BeautifulSoup(html, "lxml")

    # ------------------------------------------------------------------ #
    #  Regex extraction helpers
    # ------------------------------------------------------------------ #

    @staticmethod
    def find_first(pattern: str, text: str, flags=re.IGNORECASE) -> Optional[str]:
        """Return the first capturing group match, or None."""
        m = re.search(pattern, text, flags)
        return m.group(1).strip() if m else None

    @staticmethod
    def find_amount(text: str) -> Optional[float]:
        """
        Extract a monetary amount from text.
        Handles: ₹1,234.56 | Rs. 450 | INR 200 | 1234.00
        """
        patterns = [
            r'(?:₹|Rs\.?|INR)\s*([\d,]+(?:\.\d{1,2})?)',
            r'(?:Total|Amount|Paid|Grand Total)[:\s]+(?:₹|Rs\.?|INR)?\s*([\d,]+(?:\.\d{1,2})?)',
            r'([\d,]+\.\d{2})\s*(?:INR|₹)',
        ]
        for pattern in patterns:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                try:
                    return float(m.group(1).replace(",", ""))
                except ValueError:
                    continue
        return None

    def find_payment_method(self, text: str) -> Optional[str]:
        """Detect payment method from email text."""
        for pattern, method in self.PAYMENT_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return method
        return None

    @staticmethod
    def parse_date(date_str: str) -> Optional[str]:
        """
        Parse various date formats into ISO 8601 (YYYY-MM-DD HH:MM:SS).
        """
        formats = [
            "%a, %d %b %Y %H:%M:%S %z",
            "%d %b %Y %H:%M:%S %z",
            "%Y-%m-%dT%H:%M:%S",
            "%d/%m/%Y %H:%M",
            "%B %d, %Y",
            "%d %B %Y",
        ]
        for fmt in formats:
            try:
                dt = datetime.strptime(date_str.strip(), fmt)
                return dt.strftime("%Y-%m-%d %H:%M:%S")
            except ValueError:
                continue

        # Try email.utils for RFC 2822 dates
        try:
            from email.utils import parsedate_to_datetime
            dt = parsedate_to_datetime(date_str)
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            pass

        return date_str  # Return raw if parsing fails

    @staticmethod
    def clean_text(text: str) -> str:
        """Normalize whitespace in text."""
        return re.sub(r'\s+', ' ', text).strip() if text else ""

    def detect_cancellation(self, text: str) -> str:
        """Return order status based on keywords."""
        text_lower = text.lower()
        if any(w in text_lower for w in ["cancelled", "canceled", "cancellation"]):
            return "Cancelled"
        if any(w in text_lower for w in ["refund", "refunded", "money back"]):
            return "Refunded"
        return "Confirmed"

    def build_order(self, **kwargs) -> Dict[str, Any]:
        """Build a normalized order dict with defaults."""
        return {
            "platform":          self.PLATFORM_NAME,
            "order_type":        self.ORDER_TYPE,
            "currency":          "INR",
            "status":            "Confirmed",
            "message_id":        None,
            "order_id":          None,
            "payment_id":        None,
            "payment_method":    None,
            "amount":            None,
            "order_date":        None,
            "restaurant_store":  None,
            "delivery_address":  None,
            "raw_subject":       None,
            "raw_snippet":       None,
            **kwargs,
        }
