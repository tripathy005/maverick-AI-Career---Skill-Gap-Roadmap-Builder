from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from apps.learning_resources.provider import CollectionError

from ...provider import Settings, configured_provider
from ...requests import process_next


class Command(BaseCommand):
    help = "Process at most one queued job collection."

    def handle(self, *args, **options):
        try:
            job = process_next(Settings.load(), configured_provider())
        except CollectionError as error:
            raise CommandError(str(error)) from None
        except DatabaseError:
            raise CommandError("Job collection database operation failed.") from None
        if job is None:
            self.stdout.write("No job request was claimed.")
        else:
            self.stdout.write(f"Job collection request {job.pk}: {job.status}")

