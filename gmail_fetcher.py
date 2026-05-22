"""
Gmail email fetcher.
Builds search queries per platform and fetches + decodes email messages.
Tracks processed emails in the database to avoid re-parsing.
"""

import time
from typing import List, Dict, Any, Optional
from tqdm import tqdm

from gmail_auth import get_gmail_service
from database import db
from parsers import get_parser_for_email, PARSER_REGISTRY
from parsers.base_parser import BaseParser
from config.settings import settings
from config.logger import get_logger

logger = get_logger(__name__)


class GmailFetcher:
    """Fetches emails from Gmail and routes them to the right parser."""

    def __init__(self):
        self.service = get_gmail_service()

    def _build_query(self) -> str:
        """
        Build a Gmail search query covering all enabled platforms.
        Uses FROM: queries for known senders.
        """
        from_queries = []
        for platform, senders in settings.PLATFORM_SENDERS.items():
            if platform in settings.ENABLED_PLATFORMS:
                for sender in senders:
                    from_queries.append(f"from:{sender}")

        query = " OR ".join(from_queries)

        # Add date filter if configured
        if settings.FETCH_FROM_DATE:
            query += f" after:{settings.FETCH_FROM_DATE.replace('-', '/')}"

        logger.debug(f"Gmail query: {query}")
        return query

    def _fetch_message_ids(self, query: str) -> List[str]:
        """Paginate through Gmail search results and collect message IDs."""
        ids = []
        page_token = None
        max_results = settings.MAX_EMAILS or 500

        while True:
            params = {
                "userId": "me",
                "q": query,
                "maxResults": min(500, max_results - len(ids)),
            }
            if page_token:
                params["pageToken"] = page_token

            try:
                result = self.service.users().messages().list(**params).execute()
            except Exception as e:
                logger.error(f"Gmail list error: {e}")
                break

            messages = result.get("messages", [])
            ids.extend(m["id"] for m in messages)
            logger.info(f"Fetched {len(ids)} message IDs so far...")

            page_token = result.get("nextPageToken")
            if not page_token or (max_results and len(ids) >= max_results):
                break

        return ids

    def _fetch_message(self, msg_id: str) -> Optional[Dict]:
        """Fetch full message payload from Gmail API."""
        try:
            return self.service.users().messages().get(
                userId="me", id=msg_id, format="full"
            ).execute()
        except Exception as e:
            logger.error(f"Failed to fetch message {msg_id}: {e}")
            return None

    def _get_header(self, headers: List[Dict], name: str) -> str:
        """Extract a specific header value by name."""
        for h in headers:
            if h["name"].lower() == name.lower():
                return h["value"]
        return ""

    def fetch_and_parse(self) -> int:
        """
        Main method: fetch emails, parse orders, store in DB.
        Returns count of newly parsed orders.
        """
        query = self._build_query()
        logger.info("Fetching email IDs from Gmail...")
        message_ids = self._fetch_message_ids(query)
        logger.info(f"Found {len(message_ids)} emails matching platform queries.")

        # Filter out already-processed emails
        new_ids = [mid for mid in message_ids if not db.is_email_processed(mid)]
        logger.info(f"{len(new_ids)} new emails to process ({len(message_ids) - len(new_ids)} already cached).")

        parsed_count = 0

        for msg_id in tqdm(new_ids, desc="Parsing emails", unit="email"):
            msg = self._fetch_message(msg_id)
            if not msg:
                db.mark_email_processed(msg_id, "unknown", "error")
                continue

            headers = msg.get("payload", {}).get("headers", [])
            subject  = self._get_header(headers, "Subject")
            sender   = self._get_header(headers, "From")
            date_str = self._get_header(headers, "Date")
            snippet  = msg.get("snippet", "")

            # Decode email body
            plain_text, html_text = BaseParser.decode_gmail_message(msg.get("payload", {}))
            body_preview = plain_text or self.html_to_text_static(html_text)

            # Find the right parser
            parser = get_parser_for_email(subject, sender, body_preview)

            if not parser:
                logger.debug(f"No parser matched: '{subject}' from {sender}")
                db.mark_email_processed(msg_id, "unknown", "skipped")
                continue

            # Parse the order
            order = parser.parse_order(
                message_id=msg_id,
                subject=subject,
                sender=sender,
                body_text=plain_text,
                body_html=html_text,
                date_str=date_str,
            )

            if order:
                if db.insert_order(order):
                    parsed_count += 1
                    logger.info(
                        f"[{parser.PLATFORM_NAME}] Parsed order {order.get('order_id', 'N/A')} "
                        f"₹{order.get('amount', '?')} on {order.get('order_date', '?')}"
                    )
                db.mark_email_processed(msg_id, parser.PLATFORM_NAME, "success")
            else:
                db.mark_email_processed(msg_id, parser.PLATFORM_NAME, "skipped")

            # Be polite to Gmail API
            time.sleep(0.05)

        logger.info(f"Done. {parsed_count} new orders parsed and saved.")
        return parsed_count

    @staticmethod
    def html_to_text_static(html: str) -> str:
        from bs4 import BeautifulSoup
        if not html:
            return ""
        soup = BeautifulSoup(html, "lxml")
        return soup.get_text(separator=" ", strip=True)[:500]
