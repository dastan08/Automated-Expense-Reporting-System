"""
SQLite database layer for caching parsed orders and tracking processed emails.
Prevents duplicate parsing of already-fetched emails.
"""

import sqlite3
import json
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

from config.settings import settings
from config.logger import get_logger

logger = get_logger(__name__)


class Database:
    """Manages SQLite connection and schema for order storage."""

    def __init__(self, db_path: Path = None):
        self.db_path = db_path or settings.DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row  # Access rows as dicts
        conn.execute("PRAGMA journal_mode=WAL")  # Better concurrent access
        return conn

    def _init_schema(self):
        """Create tables if they don't exist."""
        with self._connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS processed_emails (
                    message_id     TEXT PRIMARY KEY,
                    platform       TEXT,
                    processed_at   TEXT,
                    status         TEXT  -- 'success', 'skipped', 'error'
                );

                CREATE TABLE IF NOT EXISTS orders (
                    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
                    message_id          TEXT UNIQUE,
                    platform            TEXT NOT NULL,
                    order_id            TEXT,
                    payment_id          TEXT,
                    payment_method      TEXT,
                    amount              REAL,
                    currency            TEXT DEFAULT 'INR',
                    order_date          TEXT,
                    restaurant_store    TEXT,
                    order_type          TEXT,  -- Food / Grocery / Subscription
                    delivery_address    TEXT,
                    status              TEXT,  -- Confirmed / Cancelled / Refunded
                    raw_subject         TEXT,
                    raw_snippet         TEXT,
                    extra               TEXT,  -- JSON for any extra fields
                    created_at          TEXT DEFAULT (datetime('now'))
                );

                CREATE INDEX IF NOT EXISTS idx_orders_platform  ON orders(platform);
                CREATE INDEX IF NOT EXISTS idx_orders_date      ON orders(order_date);
                CREATE INDEX IF NOT EXISTS idx_orders_order_id  ON orders(order_id);
            """)
        logger.debug("Database schema initialized.")

    # ------------------------------------------------------------------ #
    #  Processed emails tracking
    # ------------------------------------------------------------------ #

    def is_email_processed(self, message_id: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM processed_emails WHERE message_id = ?", (message_id,)
            ).fetchone()
            return row is not None

    def mark_email_processed(self, message_id: str, platform: str, status: str = "success"):
        with self._connect() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO processed_emails (message_id, platform, processed_at, status)
                   VALUES (?, ?, ?, ?)""",
                (message_id, platform, datetime.utcnow().isoformat(), status)
            )

    # ------------------------------------------------------------------ #
    #  Order CRUD
    # ------------------------------------------------------------------ #

    def insert_order(self, order: Dict[str, Any]) -> bool:
        """Insert an order, skip if duplicate (same message_id). Returns True if inserted."""
        extra = {k: v for k, v in order.items() if k not in {
            "message_id", "platform", "order_id", "payment_id", "payment_method",
            "amount", "currency", "order_date", "restaurant_store", "order_type",
            "delivery_address", "status", "raw_subject", "raw_snippet"
        }}
        try:
            with self._connect() as conn:
                conn.execute("""
                    INSERT OR IGNORE INTO orders
                        (message_id, platform, order_id, payment_id, payment_method,
                         amount, currency, order_date, restaurant_store, order_type,
                         delivery_address, status, raw_subject, raw_snippet, extra)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """, (
                    order.get("message_id"),
                    order.get("platform"),
                    order.get("order_id"),
                    order.get("payment_id"),
                    order.get("payment_method"),
                    order.get("amount"),
                    order.get("currency", "INR"),
                    order.get("order_date"),
                    order.get("restaurant_store"),
                    order.get("order_type"),
                    order.get("delivery_address"),
                    order.get("status", "Confirmed"),
                    order.get("raw_subject"),
                    order.get("raw_snippet"),
                    json.dumps(extra) if extra else None,
                ))
            return True
        except Exception as e:
            logger.error(f"DB insert error: {e} | order: {order.get('order_id')}")
            return False

    def get_all_orders(self) -> List[Dict]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM orders ORDER BY order_date DESC").fetchall()
            return [dict(r) for r in rows]

    def get_orders_by_platform(self, platform: str) -> List[Dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM orders WHERE platform = ? ORDER BY order_date DESC", (platform,)
            ).fetchall()
            return [dict(r) for r in rows]

    def get_stats(self) -> Dict:
        with self._connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
            platforms = conn.execute(
                "SELECT platform, COUNT(*), SUM(amount) FROM orders GROUP BY platform"
            ).fetchall()
            return {
                "total_orders": total,
                "by_platform": [{"platform": r[0], "count": r[1], "total": r[2]} for r in platforms],
            }


# Singleton instance
db = Database()
