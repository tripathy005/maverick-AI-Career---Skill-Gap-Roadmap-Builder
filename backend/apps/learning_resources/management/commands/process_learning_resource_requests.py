from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from common.dataset_storage import DatasetStorageError

from ...provider import ApifyGoogleSearch, CollectionConfig, CollectionError
from ...requests import process_next
from ...storage import configured_storage


class Command(BaseCommand):
    help = "Process at most one queued learning resource collection with the standard collection budget."

    def handle(self, *args, **options):
        try:
            job = process_next(CollectionConfig.from_environment(), configured_storage(), ApifyGoogleSearch)
        except (CollectionError, DatasetStorageError) as error:
            raise CommandError(str(error)) from None
        except DatabaseError:
            raise CommandError("Learning resource database operation failed.") from None
        if job is None:
            self.stdout.write("No pending request was claimed.")
        else:
            self.stdout.write(f"Collection request {job.pk}: {job.status}")
