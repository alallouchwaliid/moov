from rest_framework import serializers

from .models import Community, Membership, University


class UniversitySerializer(serializers.ModelSerializer):
    domains = serializers.ListField(child=serializers.CharField(), read_only=True)

    class Meta:
        model = University
        fields = ["id", "name", "short_name", "city", "domains"]


class CommunitySerializer(serializers.ModelSerializer):
    university = UniversitySerializer(read_only=True)
    label = serializers.CharField(source="__str__", read_only=True)
    members_count = serializers.SerializerMethodField()

    class Meta:
        model = Community
        fields = ["id", "name", "short_name", "city", "label", "university", "members_count"]

    def get_members_count(self, obj) -> int:
        value = getattr(obj, "members_count", None)
        return value if value is not None else obj.memberships.filter(status="verified").count()


class CommunityBadgeSerializer(serializers.ModelSerializer):
    """Version courte, pour les badges (profil, carte trajet)."""

    label = serializers.CharField(source="__str__", read_only=True)
    university = serializers.CharField(source="university.short_name", read_only=True)

    class Meta:
        model = Community
        fields = ["id", "short_name", "city", "label", "university"]


class MembershipSerializer(serializers.ModelSerializer):
    community = CommunitySerializer(read_only=True)
    is_active = serializers.BooleanField(read_only=True)
    has_card = serializers.SerializerMethodField()

    class Meta:
        model = Membership
        fields = [
            "id", "community", "status", "method", "school_email", "is_active",
            "has_card", "rejection_reason", "verified_at", "expires_at", "created_at",
        ]

    def get_has_card(self, obj) -> bool:
        return bool(obj.card_image)


class RequestCodeSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ConfirmCodeSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.RegexField(r"^\d{6}$", error_messages={"invalid": "Le code contient 6 chiffres."})


class CardSerializer(serializers.Serializer):
    card = serializers.ImageField()

    def validate_card(self, value):
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("Photo trop lourde (5 Mo maximum).")
        return value
