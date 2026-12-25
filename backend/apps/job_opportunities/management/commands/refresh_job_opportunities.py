from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError
from django.utils import timezone

from apps.learning_resources.provider import CollectionError
from apps.onboarding.options import TARGET_JOB_ROLES

from ...agentx_adapter import configured_platforms, fund_searches, plan_searches
from ...collection import BASE_SHARE, execute
from ...planning import eligible_profiles, grouped_searches
from ...provider import Settings, configured_provider
from ...recommendations import coverage_count


def due_profiles(profiles, settings, now):
    """Profiles of roles that need a refresh, neediest first.

    A role is due when any of its students has fewer than `settings.minimum` fresh jobs. Roles are
    ordered by fewest fresh jobs, then by most students, so a limited budget goes where it helps most.
    """
    roles = {}
    for profile in profiles:
        roles.setdefault((profile.career_domain, profile.target_job_role), []).append(profile)
    due = []
    for role, members in roles.items():
        fresh = min(coverage_count(profile, settings, now) for profile in members)
        if fresh < settings.minimum:
            due.append((fresh, -len(members), role))
    return [profile for _, _, role in sorted(due) for profile in roles[role]]


class Command(BaseCommand):
    help = (
        "Plan or publish the PostgreSQL job opportunity collection. A full run only refreshes roles that "
        "have fewer than JOB_MIN_FRESH_RESULTS fresh jobs, to keep Apify spend low."
    )

    def add_arguments(self, parser):
        modes = parser.add_mutually_exclusive_group()
        modes.add_argument("--check-config", action="store_true")
        modes.add_argument("--dry-run", action="store_true")
        scope = parser.add_mutually_exclusive_group()
        scope.add_argument("--user-id", type=int)
        scope.add_argument("--job-role", choices=dict(TARGET_JOB_ROLES))
        parser.add_argument(
            "--force", action="store_true",
            help="In a full run, refresh every role even if it already has enough fresh jobs.",
        )

    def handle(self, *args, **options):
        try:
            settings = Settings.load()
            if options["check_config"]:
                configured_provider()
                self.stdout.write("Local job provider configuration is valid.")
                return
            user_id = options["user_id"]
            if user_id is not None and user_id < 1:
                raise CommandError("--user-id must be positive.")
            profiles = eligible_profiles(user_id=user_id, job_role=options["job_role"])
            if not profiles:
                self.stdout.write("No eligible completed onboarding profiles.")
                return
            roles_total = len({(profile.career_domain, profile.target_job_role) for profile in profiles})
            if user_id is None and not options["job_role"] and not options["force"]:
                profiles = due_profiles(profiles, settings, timezone.now())
                if not profiles:
                    self.stdout.write(
                        f"All {roles_total} roles already have {settings.minimum}+ fresh jobs "
                        f"(collected within {settings.freshness_hours} hours). Nothing to collect."
                    )
                    return
            roles_due = len({(profile.career_domain, profile.target_job_role) for profile in profiles})
            bases, extras = grouped_searches(profiles, settings.max_queries)
            funded, estimate = fund_searches(
                plan_searches(bases, settings, len(configured_platforms())),
                settings.max_charge * (BASE_SHARE if extras else 1),
            )
            summary = (
                f"{len(profiles)} eligible profiles, {len(bases)} base queries, up to {len(extras)} supplemental "
                f"queries. {roles_due} of {roles_total} roles to refresh; the budget funds {len(funded)} role "
                f"searches (about ${estimate:.2f})."
            )
            if options["dry_run"]:
                self.stdout.write(summary)
                return
            self.stdout.write(summary)
            provider = configured_provider()
            run = execute(profiles, settings, provider)
        except CollectionError as error:
            raise CommandError(str(error)) from None
        except DatabaseError:
            raise CommandError("Job collection database operation failed.") from None
        stats = getattr(provider, "stats", {})
        self.stdout.write(
            f"Job collection {run.pk}: {run.status}, {run.query_count} queries, {run.job_count} jobs. "
            f"Searches funded {stats.get('funded', 0)}/{stats.get('requested', 0)}, "
            f"succeeded {stats.get('succeeded', 0)}, failed {stats.get('failed', 0)}, "
            f"estimated spend ${Decimal(stats.get('estimated_usd', 0)):.2f}."
        )
