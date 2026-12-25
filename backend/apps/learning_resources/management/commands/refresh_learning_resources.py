from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

import logging

from apps.assessments.skill_stages import refresh_skill_stages
from apps.onboarding.options import DOMAIN_ROLES
from common.dataset_storage import DatasetStorageError

from ...collection import (
    QUERY_PRICE_USD, check_plan_budget, due_queries, eligible_profiles, execute_collection, query_reuse_hours,
    query_terms,
)
from ...personalization import plan_for
from ...requests import settle_covered_requests
from ...storage import configured_storage
from ...topics import ensure_topic_plans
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
        parser.add_argument(
            "--skip-ai-topics", action="store_true",
            help="Do not call the AI topic planner; use cached topics or the standard query templates.",
        )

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
                initial = query_terms(plans, "initial")
                fallback = set(query_terms(plans, "fallback")) - set(initial)
                due = due_queries(initial)
                fetch = min(len(due), config.max_queries)
                self.stdout.write(
                    f"Dry run: {len(profiles)} eligible profiles, {len(initial)} initial queries "
                    f"({len(due)} not collected in the last {query_reuse_hours()} hours), up to {len(fallback)} "
                    f"fallback queries. This run would fetch at most {fetch} queries "
                    f"(about ${fetch * QUERY_PRICE_USD:.2f}, capped at {config.max_queries}). "
                    "Skill stages and AI topics are not refreshed in a dry run."
                )
                return
            self.prepare_plans(profiles, skip_ai=options["skip_ai_topics"])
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

    def prepare_plans(self, profiles, *, skip_ai):
        """Steps 1-2 of the daily refresh: assessment skill stages, then cached AI topic plans."""
        written = refresh_skill_stages(profiles)
        self.stdout.write(f"Updated {written} assessment skill stages for {len(profiles)} profiles.")
        if skip_ai:
            self.stdout.write("AI topic planning skipped (--skip-ai-topics).")
            return
        try:
            stats = ensure_topic_plans([plan_for(profile) for profile in profiles])
        except Exception:  # topic planning must never block resource collection
            logging.getLogger("maverick.learning_topics").exception("Topic planning failed unexpectedly.")
            self.stdout.write(self.style.WARNING("AI topic planning failed; using standard query templates."))
            return
        self.stdout.write(stats.summary())
