from django.db import transaction

from . import push
from .models import Notification


def notify(recipient, kind, title, body, trip=None, booking=None):
    """Crée la notification dans l'app et l'envoie en push sur les téléphones du membre."""
    notification = Notification.objects.create(
        recipient=recipient, kind=kind, title=title, body=body, trip=trip, booking=booking
    )
    data = {
        "notification_id": notification.id,
        "kind": kind,
        "trip_id": trip.id if trip else None,
        "booking_id": booking.id if booking else None,
    }
    # Après l'enregistrement en base, pour que l'app trouve bien le trajet ou la réservation en l'ouvrant.
    transaction.on_commit(lambda: push.send_to_user(recipient.id, title, body, data))
    return notification
