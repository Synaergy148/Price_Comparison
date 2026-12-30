import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def get_mongodb_url() -> str:
    mongodb_url = os.getenv("MONGODB_URL") or os.getenv("MONGODB_URI")
    if not mongodb_url:
        raise RuntimeError(
            "MONGODB_URL (or MONGODB_URI) is required to start the API. "
            "Set it in Backend/.env (see Backend/.env.example)."
        )
    return mongodb_url


def get_database_name() -> str:
    return os.getenv("DATABASE_NAME", "PriceComparison")


def get_apify_api_token() -> str:
    return os.getenv("APIFY_API_TOKEN", "").strip()


def get_apify_actor_id() -> str:
    return os.getenv("APIFY_ACTOR_ID", "").strip()


def get_gmail_smtp_email() -> str:
    return os.getenv("GMAIL_SMTP_EMAIL", "").strip()


def get_gmail_app_password() -> str:
    # Gmail app passwords are often copied with spaces; normalize them.
    return os.getenv("GMAIL_APP_PASSWORD", "").replace(" ", "").strip()


def get_gmail_smtp_host() -> str:
    return os.getenv("GMAIL_SMTP_HOST", "smtp.gmail.com").strip()


def get_gmail_smtp_port() -> int:
    try:
        return int(os.getenv("GMAIL_SMTP_PORT", "587").strip())
    except ValueError:
        return 587


def get_email_provider() -> str:
    """Email delivery provider: resend (recommended for serverless) or smtp."""
    configured = os.getenv("EMAIL_PROVIDER", "").strip().casefold()
    if configured:
        return configured
    if get_resend_api_key():
        return "resend"
    return "smtp"


def get_resend_api_key() -> str:
    return os.getenv("RESEND_API_KEY", "").strip()


def get_email_from() -> str:
    return (
        os.getenv("EMAIL_FROM", "").strip()
        or get_gmail_smtp_email()
    )
