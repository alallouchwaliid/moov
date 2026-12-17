from django.conf import settings
from django.db import models


class Notification(models.Model):
    """
    Notification « in-app ». L'app Flutter interroge /api/notifications/?is_read=false
    et chaque notification est aussi envoyée en push sur les téléphones (Firebase, voir push.py).
    """

    class Kind(models.TextChoices):
        BOOKING_REQUEST = "booking_request", "Nouvelle demande"
        BOOKING_ACCEPTED = "booking_accepted", "Réservation acceptée"
        BOOKING_REFUSED = "booking_refused", "Réservation refusée"
        BOOKING_CANCELLED = "booking_cancelled", "Réservation annulée"
        TRIP_CANCELLED = "trip_cancelled", "Trajet annulé"
        REVIEW_REQUEST = "review_request", "Avis à laisser"
        REVIEW_RECEIVED = "review_received", "Avis reçu"
        COMMUNITY_VERIFIED = "community_verified", "Communauté validée"
        COMMUNITY_REJECTED = "community_rejected", "Vérification refusée"
        SUPPORT_UPDATE = "support_update", "Réponse du support"

    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    title = models.CharField(max_length=120)
    body = models.CharField(max_length=300)
    trip = models.ForeignKey("trips.Trip", on_delete=models.CASCADE, null=True, blank=True)
    booking = models.ForeignKey("bookings.Booking", on_delete=models.CASCADE, null=True, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.recipient} · {self.title}"


class Device(models.Model):
    """Téléphone d'un membre, pour les notifications push (jeton Firebase Cloud Messaging)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="devices")
    token = models.CharField("jeton FCM", max_length=255, unique=True)
    platform = models.CharField(max_length=10, default="android")
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "téléphone"
        verbose_name_plural = "téléphones"
        ordering = ["-last_seen"]

    def __str__(self):
        return f"{self.user} · {self.platform}"
