from django.utils import timezone
from rest_framework import serializers

from accounts.models import Vehicle
from accounts.serializers import PublicUserSerializer, VehicleSerializer
from communities.models import Community
from communities.serializers import CommunityBadgeSerializer
from communities.services import active_community_ids

from .models import SavedRoute, Trip


class TripSerializer(serializers.ModelSerializer):
    driver = PublicUserSerializer(read_only=True)
    vehicle = VehicleSerializer(read_only=True)
    vehicle_id = serializers.PrimaryKeyRelatedField(
        source="vehicle", queryset=Vehicle.objects.all(), write_only=True, required=False, allow_null=True
    )
    community = CommunityBadgeSerializer(read_only=True)
    community_id = serializers.PrimaryKeyRelatedField(
        source="community", queryset=Community.objects.all(), write_only=True, required=False, allow_null=True
    )
    available_seats = serializers.SerializerMethodField()
    is_driver = serializers.SerializerMethodField()
    my_booking = serializers.SerializerMethodField()

    class Meta:
        model = Trip
        fields = [
            "id", "driver", "vehicle", "vehicle_id",
            "departure_city", "departure_place", "arrival_city", "arrival_place",
            "departure_lat", "departure_lng", "arrival_lat", "arrival_lng",
            "departure_time", "arrival_time", "seats_total", "available_seats", "price_per_seat",
            "luggage", "smoking_allowed", "pets_allowed", "auto_accept", "description",
            "visibility", "community", "community_id",
            "status", "is_driver", "my_booking", "created_at",
        ]
        read_only_fields = ["id", "status", "created_at"]

    def get_available_seats(self, obj) -> int:
        value = getattr(obj, "available_seats", None)
        return value if value is not None else obj.compute_available_seats()

    def get_is_driver(self, obj) -> bool:
        request = self.context.get("request")
        return bool(request and request.user.is_authenticated and obj.driver_id == request.user.id)

    def get_my_booking(self, obj) -> dict | None:
        """Réservation active de l'utilisateur connecté sur ce trajet (s'il y en a une)."""
        request = self.context.get("request")
        if not (request and request.user.is_authenticated):
            return None
        booking = (
            obj.bookings.filter(passenger=request.user)
            .exclude(status__in=["cancelled", "refused"])
            .order_by("-created_at")
            .first()
        )
        return {"id": booking.id, "status": booking.status, "reference": booking.reference} if booking else None

    def validate_vehicle_id(self, vehicle):
        if vehicle and vehicle.owner_id != self.context["request"].user.id:
            raise serializers.ValidationError("Ce véhicule ne vous appartient pas.")
        return vehicle

    def validate(self, attrs):
        instance = self.instance
        for prefix, label in (("departure", "départ"), ("arrival", "arrivée")):
            lat, lng = attrs.get(f"{prefix}_lat"), attrs.get(f"{prefix}_lng")
            if (lat is None) != (lng is None):
                raise serializers.ValidationError({f"{prefix}_lat": f"Point de {label} incomplet."})
            if lat is not None and not (-90 <= lat <= 90 and -180 <= lng <= 180):
                raise serializers.ValidationError({f"{prefix}_lat": f"Point de {label} invalide."})
        departure = attrs.get("departure_time", instance.departure_time if instance else None)
        arrival = attrs.get("arrival_time", instance.arrival_time if instance else None)
        if "departure_time" in attrs and departure <= timezone.now():
            raise serializers.ValidationError({"departure_time": "La date de départ doit être dans le futur."})
        if arrival and departure and arrival <= departure:
            raise serializers.ValidationError({"arrival_time": "L'arrivée doit être après le départ."})

        dep_city = attrs.get("departure_city", instance.departure_city if instance else "")
        arr_city = attrs.get("arrival_city", instance.arrival_city if instance else "")
        if dep_city and arr_city and dep_city.strip().lower() == arr_city.strip().lower() and \
                attrs.get("departure_place", getattr(instance, "departure_place", "")) == \
                attrs.get("arrival_place", getattr(instance, "arrival_place", "")):
            raise serializers.ValidationError("Le départ et l'arrivée doivent être différents.")

        # Chaque trajet appartient à l'école du conducteur, et seuls ses membres vérifiés le voient.
        if instance is None or "community" in attrs:
            mine = active_community_ids(self.context["request"].user)
            community = attrs.get("community")
            if community is None and mine:
                community = Community.objects.get(pk=sorted(mine)[0])
            if community is None or community.id not in mine:
                raise serializers.ValidationError({
                    "community_id": "Pour publier un trajet, vérifie d'abord ton appartenance à ton école "
                    "(Profil → Mes communautés)."
                })
            attrs["community"] = community
        attrs["visibility"] = Trip.Visibility.SCHOOL

        if instance and "seats_total" in attrs:
            booked = instance.seats_total - instance.compute_available_seats()
            if attrs["seats_total"] < booked:
                raise serializers.ValidationError(
                    {"seats_total": f"{booked} place(s) déjà réservée(s) : impossible de descendre en dessous."}
                )
        return attrs


class SavedRouteSerializer(serializers.ModelSerializer):
    class Meta:
        model = SavedRoute
        fields = ["id", "departure_city", "departure_place", "arrival_city", "arrival_place", "created_at"]
        read_only_fields = ["id", "created_at"]


class SosSerializer(serializers.Serializer):
    """Position au moment de l'alerte (facultative si le GPS est refusé) et action choisie."""

    latitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True,
                                        min_value=-90, max_value=90)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True,
                                         min_value=-180, max_value=180)
    action = serializers.CharField(max_length=30, required=False, allow_blank=True)

