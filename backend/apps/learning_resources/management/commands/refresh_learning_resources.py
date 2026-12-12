from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from apps.onboarding.options import DOMAIN_ROLES
from common.dataset_storage import DatasetStorageError

from ...collection import check_plan_budget, eligible_profiles, execute_collection, query_terms
from ...personalization import plan_for
from ...requests import settle_covered_requests
from ...storage import configured_storage
from ...provider import ApifyGoogleSearch, CollectionConfig, CollectionError


class Command(BaseCommand):
    help = "Collect and atomically publish personalized learning resources."

    def add_arguments(self, parser):
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument("--check-config", action="store_true", help="Validate configuration values without network access.")
        mode.add_argument("--dry-run", action="store_true", help="Plan collection without external requests or writes.")
        parser.add_argument("--user-id", type=int, help="Collect and publish for one account only.")
        parser.add_argument("--career-domain", help="Limit collection to an onboarding career domain.")
        parser.add_argument("--job-role", help="Limit collection to a target role within --career-domain.")

    def handle(self, *args, **options):
        user_id = options["user_id"]
        domain, role = options["career_domain"], options["job_role"]
        if (domain or role) and (user_id is not None or role not in dict(DOMAIN_ROLES.get(domain, ()))):
            raise CommandError("Supply a valid --career-domain and --job-role pair without --user-id.")
        isolated = user_id is not None or role is not None
        if user_id is not None and user_id < 1:
            raise CommandError("--user-id must be a positive integer.")
        try:
            config = CollectionConfig.from_environment()
            mode = configured_storage(validate_only=True)
            if options["check_config"]:
                self.stdout.write(f"Local Apify and {mode or 'database-only'} configuration values are valid.")
                return
            profiles = eligible_profiles(user_id, domain, role)
            if options["dry_run"]:
                plans = {profile.pk: plan_for(profile) for profile in profiles}
                check_plan_budget(plans, config)
                initial = set(query_terms(plans, "initial"))
                fallback = set(query_terms(plans, "fallback")) - initial
                self.stdout.write(
                    f"Dry run: {len(profiles)} eligible profiles, {len(initial)} initial queries, "
                    f"up to {len(fallback)} fallback queries, capped at {config.max_queries} total."
                )
                return
            run = execute_collection(
                profiles, config, configured_storage(),
                ApifyGoogleSearch, isolated=isolated,
            )
            if not isolated:
                settle_covered_requests(config)
        except (CollectionError, DatasetStorageError) as error:
            raise CommandError(str(error)) from None
        except DatabaseError:
            raise CommandError("Learning resource database operation failed.") from None
        except KeyboardInterrupt:
            raise CommandError("Learning resource collection interrupted.") from None
        lacking = run.profileresult_set.filter(insufficient=True).count()
        self.stdout.write(self.style.SUCCESS(f"Published dataset {run.pk} for {len(profiles)} profiles."))
        if lacking:
            self.stdout.write(self.style.WARNING(f"{lacking} profiles had insufficient relevant resources."))
