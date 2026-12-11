"""Règles d'accès aux trajets selon les communautés."""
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
    """Filtre Q : trajets publics + trajets réservés aux communautés de l'utilisateur.

    Le conducteur voit toujours ses propres trajets.
    """
    p = prefix
    q = Q(**{f"{p}visibility": "public"})
    if user and user.is_authenticated:
        q |= Q(**{f"{p}driver": user})
        communities = active_community_ids(user)
        universities = active_university_ids(user)
        if communities:
            q |= Q(**{f"{p}visibility": "school", f"{p}community_id__in": communities})
        if universities:
            q |= Q(**{f"{p}visibility": "university", f"{p}community__university_id__in": universities})
    return q


def user_can_see_trip(user, trip):
    if trip.visibility == "public" or (user and user.is_authenticated and trip.driver_id == user.id):
        return True
    if trip.visibility == "school":
        return trip.community_id in active_community_ids(user)
    if trip.visibility == "university":
        return trip.community is not None and trip.community.university_id in active_university_ids(user)
    return False
