"""Espace équipe MOOV : API réservée aux comptes de l'équipe (is_staff).

Tableau de bord, cartes étudiant à valider, réclamations, alertes SOS, utilisateurs et avis signalés.
"""
from datetime import timedelta

from django.core import signing
from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.urls import reverse
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.serializers import community_badges
from bookings.models import Booking
from communities.models import Membership
from communities.views import notify_membership_decision
from notifications.services import notify
from reviews.models import Review
from trips.models import SosAlert, Trip

from .models import Complaint

CARD_SALT = "moov-staff-card"
CARD_LINK_MINUTES = 10


class IsStaff(permissions.BasePermission):
    message = "Réservé à l'équipe MOOV."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)


# ------------------------------------------------------------------ résumés
class StaffUserSummarySerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="get_full_name", read_only=True)

    class Meta:
        model = User
        fields = ["id", "first_name", "last_name", "full_name", "email", "phone", "avatar", "is_active"]
        read_only_fields = fields


class StaffTripSerializer(serializers.ModelSerializer):
    driver = StaffUserSummarySerializer(read_only=True)
    vehicle = serializers.SerializerMethodField()

    class Meta:
        model = Trip
        fields = ["id", "departure_city", "arrival_city", "departure_time", "arrival_time", "status", "driver",
                  "vehicle"]
        read_only_fields = fields

    def get_vehicle(self, obj) -> str:
        v = obj.vehicle
        if not v:
            return ""
        return f"{v.brand} {v.model} {v.color}".strip() + (f" · {v.plate_number}" if v.plate_number else "")


# ------------------------------------------------------------------ tableau de bord
class DashboardView(APIView):
    """`GET /api/staff/dashboard/` : ce qui attend l'équipe, et l'activité de la semaine."""

    permission_classes = [IsStaff]

    @extend_schema(responses=None)
    def get(self, request):
        now = timezone.now()
        week = now - timedelta(days=7)
        return Response({
            "cards_pending": Membership.objects.filter(status=Membership.Status.PENDING,
                                                       method=Membership.Method.CARD).count(),
            "complaints_open": Complaint.objects.filter(
                status__in=[Complaint.Status.OPEN, Complaint.Status.IN_PROGRESS]).count(),
            "sos_open": SosAlert.objects.filter(handled=False).count(),
            "reviews_reported": Review.objects.filter(is_reported=True, is_hidden=False).count(),
            "users_total": User.objects.filter(is_active=True).count(),
            "users_new_week": User.objects.filter(date_joined__gte=week).count(),
            "users_blocked": User.objects.filter(is_active=False).count(),
            "trips_upcoming": Trip.objects.filter(status=Trip.Status.PUBLISHED, departure_time__gt=now).count(),
            "trips_week": Trip.objects.filter(created_at__gte=week).count(),
            "bookings_week": Booking.objects.filter(created_at__gte=week).count(),
        })


