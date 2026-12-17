from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Device, Notification


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "kind", "title", "body", "trip", "booking", "is_read", "created_at"]
        read_only_fields = fields


class NotificationViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = NotificationSerializer
    filterset_fields = ["is_read", "kind"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Notification.objects.none()
        return self.request.user.notifications.all()

    @extend_schema(request=None, responses=NotificationSerializer)
    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        notif = get_object_or_404(self.get_queryset(), pk=pk)
        notif.is_read = True
        notif.save(update_fields=["is_read"])
        return Response(self.get_serializer(notif).data)

    @extend_schema(request=None, responses=None)
    @action(detail=False, methods=["post"], url_path="read-all")
    def read_all(self, request):
        count = self.get_queryset().filter(is_read=False).update(is_read=True)
        return Response({"updated": count})


class DeviceSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=255)
    platform = serializers.ChoiceField(choices=["android", "ios", "web"], default="android")


class DeviceView(APIView):
    """
    Téléphones pour les notifications push.

    - `POST /api/devices/` `{token, platform}` : enregistre le téléphone (à chaque ouverture de l'app).
      Un même téléphone passe au dernier compte connecté.
    - `POST /api/devices/remove/` `{token}` : à la déconnexion, le téléphone ne reçoit plus rien.
    """

    @extend_schema(request=DeviceSerializer, responses=None)
    def post(self, request):
        data = DeviceSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        Device.objects.update_or_create(
            token=data.validated_data["token"],
            defaults={"user": request.user, "platform": data.validated_data["platform"]},
        )
        return Response({"detail": "Notifications activées sur ce téléphone."}, status=status.HTTP_201_CREATED)


class DeviceRemoveView(APIView):
    @extend_schema(request=DeviceSerializer, responses=None)
    def post(self, request):
        Device.objects.filter(token=request.data.get("token", ""), user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

