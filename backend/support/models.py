from django.conf import settings
from django.db import models


class Complaint(models.Model):
    """Réclamation : signalement d'un utilisateur ou d'un trajet, ou demande d'aide au support."""

    class Kind(models.TextChoices):
        USER = "user", "Signalement d'un utilisateur"
        TRIP = "trip", "Signalement d'un trajet"
        SUPPORT = "support", "Demande d'aide"

    class Category(models.TextChoices):
        BEHAVIOR = "behavior", "Comportement inapproprié"
        FAKE_PROFILE = "fake_profile", "Faux profil"
        SAFETY = "safety", "Problème de sécurité"
        FRAUD = "fraud", "Annonce frauduleuse"
        PRICE = "price", "Prix abusif"
        NO_SHOW = "no_show", "Trajet non effectué ou absence"
        BUG = "bug", "Problème technique"
        ACCOUNT = "account", "Mon compte"
        OTHER = "other", "Autre"

    # Catégories proposées selon le type de réclamation.
    CATEGORIES_BY_KIND = {
        Kind.USER: [Category.BEHAVIOR, Category.FAKE_PROFILE, Category.SAFETY, Category.NO_SHOW, Category.OTHER],
        Kind.TRIP: [Category.FRAUD, Category.PRICE, Category.NO_SHOW, Category.SAFETY, Category.OTHER],
        Kind.SUPPORT: [Category.BUG, Category.ACCOUNT, Category.SAFETY, Category.OTHER],
    }

    class Status(models.TextChoices):
        OPEN = "open", "Nouvelle"
        IN_PROGRESS = "in_progress", "En cours"
        RESOLVED = "resolved", "Résolue"
        REJECTED = "rejected", "Classée sans suite"

    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="complaints_sent",
                               verbose_name="auteur")
    kind = models.CharField("type", max_length=10, choices=Kind.choices)
    category = models.CharField("motif", max_length=20, choices=Category.choices)
    message = models.TextField("message", max_length=2000)
    target_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="complaints_received", verbose_name="utilisateur signalé")
    trip = models.ForeignKey("trips.Trip", on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="complaints", verbose_name="trajet signalé")
    status = models.CharField("statut", max_length=12, choices=Status.choices, default=Status.OPEN, db_index=True)
    staff_reply = models.TextField("réponse de l'équipe", blank=True)
    handled_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="complaints_handled", verbose_name="traitée par")
    resolved_at = models.DateTimeField("clôturée le", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "réclamation"
        verbose_name_plural = "réclamations"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_kind_display()} · {self.author} · {self.get_status_display()}"

    @property
    def is_closed(self):
        return self.status in (self.Status.RESOLVED, self.Status.REJECTED)
