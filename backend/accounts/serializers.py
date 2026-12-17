from django.contrib.auth import password_validation
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import User, Vehicle


class VehicleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Vehicle
        fields = ["id", "brand", "model", "color", "plate_number", "seats", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_seats(self, value):
        if not 1 <= value <= 8:
            raise serializers.ValidationError("Entre 1 et 8 places passagers.")
        return value


class RegisterSerializer(serializers.ModelSerializer):
    """Inscription avec l'email étudiant : son domaine doit être celui de l'école choisie."""

    password = serializers.CharField(write_only=True, min_length=8, style={"input_type": "password"})
    community_id = serializers.IntegerField(write_only=True)

    class Meta:
        model = User
        fields = ["id", "email", "password", "first_name", "last_name", "phone", "role", "community_id"]
        extra_kwargs = {"first_name": {"required": True}, "last_name": {"required": True}}

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Un compte existe déjà avec cet email.")
        return value

    def validate_community_id(self, value):
        from communities.models import Community

        community = Community.objects.filter(pk=value, is_active=True).select_related("university").first()
        if community is None:
            raise serializers.ValidationError("Choisis ton école dans la liste.")
        return community

    def validate(self, attrs):
        community = attrs["community_id"]
        university = community.university
        if not university.accepts_email(attrs["email"]):
            domains = ", ".join(f"@{d}" for d in university.domains) or "aucun domaine configuré"
            raise serializers.ValidationError({
                "email": f"Utilise ton email étudiant de {university.short_name} ({domains})."
            })
        user_fields = {k: v for k, v in attrs.items() if k not in ("password", "community_id")}
        password_validation.validate_password(attrs["password"], User(**user_fields))
        return attrs

    def create(self, validated_data):
        from communities.models import Membership

        community = validated_data.pop("community_id")
        user = User.objects.create_user(**validated_data)
        # L'école reste « à vérifier » tant que l'étudiant n'a pas saisi le code reçu sur son email étudiant.
        Membership.objects.create(
            user=user, community=community, method=Membership.Method.EMAIL, school_email=user.email
        )
        user.registered_community = community
        return user


class RatingSerializer(serializers.Serializer):
    average = serializers.FloatField(allow_null=True)
    count = serializers.IntegerField()


def community_badges(user) -> list:
    """Écoles dont l'utilisateur est membre vérifié (badges affichés sur son profil)."""
    from communities.serializers import CommunityBadgeSerializer
    from communities.services import active_memberships

    memberships = active_memberships(user).select_related("community__university")
    return CommunityBadgeSerializer([m.community for m in memberships], many=True).data


def user_trip_stats(user) -> dict:
    """Trajets terminés comme conducteur et comme passager."""
    from bookings.models import Booking
    from trips.models import Trip

    return {
        "trips_as_driver": user.trips.filter(status=Trip.Status.COMPLETED).count(),
        "trips_as_passenger": user.bookings.filter(
            status=Booking.Status.ACCEPTED, trip__status=Trip.Status.COMPLETED
        ).count(),
    }


class PublicVehicleSerializer(serializers.ModelSerializer):
    """Véhicule vu par les autres membres : sans l'immatriculation."""

    class Meta:
        model = Vehicle
        fields = ["id", "brand", "model", "color", "seats"]
        read_only_fields = fields


class PublicUserSerializer(serializers.ModelSerializer):
    """Profil visible par les autres membres (carte conducteur, profil public, avis…).

    Jamais d'email, de téléphone ni de carte étudiant ici.
    """

    full_name = serializers.CharField(source="get_full_name", read_only=True)
    rating = serializers.SerializerMethodField()
    communities = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "first_name", "last_name", "full_name", "avatar", "bio", "city",
            "university", "role", "is_verified", "date_joined", "rating", "communities",
        ]
        read_only_fields = fields

    def get_rating(self, obj) -> RatingSerializer:
        return obj.rating_summary()

    def get_communities(self, obj) -> list:
        return community_badges(obj)


class PublicProfileSerializer(PublicUserSerializer):
    """Page « Profil public » : en plus, statistiques de trajets et véhicule."""

    stats = serializers.SerializerMethodField()
    vehicles = PublicVehicleSerializer(many=True, read_only=True)

    class Meta(PublicUserSerializer.Meta):
        fields = PublicUserSerializer.Meta.fields + ["stats", "vehicles"]
        read_only_fields = fields

    def get_stats(self, obj) -> dict:
        return user_trip_stats(obj)


class MeSerializer(serializers.ModelSerializer):
    """Profil complet de l'utilisateur connecté (lecture + édition)."""

    full_name = serializers.CharField(source="get_full_name", read_only=True)
    rating = serializers.SerializerMethodField()
    vehicles = VehicleSerializer(many=True, read_only=True)
    stats = serializers.SerializerMethodField()
    communities = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "email", "first_name", "last_name", "full_name", "phone", "avatar",
            "bio", "city", "university", "role", "is_verified", "date_joined",
            "rating", "stats", "vehicles", "communities", "is_staff",
        ]
        read_only_fields = ["id", "email", "is_verified", "date_joined", "is_staff"]

    def get_rating(self, obj) -> RatingSerializer:
        return obj.rating_summary()

    def get_communities(self, obj) -> list:
        return community_badges(obj)

    def get_stats(self, obj) -> dict:
        return user_trip_stats(obj)


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)

    def validate_old_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Mot de passe actuel incorrect.")
        return value

    def validate_new_password(self, value):
        password_validation.validate_password(value, self.context["request"].user)
        return value


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.RegexField(r"^\s*\d{6}\s*$", error_messages={"invalid": "Le code contient 6 chiffres."})
    new_password = serializers.CharField(write_only=True, min_length=8)


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class MoovTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Renvoie aussi le profil de l'utilisateur à la connexion."""

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = MeSerializer(self.user, context=self.context).data
        return data
