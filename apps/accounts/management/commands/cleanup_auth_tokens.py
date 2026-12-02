from datetime import timedelta
from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from apps.accounts.services import purge_stale_auth_data


class Command(BaseCommand):
    help = "Delete expired or used one-time codes and expired JWT token rows. Safe to run daily (systemd timer)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--code-retention-hours",
            type=int,
            default=24,
            help="Keep expired/used one-time codes this long before deleting them (default: 24).",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        counts = purge_stale_auth_data(code_retention=timedelta(hours=options["code_retention_hours"]))
        for name, count in counts.items():
            self.stdout.write(f"{name}: {count} deleted")
