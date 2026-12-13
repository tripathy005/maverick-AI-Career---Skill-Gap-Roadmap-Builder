import os
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Protocol

from apps.learning_resources.provider import CollectionError, bounded_int


@dataclass(frozen=True)
class Settings:
    country: str
    location: str
    max_queries: int
    max_per_role: int
    freshness_hours: int
    minimum: int
    max_charge: Decimal
    timeout: int

    @classmethod
    def load(cls):
        country = os.getenv("JOB_SEARCH_COUNTRY", "IN").strip().upper()
        location = os.getenv("JOB_SEARCH_LOCATION", "India").strip()
        if not re.fullmatch(r"[A-Z]{2}", country) or not re.fullmatch(r"[\w ,.'()-]{1,80}", location):
            raise CollectionError("configuration", "Invalid job search country or location.")
        try:
            charge = Decimal(os.getenv("JOB_MAX_CHARGE_USD", "0.25"))
            if not charge.is_finite() or not Decimal("0.01") <= charge <= Decimal("10"):
                raise InvalidOperation
        except InvalidOperation:
            raise CollectionError("configuration", "JOB_MAX_CHARGE_USD must be between 0.01 and 10.") from None
        per_role = bounded_int("JOB_MAX_RESULTS_PER_ROLE", 30, 1, 100)
        minimum = bounded_int("JOB_MIN_FRESH_RESULTS", 5, 1, per_role)
        return cls(
            country, location, bounded_int("JOB_MAX_QUERIES", 100, 1, 250), per_role,
            bounded_int("JOB_FRESHNESS_HOURS", 24, 1, 720), minimum, charge,
            bounded_int("JOB_TIMEOUT_SECONDS", 120, 15, 300),
        )


@dataclass(frozen=True)
class ApifyCredentials:
    actor_id: str
    token: str = field(repr=False)


class JobProvider(Protocol):
    identifier: str

    def collect(self, searches, settings: Settings, *, deadline: float) -> dict:
        """Return a mapping of Search keys to bounded lists of internal job records."""


# Register adapters here after verifying the selected Actor's official contract and pricing.
def _adapters():
    from .agentx_adapter import ACTOR_ID as AGENTX_ACTOR_ID, AllJobsScraper

    return {AGENTX_ACTOR_ID: AllJobsScraper}


APIFY_ADAPTERS = _adapters()


def configured_provider():
    actor = os.getenv("APIFY_JOBS_ACTOR_ID", "").strip()
    if not actor:
        raise CollectionError("actor_unconfigured", "Set APIFY_JOBS_ACTOR_ID after selecting a Google Jobs Actor.")
    if not re.fullmatch(r"(?:[\w-]{1,64}[/~][\w-]{1,64}|[A-Za-z0-9]{1,64})", actor, re.ASCII):
        raise CollectionError("configuration", "Invalid APIFY_JOBS_ACTOR_ID.")
    actor = actor.replace("~", "/")
    adapter = APIFY_ADAPTERS.get(actor)
    if adapter is None:
        raise CollectionError("actor_unsupported", "The configured Jobs Actor has no verified adapter.")
    token = os.getenv("APIFY_API_TOKEN", "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", token):
        raise CollectionError("configuration", "Configure APIFY_API_TOKEN.")
    return adapter(ApifyCredentials(actor, token))

