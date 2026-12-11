from django.core.management.base import BaseCommand

from communities.models import Community, University
from communities.schools_data import load_schools


class Command(BaseCommand):
    help = "Crée les universités et écoles d'ingénieurs du Maroc (idempotent)."

    def handle(self, *args, **options):
        created = load_schools(University, Community)
        self.stdout.write(self.style.SUCCESS(
            f"{created} école(s) ajoutée(s) · {Community.objects.count()} communautés au total."
        ))
