from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from apps.onboarding.options import TARGET_JOB_ROLES

from ...services import RoadmapRejected, generate_template, published_template
from ...vocabulary import normalize_role


class Command(BaseCommand):
    help = (
        "Generate the shared roadmap template for a role with the configured AI provider. "
        "Existing published templates are reused unless --new-version is given."
    )

    def add_arguments(self, parser):
        target = parser.add_mutually_exclusive_group(required=True)
        target.add_argument("--role", help="Catalog role key or name, for example full_stack_developer.")
        target.add_argument("--all-missing", action="store_true", help="Generate every role without a template.")
        parser.add_argument(
            "--new-version", action="store_true",
            help="Publish a new version and retire the current one. Existing enrollments keep their version.",
        )

    def handle(self, *args, **options):
        if options["role"]:
            role_key = normalize_role(options["role"])
            if role_key is None:
                raise CommandError("Unknown role. Use a key or name from the onboarding catalog.")
            roles = [role_key]
        else:
            if options["new_version"]:
                raise CommandError("--new-version can only be used with --role.")
            roles = [key for key, _ in TARGET_JOB_ROLES if published_template(key) is None]
        failures = 0
        for role_key in roles:
            try:
                template = generate_template(role_key, new_version=options["new_version"])
            except RoadmapRejected as rejection:
                failures += 1
                self.stderr.write(f"{role_key}: {rejection.error_code}")
                continue
            except DatabaseError:
                raise CommandError("Roadmap database operation failed.") from None
            self.stdout.write(
                f"{role_key}: version {template.version}, {template.checkpoints.count()} checkpoints, "
                f"{template.total_duration_days} days."
            )
        if failures:
            raise CommandError(f"{failures} role(s) failed.")
