from rest_framework import mixins, viewsets

from .models import Complaint
from .serializers import ComplaintSerializer


class ComplaintViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                       viewsets.GenericViewSet):
    """
    Réclamations de l'utilisateur connecté.

    - `POST /api/complaints/` : `{kind: user|trip|support, category, message, target_user_id?, trip_id?}`.
    - `GET /api/complaints/` : mes réclamations et la réponse de l'équipe.
    """

    serializer_class = ComplaintSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Complaint.objects.none()
        return Complaint.objects.filter(author=self.request.user).select_related("target_user", "trip")

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)
