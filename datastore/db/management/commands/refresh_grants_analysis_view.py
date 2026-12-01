from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = "Refreshes the grant analysis materialised view"

    def handle(self, *args, **options):
        with connection.cursor() as cursor:
            cursor.execute(
                "REFRESH MATERIALIZED VIEW CONCURRENTLY public.view_grants_analysis_view;"
            )
