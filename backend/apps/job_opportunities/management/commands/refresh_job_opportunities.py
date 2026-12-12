from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from apps.learning_resources.provider import CollectionError
from apps.onboarding.options import TARGET_JOB_ROLES

from ...collection import execute
from ...planning import eligible_profiles, grouped_searches
from ...provider import Settings, configured_provider


class Command(BaseCommand):
    help = "Plan or publish the PostgreSQL job opportunity collection."

    def add_arguments(self, parser):
        modes = parser.add_mutually_exclusive_group()
        modes.add_argument("--check-config", action="store_true")
        modes.add_argument("--dry-run", action="store_true")
        scope = parser.add_mutually_exclusive_group()
        scope.add_argument("--user-id", type=int)
        scope.add_argument("--job-role", choices=dict(TARGET_JOB_ROLES))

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
            if options["dry_run"]:
                bases, extras = grouped_searches(profiles, settings.max_queries)
                self.stdout.write(f"{len(profiles)} eligible profiles, {len(bases)} base queries, up to {len(extras)} supplemental queries.")
                return
            run = execute(profiles, settings, configured_provider())
        except CollectionError as error:
            raise CommandError(str(error)) from None
        except DatabaseError:
            raise CommandError("Job collection database operation failed.") from None
        self.stdout.write(f"Job collection {run.pk}: {run.status}, {run.query_count} queries, {run.job_count} jobs.")

