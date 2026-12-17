"""Alerte SOS : enregistrée en base et envoyée par email à l'équipe MOOV."""
import logging

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import EmailMessage

from bookings.models import Booking

logger = logging.getLogger(__name__)


def sos_recipients():
    """Équipe prévenue : SOS_ALERT_EMAILS (séparés par des virgules), sinon l'adresse MOOV et les admins."""
    if settings.SOS_ALERT_EMAILS:
        return settings.SOS_ALERT_EMAILS
    emails = set(get_user_model().objects.filter(is_superuser=True, is_active=True).values_list("email", flat=True))
    if settings.EMAIL_HOST_USER:
        emails.add(settings.EMAIL_HOST_USER)
    return sorted(e for e in emails if e)


def _person(user):
    return f"{user.get_full_name() or user.email} · {user.email} · {user.phone or 'téléphone non renseigné'}"


def alert_team(alert):
    trip = alert.trip
    passengers = trip.bookings.filter(status=Booking.Status.ACCEPTED).select_related("passenger")
    vehicle = trip.vehicle
    lines = [
        "ALERTE SOS déclenchée dans l'application MOOV.",
        "",
        f"Par : {_person(alert.user)}",
        f"Position : {alert.map_url or 'non disponible (GPS refusé ou introuvable)'}",
        f"Action choisie : {alert.action or 'aucune'}",
        f"Heure : {alert.created_at:%d/%m/%Y %H:%M} (UTC)",
        "",
        f"Trajet : {trip.departure_city} → {trip.arrival_city}, départ {trip.departure_time:%d/%m/%Y %H:%M} (UTC)",
        f"Conducteur : {_person(trip.driver)}",
        f"Véhicule : {vehicle.brand} {vehicle.model} {vehicle.color} · {vehicle.plate_number or 'plaque non renseignée'}"
        if vehicle else "Véhicule : non renseigné",
        "Passagers : " + ("; ".join(_person(b.passenger) for b in passengers) or "aucun"),
        "",
        "Rappeler la personne au plus vite. En cas de danger : Police 19, Gendarmerie 177, Secours 15.",
    ]
    subject = f"🚨 SOS MOOV · {alert.user.get_full_name() or alert.user.email} · {trip.departure_city} → {trip.arrival_city}"
    sent = 0
    for email in sos_recipients():  # un email par destinataire (le relais d'envoi n'accepte qu'un destinataire)
        try:
            EmailMessage(subject, "\n".join(lines), settings.DEFAULT_FROM_EMAIL, [email]).send()
            sent += 1
        except Exception:
            logger.exception("SOS %s : échec de l'email à %s", alert.pk, email)
    if not sent:
        logger.error("SOS %s : aucune personne de l'équipe n'a pu être prévenue par email.", alert.pk)
    return sent
