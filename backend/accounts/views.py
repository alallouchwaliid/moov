import logging
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import generics, permissions, status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from .emails import send_code_email
from .models import PasswordResetCode, User, Vehicle
from .serializers import (
    ChangePasswordSerializer,
    LogoutSerializer,
    MeSerializer,
    MoovTokenObtainPairSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    PublicProfileSerializer,
    RegisterSerializer,
    VehicleSerializer,
)

logger = logging.getLogger(__name__)


class RegisterView(generics.CreateAPIView):
    """Inscription avec l'email étudiant + l'école. Envoie aussitôt le code de vérification
    à cet email et renvoie directement les tokens JWT."""

    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]

    def create(self, request, *args, **kwargs):
        from communities.services import send_school_code

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        code_data, code_status = send_school_code(user, user.registered_community, user.email)
        return Response(
            {
                "user": MeSerializer(user, context={"request": request}).data,
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "school_code": {**code_data, "sent": code_status == 200},
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(TokenObtainPairView):
    serializer_class = MoovTokenObtainPairSerializer


class LogoutView(APIView):
    """Invalide le refresh token (blacklist)."""

    serializer_class = LogoutSerializer

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            RefreshToken(serializer.validated_data["refresh"]).blacklist()
        except TokenError:
            return Response({"detail": "Token invalide ou expiré."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_205_RESET_CONTENT)


class MeView(generics.RetrieveUpdateDestroyAPIView):
    """Profil de l'utilisateur connecté. PATCH accepte du multipart pour l'avatar."""

    serializer_class = MeSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_object(self):
        return self.request.user

    def perform_destroy(self, instance):
        # Désactivation plutôt que suppression : conserve l'historique des trajets/avis.
        instance.is_active = False
        instance.save(update_fields=["is_active"])


class ChangePasswordView(APIView):
    serializer_class = ChangePasswordSerializer

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        return Response({"detail": "Mot de passe modifié."})


RESET_MAX_CODES = 3
RESET_WINDOW = timedelta(minutes=15)


class PasswordResetRequestView(APIView):
    """`POST {email}` : envoie un code à 6 chiffres pour choisir un nouveau mot de passe.

    La réponse est la même que le compte existe ou non (on ne révèle pas qui est inscrit).
    """

    permission_classes = [permissions.AllowAny]
    serializer_class = PasswordResetRequestSerializer

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        if not settings.DEBUG and not settings.EMAIL_CONFIGURED:
            logger.error("Mot de passe oublié demandé mais aucun serveur SMTP n'est configuré.")
            return Response({"detail": "L'envoi d'emails n'est pas disponible pour le moment."},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)

        data = {"detail": f"Si un compte existe pour {email}, un code vient d'y être envoyé. "
                "Il est valable 15 minutes (regarde aussi dans les spams)."}
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user is None:
            return Response(data)
        recent = user.password_reset_codes.filter(created_at__gte=timezone.now() - RESET_WINDOW)
        if recent.count() >= RESET_MAX_CODES:
            return Response({"detail": "Trop de codes demandés. Réessaie dans quelques minutes."},
                            status=status.HTTP_429_TOO_MANY_REQUESTS)

        reset, code = PasswordResetCode.create_for(user)
        try:
            send_code_email(
                to=user.email,
                subject=f"{code} est ton code pour changer ton mot de passe MOOV",
                first_name=user.first_name,
                badge="🔒 Mot de passe oublié",
                title="Choisis un nouveau mot de passe",
                intro="Tu as demandé à changer ton mot de passe MOOV. Entre ce code dans l'application, "
                      "puis choisis ton nouveau mot de passe.",
                code=code,
                tip="Une fois le mot de passe changé, tes autres appareils seront déconnectés.",
                safe_note="ton mot de passe actuel reste valable",
            )
        except Exception:
            logger.exception("Échec de l'envoi du code de réinitialisation à %s", user.email)
            reset.delete()
            return Response({"detail": "L'envoi de l'email a échoué. Réessaie plus tard."},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        if settings.DEBUG:
            data["dev_code"] = code  # uniquement en développement
        return Response(data)


class PasswordResetConfirmView(APIView):
    """`POST {email, code, new_password}` : remplace le mot de passe et déconnecte les autres appareils."""

    permission_classes = [permissions.AllowAny]
    serializer_class = PasswordResetConfirmSerializer

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        reset = user.password_reset_codes.filter(used=False).first() if user else None
        if reset is None or reset.is_expired:
            raise ValidationError({"code": "Code expiré ou introuvable. Demande un nouveau code."})
        if reset.attempts >= PasswordResetCode.MAX_ATTEMPTS:
            raise ValidationError({"code": "Trop d'essais. Demande un nouveau code."})
        if not reset.check_code(serializer.validated_data["code"]):
            left = PasswordResetCode.MAX_ATTEMPTS - reset.attempts
            raise ValidationError({"code": f"Code incorrect. Il te reste {left} essai(s)."})

        new_password = serializer.validated_data["new_password"]
        try:
            password_validation.validate_password(new_password, user)
        except DjangoValidationError as exc:
            raise ValidationError({"new_password": list(exc.messages)})

        user.set_password(new_password)
        user.save(update_fields=["password"])
        user.password_reset_codes.filter(used=False).update(used=True)
        # Les sessions ouvertes ailleurs (téléphone volé…) sont fermées.
        for token in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=token)
        return Response({"detail": "Mot de passe modifié. Tu peux te connecter."})


class PublicUserView(generics.RetrieveAPIView):
    """Profil public d'un membre : photo, bio, école, note, statistiques, véhicule (sans plaque).

    Ses trajets à venir : `GET /api/trips/?driver=<id>` ; ses avis : `GET /api/reviews/?user=<id>`.
    """

    serializer_class = PublicProfileSerializer
    queryset = User.objects.filter(is_active=True).prefetch_related("vehicles")


class VehicleViewSet(viewsets.ModelViewSet):
    """Véhicules de l'utilisateur connecté."""

    serializer_class = VehicleSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Vehicle.objects.none()
        return self.request.user.vehicles.all()

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)
