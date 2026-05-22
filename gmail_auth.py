"""
Gmail API authentication using OAuth2.
Handles token creation, storage, and refresh automatically.

Setup:
1. Go to https://console.cloud.google.com/
2. Create a project → Enable Gmail API
3. Create OAuth 2.0 credentials (Desktop app)
4. Download credentials.json → place in config/
"""

import json
from pathlib import Path
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from config.settings import settings
from config.logger import get_logger

logger = get_logger(__name__)


def get_gmail_service():
    """
    Authenticate with Gmail API and return a service object.
    On first run, opens a browser window for OAuth consent.
    Subsequent runs use the cached token.
    """
    creds = None

  # Refresh or re-authenticate
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            logger.info("Refreshing expired OAuth token...")
            try:
                creds.refresh(Request())
            except Exception as e:
                logger.error(f"Token refresh failed: {e}. Re-authenticating...")
                creds = None

        if not creds:
            if not settings.CREDENTIALS_PATH.exists():
                raise FileNotFoundError(
                    f"credentials.json not found at {settings.CREDENTIALS_PATH}\n"
                    "Please download OAuth2 credentials from Google Cloud Console."
                )
            logger.info("Starting OAuth2 flow — browser will open for authorization...")
            flow = InstalledAppFlow.from_client_secrets_file(
                str(settings.CREDENTIALS_PATH), settings.SCOPES
            )
            creds = flow.run_local_server(port=0)

        

    try:
        service = build("gmail", "v1", credentials=creds)
        logger.info("Gmail API service initialized successfully.")
        return service
    except HttpError as e:
        logger.error(f"Failed to build Gmail service: {e}")
        raise
