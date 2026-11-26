"""MongoDB-backed scraping defaults shared by the settings UI and the executor.

The scraping settings are stored in the existing ``system_settings`` document
(``_id = "admin"``).  This module is the single server-side source of truth for
reading and normalizing those values; the frontend never supplies fallback
values for them.
"""

from datetime import datetime, timezone

SETTINGS_DOCUMENT_ID = "admin"

DEFAULT_SCRAPING_INTERVAL_MINUTES = 60
DEFAULT_REQUEST_TIMEOUT_SECONDS = 30
DEFAULT_RETRY_ATTEMPTS = 3
DEFAULT_CONCURRENT_JOBS = 2

SCRAPING_SETTINGS_DEFAULTS = {
    "scrapingIntervalMinutes": DEFAULT_SCRAPING_INTERVAL_MINUTES,
    "requestTimeoutSeconds": DEFAULT_REQUEST_TIMEOUT_SECONDS,
    "retryAttempts": DEFAULT_RETRY_ATTEMPTS,
    "concurrentJobs": DEFAULT_CONCURRENT_JOBS,
}

SCRAPING_SETTINGS_BOUNDS = {
    "scrapingIntervalMinutes": (1, 10080),
    "requestTimeoutSeconds": (1, 300),
    "retryAttempts": (0, 10),
    "concurrentJobs": (1, 20),
}

SCRAPING_SETTINGS_FIELDS = tuple(SCRAPING_SETTINGS_DEFAULTS)


def scraping_settings_from_document(document: dict | None) -> dict:
    """Normalize stored scraping values, tolerating older saved documents."""
    source = document or {}
    normalized: dict = {}
    for field in SCRAPING_SETTINGS_FIELDS:
        default = SCRAPING_SETTINGS_DEFAULTS[field]
        try:
            value = int(source.get(field, default))
        except (TypeError, ValueError):
            value = default
        minimum, maximum = SCRAPING_SETTINGS_BOUNDS[field]
        normalized[field] = min(max(value, minimum), maximum)
    return normalized


async def get_scraping_settings(database) -> dict:
    """Read the latest saved scraping settings from MongoDB."""
    collection = getattr(database, "system_settings", None)
    if collection is None:
        return dict(SCRAPING_SETTINGS_DEFAULTS)
    try:
        document = await collection.find_one({"_id": SETTINGS_DOCUMENT_ID})
    except Exception:
        return dict(SCRAPING_SETTINGS_DEFAULTS)
    return scraping_settings_from_document(document)


async def update_scraping_settings(database, changes: dict) -> dict:
    """Persist scraping settings on the shared admin settings document."""
    current = await get_scraping_settings(database)
    merged = {**current, **changes}
    normalized = scraping_settings_from_document(merged)
    updates = dict(normalized)
    updates["updatedAt"] = datetime.now(timezone.utc)
    await database.system_settings.update_one(
        {"_id": SETTINGS_DOCUMENT_ID},
        {"$set": updates},
        upsert=True,
    )
    return normalized


__all__ = [
    "SCRAPING_SETTINGS_BOUNDS",
    "SCRAPING_SETTINGS_DEFAULTS",
    "SCRAPING_SETTINGS_FIELDS",
    "SETTINGS_DOCUMENT_ID",
    "get_scraping_settings",
    "scraping_settings_from_document",
    "update_scraping_settings",
]
