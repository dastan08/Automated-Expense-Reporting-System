"""
Central configuration module.
Loads environment variables from .env and exposes typed settings.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


class Settings:
    # Paths
    BASE_DIR: Path = BASE_DIR
    CREDENTIALS_PATH: Path = BASE_DIR / os.getenv("GOOGLE_CREDENTIALS_PATH", "config/credentials.json")
    DB_PATH: Path = BASE_DIR / os.getenv("DB_PATH", "data/orders.db")
    REPORTS_DIR: Path = BASE_DIR / os.getenv("REPORTS_DIR", "reports")
    EXPORTS_DIR: Path = BASE_DIR / os.getenv("EXPORTS_DIR", "exports")
    LOGS_DIR: Path = BASE_DIR / os.getenv("LOGS_DIR", "logs")

    # Gmail
    SCOPES: list = [os.getenv("GMAIL_SCOPES", "https://www.googleapis.com/auth/gmail.readonly")]

    # Behavior
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    MAX_EMAILS: int = int(os.getenv("MAX_EMAILS", "500"))
    FETCH_FROM_DATE: str = os.getenv("FETCH_FROM_DATE", "")
    SCHEDULE_CRON: str = os.getenv("SCHEDULE_CRON", "0 8 * * *")

    # Platforms
    ENABLED_PLATFORMS: list = [
        p.strip() for p in os.getenv("ENABLED_PLATFORMS", "zomato,swiggy,instamart,blinkit,zepto").split(",")
    ]

    # Platform email sender patterns (used for Gmail search queries)
    PLATFORM_SENDERS = {
        "zomato":    ["noreply@zomato.com", "orders@zomato.com", "support@zomato.com"],
        "swiggy":    ["noreply@swiggy.in", "orders@swiggy.in", "no-reply@swiggy.in"],
        "instamart": ["noreply@swiggy.in", "instamart@swiggy.in"],
        "blinkit":   ["noreply@blinkit.com", "orders@blinkit.com", "hello@blinkit.com", "noreply@grofers.com"],
        "zepto":     ["noreply@zepto.app", "orders@zepto.app", "support@zepto.app", "noreply@zeptonow.com", "no-reply@razorpay.com"],
    }

    # Platform Gmail search subjects / keywords
    PLATFORM_KEYWORDS = {
        "zomato":    ["zomato", "order confirmed", "your order from"],
        "swiggy":    ["swiggy", "order placed", "order confirmed"],
        "instamart": ["instamart", "grocery order", "swiggy instamart"],
        "blinkit":   ["blinkit", "grofers", "order delivered", "blinkit order"],
        "zepto":     ["zepto", "zepto order", "order confirmation",  "ZEPTO MARKETPLACE"],
    }

    @classmethod
    def ensure_dirs(cls):
        """Create all necessary directories."""
        for d in [cls.REPORTS_DIR, cls.EXPORTS_DIR, cls.LOGS_DIR, cls.DB_PATH.parent]:
            d.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()
