"""Relais d'envoi d'emails (actif sur PythonAnywhere).

Render (offre gratuite) bloque le SMTP. Le serveur Render envoie donc chaque email à cette adresse,
en HTTPS, avec un mot secret partagé ; PythonAnywhere l'expédie par le SMTP de Gmail, qui livre
vite et en boîte de réception. Sans EMAIL_RELAY_SECRET (cas de Render), l'adresse n'existe pas.
"""
import hmac
import json
import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.core.validators import validate_email
from django.http import Http404, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

logger = logging.getLogger(__name__)


@csrf_exempt
@require_POST
def send_email_relay(request):
    secret = settings.EMAIL_RELAY_SECRET
    if not secret:
        raise Http404
    try:
        data = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"ok": False, "error": "json"}, status=400)
    if not hmac.compare_digest(str(data.get("secret", "")), secret):
        return JsonResponse({"ok": False, "error": "forbidden"}, status=403)

    to = str(data.get("to", "")).strip()
    subject = str(data.get("subject", "")).strip()
    try:
        validate_email(to)  # un seul destinataire : le relais ne sert qu'aux codes de vérification
    except Exception:
        return JsonResponse({"ok": False, "error": "destinataire invalide"}, status=400)
    if not subject:
        return JsonResponse({"ok": False, "error": "sujet manquant"}, status=400)

    message = EmailMultiAlternatives(subject[:200], str(data.get("text", "")), settings.DEFAULT_FROM_EMAIL, [to])
    if data.get("html"):
        message.attach_alternative(str(data["html"]), "text/html")
    try:
        message.send()
    except Exception as exc:  # SMTP indisponible : le serveur Render passera par Brevo
        logger.exception("Relais : échec de l'envoi à %s", to)
        return JsonResponse({"ok": False, "error": exc.__class__.__name__}, status=502)
    return JsonResponse({"ok": True})
