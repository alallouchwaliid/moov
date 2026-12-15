"""MOOV devient fermé par école : chaque trajet existant est rattaché à l'école du conducteur.

Un trajet dont le conducteur n'a pas encore d'école vérifiée reste sans école : il n'est
visible que de son conducteur, jusqu'à ce qu'il le republie après sa vérification.
"""
from django.db import migrations
from django.db.models import Q
from django.utils import timezone


def attach_trips_to_school(apps, schema_editor):
    Trip = apps.get_model("trips", "Trip")
    Membership = apps.get_model("communities", "Membership")
    now = timezone.now()
    for trip in Trip.objects.filter(community__isnull=True):
        membership = (
            Membership.objects.filter(user_id=trip.driver_id, status="verified")
            .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now))
            .order_by("community_id")
            .first()
        )
        if membership:
            trip.community_id = membership.community_id
        trip.visibility = "school"
        trip.save(update_fields=["community", "visibility"])
    Trip.objects.exclude(visibility="school").update(visibility="school")


class Migration(migrations.Migration):
    dependencies = [
        ("trips", "0003_trip_coordinates"),
        ("communities", "0002_seed_schools"),
    ]

    operations = [migrations.RunPython(attach_trips_to_school, migrations.RunPython.noop)]
