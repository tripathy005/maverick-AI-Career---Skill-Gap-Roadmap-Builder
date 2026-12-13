"""Settings for scheduled management commands, such as the GitHub Actions daily refresh.

These processes serve no web traffic and send no email, so they skip the
production web checks (hosts, CORS origins, Gmail OAuth) and need only the
database, signing keys and provider credentials from the environment.
"""

from .base import *  # noqa: F403

DEBUG = False
ALLOWED_HOSTS = []
