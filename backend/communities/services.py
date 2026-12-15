"""Règles d'accès aux trajets selon les communautés.

MOOV est fermé par école : un étudiant ne voit (et ne publie) que les trajets de
l'école dont il est membre vérifié. Sans appartenance vérifiée, il ne voit rien.
"""
from django.db.models import Q
from django.utils import timezone

from .models import Membership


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
