"""Communautés MOOV : une communauté par école, rattachée à une université.

Vérification de l'appartenance :
  1. email de l'université (code à 6 chiffres) — automatique ;
  2. photo de la carte étudiant — validée à la main dans le back-office.
Une appartenance vérifiée expire à la fin de l'année universitaire (1er octobre).
"""
import hashlib
import secrets
from datetime import datetime, timedelta

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models
from django.utils import timezone

# Les photos de cartes ne sont JAMAIS servies publiquement (hors de MEDIA_ROOT).
private_storage = FileSystemStorage(location=str(settings.PRIVATE_MEDIA_ROOT))


def normalize_domain(value):
    return value.strip().lower().lstrip("@").strip(".")


class University(models.Model):
    name = models.CharField("nom", max_length=150, unique=True)
    short_name = models.CharField("sigle", max_length=30)
    city = models.CharField("ville", max_length=80, blank=True)
    email_domains = models.CharField(
        "domaines email acceptés",
        max_length=500,
        blank=True,
        help_text="Séparés par des virgules, ex. « uca.ac.ma, uca.ma ». "
        "Les sous-domaines sont acceptés automatiquement (edu.uca.ac.ma).",
    )

    class Meta:
        verbose_name = "université"
        verbose_name_plural = "universités"
        ordering = ["name"]

    def __str__(self):
        return self.short_name or self.name

    @property
    def domains(self):
        return [normalize_domain(d) for d in self.email_domains.split(",") if normalize_domain(d)]

    def accepts_email(self, email):
        """True si l'adresse appartient à un domaine de l'université (ou à un sous-domaine)."""
        if "@" not in email:
            return False
        host = normalize_domain(email.rsplit("@", 1)[1])
        return any(host == d or host.endswith("." + d) for d in self.domains)


class Community(models.Model):
    """Une école (ex. ENSA Marrakech) = une communauté."""

    university = models.ForeignKey(
        University, on_delete=models.CASCADE, related_name="communities", verbose_name="université"
    )
    name = models.CharField("nom complet", max_length=200)
    short_name = models.CharField("sigle", max_length=40)
    city = models.CharField("ville", max_length=80)
    is_active = models.BooleanField("active", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "communauté (école)"
        verbose_name_plural = "communautés (écoles)"
        ordering = ["short_name", "city"]
        constraints = [models.UniqueConstraint(fields=["university", "short_name", "city"], name="unique_school")]

    def __str__(self):
        return f"{self.short_name} {self.city}".strip()


def academic_year_end(now=None):
    """Fin de l'année universitaire en cours : le 1er octobre suivant."""
    now = now or timezone.now()
    year = now.year + 1 if now.month >= 9 else now.year
    return timezone.make_aware(datetime(year, 10, 1))


def card_upload_path(instance, filename):
    ext = (filename.rsplit(".", 1)[-1] if "." in filename else "jpg").lower()[:5]
    return f"cards/{instance.user_id}/{secrets.token_hex(12)}.{ext}"


class Membership(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "En attente de validation"
        VERIFIED = "verified", "Vérifié"
        REJECTED = "rejected", "Refusé"

    class Method(models.TextChoices):
        EMAIL = "email", "Email de l'école"
        CARD = "card", "Carte étudiant"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name="memberships")
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    method = models.CharField("méthode", max_length=10, choices=Method.choices)
    school_email = models.EmailField("email de l'école", blank=True)
    card_image = models.ImageField("photo de la carte", storage=private_storage, upload_to=card_upload_path, blank=True)
    rejection_reason = models.CharField("motif du refus", max_length=200, blank=True)
    verified_at = models.DateTimeField("vérifié le", null=True, blank=True)
    expires_at = models.DateTimeField("expire le", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "appartenance"
        verbose_name_plural = "appartenances"
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["user", "community"], name="unique_membership")]

    def __str__(self):
        return f"{self.user} · {self.community} ({self.get_status_display()})"

    @property
    def is_active(self):
        return self.status == self.Status.VERIFIED and (self.expires_at is None or self.expires_at > timezone.now())

    def mark_verified(self, method):
        self.status = self.Status.VERIFIED
        self.method = method
        self.verified_at = timezone.now()
        self.expires_at = academic_year_end()
        self.rejection_reason = ""
        self.delete_card()

    def delete_card(self):
        """Supprime la photo de la carte (on ne la garde pas une fois la décision prise)."""
        if self.card_image:
            self.card_image.delete(save=False)
            self.card_image = ""


class EmailVerification(models.Model):
    """Code à 6 chiffres envoyé à l'email de l'école. Seul le hash est stocké."""

    CODE_TTL = timedelta(minutes=15)
    MAX_ATTEMPTS = 5

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="email_verifications")
    community = models.ForeignKey(Community, on_delete=models.CASCADE)
    email = models.EmailField()
    code_hash = models.CharField(max_length=64)
    attempts = models.PositiveSmallIntegerField(default=0)
    used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    @staticmethod
    def hash_code(code):
        return hashlib.sha256(f"{settings.SECRET_KEY}:{code}".encode()).hexdigest()

    @classmethod
    def create_for(cls, user, community, email):
        code = f"{secrets.randbelow(1_000_000):06d}"
        obj = cls.objects.create(user=user, community=community, email=email, code_hash=cls.hash_code(code))
        return obj, code

    @property
    def is_expired(self):
        return timezone.now() > self.created_at + self.CODE_TTL

    def check_code(self, code):
        self.attempts += 1
        ok = secrets.compare_digest(self.code_hash, self.hash_code(str(code).strip()))
        if ok:
            self.used = True
        self.save(update_fields=["attempts", "used"])
        return ok
