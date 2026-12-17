from django.utils import timezone
from rest_framework import serializers

from accounts.models import User
from accounts.serializers import PublicUserSerializer
from communities.services import user_can_see_trip
from trips.models import Trip

from .models import Complaint

MAX_PER_DAY = 10


class TripSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Trip
        fields = ["id", "departure_city", "arrival_city", "departure_time", "status"]
        read_only_fields = fields


class ComplaintSerializer(serializers.ModelSerializer):
    """Réclamation vue par son auteur (création et suivi de la réponse de l'équipe)."""

    target_user_id = serializers.PrimaryKeyRelatedField(
        source="target_user", queryset=User.objects.filter(is_active=True), write_only=True, required=False,
        allow_null=True)
    trip_id = serializers.PrimaryKeyRelatedField(
        source="trip", queryset=Trip.objects.all(), write_only=True, required=False, allow_null=True)
    target_user = PublicUserSerializer(read_only=True)
    trip = TripSummarySerializer(read_only=True)
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    category_label = serializers.CharField(source="get_category_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Complaint
        fields = [
            "id", "kind", "kind_label", "category", "category_label", "message", "target_user_id", "trip_id",
            "target_user", "trip", "status", "status_label", "staff_reply", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "status", "staff_reply", "created_at", "updated_at"]

    def validate_message(self, value):
        value = value.strip()
        if len(value) < 10:
            raise serializers.ValidationError("Décris le problème en quelques mots (10 caractères minimum).")
        return value

    def validate(self, attrs):
        user = self.context["request"].user
        kind, category = attrs.get("kind"), attrs.get("category")
        target, trip = attrs.get("target_user"), attrs.get("trip")
        if category not in Complaint.CATEGORIES_BY_KIND.get(kind, []):
            raise serializers.ValidationError({"category": "Motif non valable pour ce type de réclamation."})
        if kind == Complaint.Kind.USER:
            if target is None:
                raise serializers.ValidationError({"target_user_id": "Indique l'utilisateur signalé."})
            if target == user:
                raise serializers.ValidationError({"target_user_id": "Tu ne peux pas te signaler toi-même."})
            attrs["trip"] = trip  # trajet facultatif (contexte du signalement)
        elif kind == Complaint.Kind.TRIP:
            if trip is None:
                raise serializers.ValidationError({"trip_id": "Indique le trajet signalé."})
            has_booking = trip.bookings.filter(passenger=user).exists()
            if not (user_can_see_trip(user, trip) or has_booking):
                raise serializers.ValidationError({"trip_id": "Trajet introuvable."})
            if trip.driver_id == user.id:
                raise serializers.ValidationError({"trip_id": "Tu ne peux pas signaler ton propre trajet."})
            attrs["target_user"] = trip.driver
        else:
            attrs["target_user"], attrs["trip"] = None, None
        since = timezone.now() - timezone.timedelta(days=1)
        if Complaint.objects.filter(author=user, created_at__gte=since).count() >= MAX_PER_DAY:
            raise serializers.ValidationError("Trop de réclamations aujourd'hui. Réessaie demain ou écris au support.")
        return attrs
