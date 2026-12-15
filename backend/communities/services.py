"""Règles d'accès aux trajets selon les communautés.

MOOV est fermé par école : un étudiant ne voit (et ne publie) que les trajets de
l'école dont il est membre vérifié. Sans appartenance vérifiée, il ne voit rien.
"""
import logging
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.db.models import Q
from django.utils import timezone

from .models import EmailVerification, Membership

logger = logging.getLogger(__name__)

MAX_CODES_PER_WINDOW = 3
CODE_WINDOW = timedelta(minutes=10)


def send_school_code(user, community, email):
    """Envoie un code à 6 chiffres à l'email étudiant. Renvoie (données de réponse, code HTTP)."""
    if not settings.DEBUG and not settings.EMAIL_CONFIGURED:
        logger.error("Code demandé mais aucun serveur SMTP n'est configuré (EMAIL_HOST / EMAIL_HOST_USER).")
        return {"detail": "L'envoi d'emails n'est pas encore activé sur MOOV. "
                "Vérifie-toi avec ta carte étudiant en attendant."}, 503

    recent = EmailVerification.objects.filter(user=user, created_at__gte=timezone.now() - CODE_WINDOW)
    if recent.count() >= MAX_CODES_PER_WINDOW:
        return {"detail": "Trop de codes demandés. Réessaie dans quelques minutes."}, 429

    verification, code = EmailVerification.create_for(user, community, email)
    try:
        send_mail(
            subject=f"MOOV – ton code de vérification : {code}",
            message=(
                f"Bonjour {user.first_name},\n\n"
                f"Ton code pour rejoindre la communauté {community} sur MOOV est : {code}\n\n"
                "Il est valable 15 minutes. Si tu n'as rien demandé, ignore cet email.\n\n"
                "— L'équipe MOOV"
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
        )
    except Exception:  # serveur d'envoi indisponible ou mal configuré
        logger.exception("Échec de l'envoi du code de vérification à %s", email)
        verification.delete()
        return {"detail": "L'envoi de l'email a échoué. Réessaie plus tard ou vérifie-toi avec ta carte étudiant."}, 503

    data = {"detail": f"Code envoyé à {email}. Il est valable 15 minutes (regarde aussi dans les spams)."}
    if settings.DEBUG:
        data["dev_code"] = code  # uniquement en développement, pour tester sans boîte mail
    return data, 200


def active_memberships(user):
    if not (user and user.is_authenticated):
        return Membership.objects.none()
    now = timezone.now()
    return Membership.objects.filter(user=user, status=Membership.Status.VERIFIED).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=now)
    )


def active_community_ids(user):
    return set(active_memberships(user).values_list("community_id", flat=True))


def active_university_ids(user):
    return set(active_memberships(user).values_list("community__university_id", flat=True))


def trip_visibility_q(user, prefix=""):
    """Filtre Q : trajets de l'école (ou des écoles) de l'utilisateur.

    Le conducteur voit toujours ses propres trajets.
    """
    p = prefix
    if not (user and user.is_authenticated):
        return Q(**{f"{p}pk__in": []})
    return Q(**{f"{p}driver": user}) | Q(**{f"{p}community_id__in": active_community_ids(user)})


def user_can_see_trip(user, trip):
    if not (user and user.is_authenticated):
        return False
    if trip.driver_id == user.id:
        return True
    return trip.community_id is not None and trip.community_id in active_community_ids(user)