# ------------------------------------------------------------------ cartes étudiant
class StaffMembershipSerializer(serializers.ModelSerializer):
    user = StaffUserSummarySerializer(read_only=True)
    community = serializers.CharField(source="community.__str__", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    card_url = serializers.SerializerMethodField()

    class Meta:
        model = Membership
        fields = ["id", "user", "community", "status", "status_label", "method", "school_email", "card_url",
                  "rejection_reason", "created_at"]
        read_only_fields = fields

    def get_card_url(self, obj) -> str:
        """Lien signé, valable 10 minutes : la photo s'affiche dans l'app sans exposer le stockage privé."""
        if not obj.card_image:
            return ""
        token = signing.dumps({"m": obj.pk}, salt=CARD_SALT)
        return self.context["request"].build_absolute_uri(reverse("staff-card-image", args=[token]))


class StaffCardViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """
    Cartes étudiant envoyées pour rejoindre une école.

    - `GET /api/staff/cards/?status=pending|verified|rejected` (par défaut : en attente).
    - `POST /api/staff/cards/{id}/approve/` ; `POST /api/staff/cards/{id}/reject/` `{reason}`.
    """

    permission_classes = [IsStaff]
    serializer_class = StaffMembershipSerializer
    pagination_class = None

    def get_queryset(self):
        qs = Membership.objects.filter(method=Membership.Method.CARD).select_related("user", "community__university")
        return qs.filter(status=self.request.query_params.get("status", Membership.Status.PENDING))

    def _membership(self, pk):
        try:
            return Membership.objects.select_related("user", "community").get(pk=pk)
        except Membership.DoesNotExist:
            raise Http404

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        m = self._membership(pk)
        if m.status != Membership.Status.VERIFIED:
            m.mark_verified(Membership.Method.CARD)
            m.save()
            notify_membership_decision(m)
        return Response(self.get_serializer(m).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        m = self._membership(pk)
        reason = str(request.data.get("reason", "")).strip()[:200] or "Carte illisible ou non conforme."
        if m.status != Membership.Status.REJECTED:
            m.status = Membership.Status.REJECTED
            m.rejection_reason = reason
            m.delete_card()
            m.save()
            notify_membership_decision(m)
        return Response(self.get_serializer(m).data)


def card_image(request, token):
    """Photo d'une carte, par lien signé (valable 10 minutes)."""
    try:
        data = signing.loads(token, salt=CARD_SALT, max_age=CARD_LINK_MINUTES * 60)
        membership = Membership.objects.get(pk=data["m"])
    except (signing.BadSignature, Membership.DoesNotExist, KeyError, TypeError):
        raise Http404
    if not membership.card_image:
        raise Http404
    return FileResponse(membership.card_image.open("rb"))


# ------------------------------------------------------------------ réclamations
class StaffComplaintSerializer(serializers.ModelSerializer):
    author = StaffUserSummarySerializer(read_only=True)
    target_user = StaffUserSummarySerializer(read_only=True)
    trip = StaffTripSerializer(read_only=True)
    handled_by = serializers.CharField(source="handled_by.get_full_name", read_only=True, default="")
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    category_label = serializers.CharField(source="get_category_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Complaint
        fields = ["id", "kind", "kind_label", "category", "category_label", "message", "author", "target_user",
                  "trip", "status", "status_label", "staff_reply", "handled_by", "resolved_at", "created_at",
                  "updated_at"]
        read_only_fields = [f for f in fields if f not in ("status", "staff_reply")]


class StaffComplaintViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin,
                            viewsets.GenericViewSet):
    """
    Réclamations reçues.

    - `GET /api/staff/complaints/?status=open|in_progress|resolved|rejected|active&kind=user|trip|support`
    - `PATCH /api/staff/complaints/{id}/` `{status, staff_reply}` : l'auteur est notifié de la réponse.
    """

    permission_classes = [IsStaff]
    serializer_class = StaffComplaintSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        qs = Complaint.objects.select_related("author", "target_user", "trip__driver", "trip__vehicle", "handled_by")
        st = self.request.query_params.get("status", "active")
        if st == "active":
            qs = qs.filter(status__in=[Complaint.Status.OPEN, Complaint.Status.IN_PROGRESS])
        elif st != "all":
            qs = qs.filter(status=st)
        kind = self.request.query_params.get("kind")
        if kind:
            qs = qs.filter(kind=kind)
        target = self.request.query_params.get("target")
        if target:
            qs = qs.filter(target_user_id=target)
        return qs

    def perform_update(self, serializer):
        before = serializer.instance
        old_status, old_reply = before.status, before.staff_reply
        complaint = serializer.save(handled_by=self.request.user)
        if complaint.is_closed and not complaint.resolved_at:
            complaint.resolved_at = timezone.now()
            complaint.save(update_fields=["resolved_at"])
        if complaint.staff_reply != old_reply or (complaint.status != old_status and complaint.is_closed):
            notify(complaint.author, "support_update", "Réponse de l'équipe MOOV",
                   complaint.staff_reply or f"Ta réclamation est maintenant : {complaint.get_status_display()}.")


# ------------------------------------------------------------------ SOS
class StaffSosSerializer(serializers.ModelSerializer):
    user = StaffUserSummarySerializer(read_only=True)
    trip = StaffTripSerializer(read_only=True)
    passengers = serializers.SerializerMethodField()
    map_url = serializers.CharField(read_only=True)

    class Meta:
        model = SosAlert
        fields = ["id", "user", "trip", "passengers", "latitude", "longitude", "map_url", "action", "handled",
                  "note", "created_at"]
        read_only_fields = [f for f in fields if f not in ("handled", "note")]

    def get_passengers(self, obj) -> list:
        accepted = obj.trip.bookings.filter(status=Booking.Status.ACCEPTED).select_related("passenger")
        return StaffUserSummarySerializer([b.passenger for b in accepted], many=True).data


class StaffSosViewSet(mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """`GET /api/staff/sos/?handled=false` ; `PATCH /api/staff/sos/{id}/` `{handled, note}`."""

    permission_classes = [IsStaff]
    serializer_class = StaffSosSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        qs = SosAlert.objects.select_related("user", "trip__driver", "trip__vehicle")
        handled = self.request.query_params.get("handled")
        if handled in ("true", "false"):
            qs = qs.filter(handled=handled == "true")
        return qs


# ------------------------------------------------------------------ utilisateurs
class StaffUserSerializer(StaffUserSummarySerializer):
    communities = serializers.SerializerMethodField()
    rating = serializers.SerializerMethodField()
    trips_count = serializers.IntegerField(read_only=True)
    bookings_count = serializers.IntegerField(read_only=True)
    complaints_count = serializers.IntegerField(read_only=True)

    class Meta(StaffUserSummarySerializer.Meta):
        fields = StaffUserSummarySerializer.Meta.fields + [
            "is_staff", "is_verified", "date_joined", "last_login", "communities", "rating", "trips_count",
            "bookings_count", "complaints_count"]
        read_only_fields = fields

    def get_communities(self, obj) -> list:
        return community_badges(obj)

    def get_rating(self, obj) -> dict:
        return obj.rating_summary()


class StaffUserViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """
    Utilisateurs.

    - `GET /api/staff/users/?search=…&blocked=true|false`
    - `POST /api/staff/users/{id}/block/` (annule ses trajets à venir) ; `POST /api/staff/users/{id}/unblock/`.
    """

    permission_classes = [IsStaff]
    serializer_class = StaffUserSerializer

    def get_queryset(self):
        qs = User.objects.annotate(
            trips_count=Count("trips", distinct=True),
            bookings_count=Count("bookings", distinct=True),
            complaints_count=Count("complaints_received", distinct=True),
        ).order_by("-date_joined")
        q = self.request.query_params.get("search", "").strip()
        if q:
            qs = qs.filter(Q(email__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q)
                           | Q(phone__icontains=q))
        blocked = self.request.query_params.get("blocked")
        if blocked in ("true", "false"):
            qs = qs.filter(is_active=blocked != "true")
        return qs

    @action(detail=True, methods=["post"])
    def block(self, request, pk=None):
        user = self.get_object()
        if user == request.user or (user.is_superuser and not request.user.is_superuser):
            raise ValidationError("Ce compte ne peut pas être bloqué depuis l'espace équipe.")
        user.is_active = False
        user.save(update_fields=["is_active"])
        upcoming = user.trips.filter(status=Trip.Status.PUBLISHED, departure_time__gt=timezone.now())
        for trip in upcoming:
            active = trip.bookings.filter(status__in=[Booking.Status.PENDING, Booking.Status.ACCEPTED])
            for b in active.select_related("passenger"):
                notify(b.passenger, "trip_cancelled", "Trajet annulé",
                       f"Le trajet {trip.departure_city} → {trip.arrival_city} a été annulé par l'équipe MOOV.",
                       trip=trip, booking=b)
            active.update(status=Booking.Status.CANCELLED, updated_at=timezone.now())
        upcoming.update(status=Trip.Status.CANCELLED)
        return Response(self.get_serializer(self.get_queryset().get(pk=user.pk)).data)

    @action(detail=True, methods=["post"])
    def unblock(self, request, pk=None):
        user = self.get_object()
        user.is_active = True
        user.save(update_fields=["is_active"])
        return Response(self.get_serializer(self.get_queryset().get(pk=user.pk)).data)


# ------------------------------------------------------------------ avis signalés
class StaffReviewSerializer(serializers.ModelSerializer):
    author = StaffUserSummarySerializer(read_only=True)
    target = StaffUserSummarySerializer(read_only=True)

    class Meta:
        model = Review
        fields = ["id", "author", "target", "rating", "comment", "is_reported", "report_reason", "is_hidden",
                  "created_at"]
        read_only_fields = fields


class StaffReviewViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """`GET /api/staff/reviews/` (avis signalés) ; `POST …/{id}/hide/` et `…/{id}/restore/`."""

    permission_classes = [IsStaff]
    serializer_class = StaffReviewSerializer
    pagination_class = None

    def get_queryset(self):
        return Review.objects.filter(is_reported=True).select_related("author", "target").order_by(
            "is_hidden", "-created_at")

    def _set(self, pk, hidden):
        review = self.get_queryset().filter(pk=pk).first() or Review.objects.filter(pk=pk).first()
        if review is None:
            raise Http404
        review.is_hidden = hidden
        if not hidden:
            review.is_reported = False  # avis conservé : il sort de la file de modération
        review.save(update_fields=["is_hidden", "is_reported"])
        return Response(self.get_serializer(review).data)

    @action(detail=True, methods=["post"])
    def hide(self, request, pk=None):
        return self._set(pk, True)

    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        return self._set(pk, False)
