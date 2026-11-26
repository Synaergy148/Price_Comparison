"""MongoDB-backed global execution slots for the scraping engine.

Concurrent Jobs is a system-wide setting, not a per-job field.  Each claimed
slot is a small runtime document in ``scraping_concurrency``; the atomic
``update_one`` claim prevents workers from exceeding the configured limit.
Settings themselves remain in the existing ``system_settings`` collection.
"""

from datetime import timedelta

from app.services.scraping_schedule import get_server_now, to_utc_iso
from app.services.scraping_settings import get_scraping_settings

CONCURRENCY_COLLECTION = "scraping_concurrency"
SLOT_ID_PREFIX = "scraping-slot-"
SLOT_EXPIRY_MARGIN_SECONDS = 60

FREE_SLOT = {
    "job_id": None,
    "run_token": None,
    "expires_at": None,
}


def _slot_id(index: int) -> str:
    return f"{SLOT_ID_PREFIX}{index}"


def _collection(database):
    return getattr(database, CONCURRENCY_COLLECTION, None)


async def _release_expired_slots(collection, now_iso: str) -> None:
    documents = await collection.find().to_list(length=None)
    for document in documents:
        expires_at = document.get("expires_at")
        if not document.get("job_id") or not isinstance(expires_at, str):
            continue
        if expires_at <= now_iso:
            await collection.update_one(
                {
                    "_id": document.get("_id"),
                    "job_id": document.get("job_id"),
                    "run_token": document.get("run_token"),
                },
                {"$set": dict(FREE_SLOT)},
            )


async def occupied_slot_count(database) -> int:
    """Return the number of live global scraping slots in use."""
    collection = _collection(database)
    if collection is None:
        return 0
    now, _server_time_used = await get_server_now(database)
    await _release_expired_slots(collection, to_utc_iso(now))
    documents = await collection.find({"job_id": {"$ne": None}}).to_list(length=None)
    return len(documents)


async def reserve_scraping_slot(
    database,
    job_id: str,
    run_token: str,
    lease_seconds: int,
) -> str | None:
    """Atomically claim one of the configured global slots, if available."""
    collection = _collection(database)
    if collection is None:
        return None

    settings = await get_scraping_settings(database)
    limit = int(settings["concurrentJobs"])
    now, _server_time_used = await get_server_now(database)
    await _release_expired_slots(collection, to_utc_iso(now))
    expires_at = to_utc_iso(
        now
        + timedelta(
            seconds=max(1, int(lease_seconds)) + SLOT_EXPIRY_MARGIN_SECONDS
        )
    )

    for index in range(limit):
        slot_id = _slot_id(index)
        if await collection.find_one({"_id": slot_id}) is None:
            try:
                await collection.insert_one({"_id": slot_id, **FREE_SLOT})
            except Exception:
                # Another worker created the same slot between the read and insert.
                pass
        claimed = await collection.update_one(
            {"_id": slot_id, "job_id": None},
            {
                "$set": {
                    "job_id": job_id,
                    "run_token": run_token,
                    "expires_at": expires_at,
                }
            },
        )
        if claimed.modified_count:
            return slot_id
    return None


async def renew_scraping_slot(
    database,
    slot_id: str | None,
    job_id: str,
    run_token: str,
    lease_seconds: int,
) -> bool:
    """Keep a claimed slot alive while its job heartbeat is healthy."""
    collection = _collection(database)
    if collection is None or not slot_id:
        return False
    now, _server_time_used = await get_server_now(database)
    expires_at = to_utc_iso(
        now
        + timedelta(
            seconds=max(1, int(lease_seconds)) + SLOT_EXPIRY_MARGIN_SECONDS
        )
    )
    result = await collection.update_one(
        {"_id": slot_id, "job_id": job_id, "run_token": run_token},
        {"$set": {"expires_at": expires_at}},
    )
    return result.matched_count == 1


async def release_scraping_slot(
    database,
    slot_id: str | None,
    job_id: str,
    run_token: str,
) -> None:
    """Return a slot to the global pool without releasing another run's slot."""
    collection = _collection(database)
    if collection is None or not slot_id:
        return
    await collection.update_one(
        {"_id": slot_id, "job_id": job_id, "run_token": run_token},
        {"$set": dict(FREE_SLOT)},
    )


__all__ = [
    "CONCURRENCY_COLLECTION",
    "occupied_slot_count",
    "release_scraping_slot",
    "renew_scraping_slot",
    "reserve_scraping_slot",
]
