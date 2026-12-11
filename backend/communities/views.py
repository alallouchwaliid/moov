import logging
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.db.models import Count, Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from notifications.services import notify

from .models import Community, EmailVerification, Membership

logger = logging.getLogger(__name__)
from .serializers import (
    CardSerializer,
    CommunitySerializer,
    ConfirmCodeSerializer,
    MembershipSerializer,
    RequestCodeSerializer,
)

MAX_CODES_PER_WINDOW = 3
CODE_WINDOW = timedelta(minutes=10)


class CommunityViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """
    Communautés (une par école).

    - `GET /api/communities/?search=ensa&city=Marrakech` : liste publique.
    - `GET /api/communities/mine/` : mes communautés (vérifiées, en attente, refusées).
    - `POST /api/communities/{id}/request-code/` `{email}` : envoie un code à l'email de l'école.
    - `POST /api/communities/{id}/confirm-code/` `{email, code}` : valide l'appartenance.
    - `POST /api/communities/{id}/card/` (multipart `card`) : envoie la carte étudiant à valider.
    - `POST /api/communities/{id}/leave/` : quitter la communauté.
    """

    serializer_class = CommunitySerializer
    pagination_class = None

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = (
            Community.objects.filter(is_active=True)
            .select_related("university")
            .annotate(members_count=Count("memberships", filter=Q(memberships__status="verified")))
        )
        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                Q(name__icontains=search) | Q(short_name__icontains=search)
                | Q(city__icontains=search) | Q(university__name__icontains=search)
                | Q(university__short_name__icontains=search)
            )
        city = self.request.query_params.get("city", "").strip()
        if city:
            qs = qs.filter(city__iexact=city)
        return qs

    @extend_schema(responses=MembershipSerializer(many=True))
    @action(detail=False, methods=["get"])
    def mine(self, request):
        qs = request.user.memberships.select_related("community__university")
        return Response(MembershipSerializer(qs, many=True, context={"request": request}).data)

    def _membership(self, community):
        membership, _ = Membership.objects.get_or_create(
            user=self.request.user, community=community, defaults={"method": Membership.Method.EMAIL}
        )
        return membership

    @extend_schema(request=RequestCodeSerializer, responses=None)
    @action(detail=True, methods=["post"], url_path="request-code")
    def request_code(self, request, pk=None):
        community = self.get_object()
        serializer = RequestCodeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()

        university = community.university
        if not university.accepts_email(email):
            domains = ", ".join(f"@{d}" for d in university.domains) or "aucun domaine configuré"
            raise ValidationError({
                "email": f"Cette adresse n'appartient pas à {university.short_name} ({domains}). "
                "Utilise ton email de l'école, ou vérifie-toi avec ta carte étudiant."
            })

        if not settings.DEBUG and not settings.EMAIL_CONFIGURED:
            logger.error("Code demandé mais aucun serveur SMTP n'est configuré (EMAIL_HOST / EMAIL_HOST_USER).")
            return Response(
                {"detail": "L'envoi d'emails n'est pas encore activé sur MOOV. "
                 "Vérifie-toi avec ta carte étudiant en attendant."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        recent = EmailVerification.objects.filter(user=request.user, created_at__gte=timezone.now() - CODE_WINDOW)
        if recent.count() >= MAX_CODES_PER_WINDOW:
            return Response(
                {"detail": "Trop de codes demandés. Réessaie dans quelques minutes."},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        verification, code = EmailVerification.create_for(request.user, community, email)
        try:
            send_mail(
                subject=f"MOOV – ton code de vérification : {code}",
                message=(
                    f"Bonjour {request.user.first_name},\n\n"
                    f"Ton code pour rejoindre la communauté {community} sur MOOV est : {code}\n\n"
                    "Il est valable 15 minutes. Si tu n'as rien demandé, ignore cet email.\n\n"
                    "— L'équipe MOOV"
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
            )
        except Exception:  # serveur d'envoi indisponible ou mal configuré
            logger.exception("Échec de l'envoi du code de vérification à %s", email)
            verification.delete()
            return Response(
                {"detail": "L'envoi de l'email a échoué. Réessaie plus tard ou vérifie-toi avec ta carte étudiant."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        data = {"detail": f"Code envoyé à {email}. Il est valable 15 minutes (regarde aussi dans les spams)."}
        if settings.DEBUG:
            data["dev_code"] = code  # uniquement en développement, pour tester sans boîte mail
        return Response(data)

    @extend_schema(request=ConfirmCodeSerializer, responses=MembershipSerializer)
    @action(detail=True, methods=["post"], url_path="confirm-code")
    def confirm_code(self, request, pk=None):
        community = self.get_object()
        serializer = ConfirmCodeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()

        verification = EmailVerification.objects.filter(
            user=request.user, community=community, email=email, used=False
        ).first()
        if verification is None or verification.is_expired:
            raise ValidationError({"code": "Code expiré ou introuvable. Demande un nouveau code."})
        if verification.attempts >= EmailVerification.MAX_ATTEMPTS:
            raise ValidationError({"code": "Trop d'essais. Demande un nouveau code."})
        if not verification.check_code(serializer.validated_data["code"]):
            left = EmailVerification.MAX_ATTEMPTS - verification.attempts
            raise ValidationError({"code": f"Code incorrect. Il te reste {left} essai(s)."})

        membership = self._membership(community)
        membership.school_email = email
        membership.mark_verified(Membership.Method.EMAIL)
        membership.save()
        return Response(MembershipSerializer(membership, context={"request": request}).data)

    @extend_schema(request={"multipart/form-data": CardSerializer}, responses=MembershipSerializer)
    @action(detail=True, methods=["post"], parser_classes=[MultiPartParser, FormParser])
    def card(self, request, pk=None):
        community = self.get_object()
        serializer = CardSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        membership = self._membership(community)
        if membership.is_active:
            raise ValidationError("Tu es déjà membre vérifié de cette communauté.")
        membership.delete_card()
        membership.card_image = serializer.validated_data["card"]
        membership.method = Membership.Method.CARD
        membership.status = Membership.Status.PENDING
        membership.rejection_reason = ""
        membership.save()
        return Response(MembershipSerializer(membership, context={"request": request}).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=None, responses=None)
    @action(detail=True, methods=["post"])
    def leave(self, request, pk=None):
        membership = Membership.objects.filter(user=request.user, community_id=pk).first()
        if membership:
            membership.delete_card()
            membership.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


def notify_membership_decision(membership):
    community = membership.community
    if membership.status == Membership.Status.VERIFIED:
        notify(membership.user, "community_verified", "Communauté validée",
               f"Tu es maintenant membre vérifié de {community}.")
    elif membership.status == Membership.Status.REJECTED:
        reason = f" Motif : {membership.rejection_reason}" if membership.rejection_reason else ""
        notify(membership.user, "community_rejected", "Vérification refusée",
               f"Ta carte pour {community} n'a pas pu être validée.{reason}")
