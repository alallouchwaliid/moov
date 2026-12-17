"""Compteurs de l'accueil du back-office : ce qui attend l'équipe MOOV."""
from django import template
from django.urls import reverse

register = template.Library()


@register.simple_tag
def moov_todo():
    from communities.models import Membership
    from reviews.models import Review
    from support.models import Complaint
    from trips.models import SosAlert

    return [
        {
            "label": "Alertes SOS", "hint": "à rappeler en priorité", "icon": "fas fa-life-ring", "color": "danger",
            "count": SosAlert.objects.filter(handled=False).count(),
            "url": reverse("admin:trips_sosalert_changelist") + "?handled__exact=0",
        },
        {
            "label": "Cartes étudiant", "hint": "à valider ou refuser", "icon": "fas fa-id-card", "color": "primary",
            "count": Membership.objects.filter(status="pending", method="card").count(),
            "url": reverse("admin:communities_membership_changelist") + "?status__exact=pending&method__exact=card",
        },
        {
            "label": "Réclamations", "hint": "nouvelles ou en cours", "icon": "fas fa-headset", "color": "warning",
            "count": Complaint.objects.filter(status__in=["open", "in_progress"]).count(),
            "url": reverse("admin:support_complaint_changelist") + "?status__in=open,in_progress",
        },
        {
            "label": "Avis signalés", "hint": "à garder ou masquer", "icon": "fas fa-star-half-alt", "color": "info",
            "count": Review.objects.filter(is_reported=True, is_hidden=False).count(),
            "url": reverse("admin:reviews_review_changelist") + "?is_reported__exact=1&is_hidden__exact=0",
        },
    ]
