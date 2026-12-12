from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from common.dataset_storage import DatasetStorage, DatasetStorageError

from ...collection import check_plan_budget, eligible_profiles, execute_collection, query_terms
from ...personalization import plan_for
from ...provider import ApifyGoogleSearch, CollectionConfig, CollectionError


class Command(BaseCommand):
    help = "Collect and atomically publish personalized learning resources."

    def add_arguments(self, parser):
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument("--check-config", action="store_true", help="Validate configuration values without network access.")
        mode.add_argument("--dry-run", action="store_true", help="Plan collection without external requests or writes.")
        parser.add_argument("--user-id", type=int, help="Collect and publish for one account only.")

    def handle(self, *args, **options):
        user_id = options["user_id"]
        if user_id is not None and user_id < 1:
            raise CommandError("--user-id must be a positive integer.")
        try:
            config = CollectionConfig.from_environment()
            DatasetStorage.environment_settings()
            if options["check_config"]:
                self.stdout.write("Local Apify and S3 configuration values are valid.")
                return
            profiles = eligible_profiles(user_id)
            if options["dry_run"]:
                plans = {profile.pk: plan_for(profile) for profile in profiles}
                check_plan_budget(plans, config)
                initial = set(query_terms(plans, "initial"))
                fallback = set(query_terms(plans, "fallback")) - initial
                self.stdout.write(
                    f"Dry run: {len(profiles)} eligible profiles, {len(initial)} initial queries, "
                    f"up to {len(fallback)} fallback queries."
                )
                return
            run = execute_collection(
                profiles, config, DatasetStorage.from_environment(require_credentials=True),
                ApifyGoogleSearch, isolated=user_id is not None,
            )
        except (CollectionError, DatasetStorageError) as error:
            raise CommandError(str(error)) from None
        except DatabaseError:
            raise CommandError("Learning resource database operation failed.") from None
        except KeyboardInterrupt:
            raise CommandError("Learning resource collection interrupted.") from None
        self.stdout.write(self.style.SUCCESS(f"Published dataset {run.pk} for {len(profiles)} profiles."))
