"""Run queued "Find resources" requests immediately, in a background thread of the web process.

The daily refresh still rebuilds everyone's recommendations; this only serves a student whose
role or skills have no published resources yet, so they do not wait for the next morning.
The PostgreSQL lease still prevents overlapping collections, and an interrupted request is
marked failed when its lease expires, so the student can retry.
"""
import logging
import threading

from django.db import connections

from .provider import ApifyGoogleSearch, CollectionConfig, CollectionError
from .requests import process_next
from .storage import configured_storage

logger = logging.getLogger("maverick.learning")
MAX_REQUESTS_PER_DRAIN = 3
_draining = threading.Lock()


def scraper_configured():
    try:
        CollectionConfig.from_environment()
    except CollectionError:
        return False
    return True


def start_collection_in_background():
    """Start processing queued requests unless Apify is unconfigured. Returns True if it will run."""
    if not scraper_configured():
        return False
    if not _draining.acquire(blocking=False):
        return True  # this process is already draining the queue
    threading.Thread(target=_drain, name="learning-collection", daemon=True).start()
    return True


def _drain():
    try:
        config = CollectionConfig.from_environment()
        for _ in range(MAX_REQUESTS_PER_DRAIN):
            if process_next(config, configured_storage(), ApifyGoogleSearch) is None:
                break
    except Exception:  # never let a background failure escape the thread
        logger.exception("Background learning-resource collection failed.")
    finally:
        connections.close_all()  # closes only this thread's database connections
        _draining.release()
