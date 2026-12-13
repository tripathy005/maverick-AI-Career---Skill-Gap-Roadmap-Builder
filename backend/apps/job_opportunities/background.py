"""Run queued on-demand job searches immediately, in a background thread of the web process.

"Search latest jobs" queues a JobRequest (requests.subscribe) and returns 202 at once; this then
processes the queue without blocking the request. The existing PostgreSQL lease still prevents
overlapping collections across processes, and a request interrupted by a server restart is
marked failed by the lease timeout, so the student can retry. No separate worker is needed.
"""
import logging
import threading

from django.db import connections

from apps.learning_resources.provider import CollectionError

from .provider import Settings, configured_provider
from .requests import process_next

logger = logging.getLogger("maverick.jobs")
MAX_REQUESTS_PER_DRAIN = 5
_draining = threading.Lock()


def scraper_configured():
    try:
        configured_provider()
    except CollectionError:
        return False
    return True


def start_collection_in_background():
    """Start processing queued searches unless the scraper is unconfigured. Returns True if it will run."""
    if not scraper_configured():
        return False  # requests stay queued, as before, until a scraper is configured
    if not _draining.acquire(blocking=False):
        return True  # a thread in this process is already draining the queue and will pick this up
    threading.Thread(target=_drain, name="job-collection", daemon=True).start()
    return True


def _drain():
    try:
        settings, provider = Settings.load(), configured_provider()
        for _ in range(MAX_REQUESTS_PER_DRAIN):
            if process_next(settings, provider) is None:
                break
    except Exception:  # never let a background failure escape the thread
        logger.exception("Background job collection failed.")
    finally:
        connections.close_all()  # closes only this thread's database connections
        _draining.release()
