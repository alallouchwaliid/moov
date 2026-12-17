"""Envoi d'emails par l'API HTTPS de Brevo (pour les hébergeurs qui bloquent le SMTP, comme Render gratuit)."""
import json
import logging
import urllib.request
from email.utils import parseaddr

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend

logger = logging.getLogger(__name__)

BREVO_URL = "https://api.brevo.com/v3/smtp/email"


class BrevoEmailBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        sent = 0
        for message in email_messages:
            try:
                self._send(message)
                sent += 1
            except Exception:
                logger.exception("Échec de l'envoi Brevo à %s", message.to)
                if not self.fail_silently:
                    raise
        return sent

    def _send(self, message):
        name, address = parseaddr(message.from_email or settings.DEFAULT_FROM_EMAIL)
        payload = {
            "sender": {"name": name or "MOOV", "email": address},
            "to": [{"email": to} for to in message.to],
            "subject": message.subject,
            "textContent": message.body,
        }
        for content, mimetype in getattr(message, "alternatives", []):
            if mimetype == "text/html":
                payload["htmlContent"] = content
        request = urllib.request.Request(
            BREVO_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "api-key": settings.BREVO_API_KEY,
                "content-type": "application/json",
                "accept": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            if response.status >= 300:
                raise RuntimeError(f"Brevo a répondu {response.status}")


class GmailRelayEmailBackend(BrevoEmailBackend):
    """Envoi par le compte Gmail de MOOV via un relais Google Apps Script (HTTPS).

    Gmail livre vite et en boîte de réception, comme l'ancien SMTP de PythonAnywhere.
    Si le relais échoue (quota du jour atteint, panne…), l'email part par Brevo si une clé existe.
    """

    def _send(self, message):
        try:
            self._send_gmail(message)
        except Exception:
            if not settings.BREVO_API_KEY:
                raise
            logger.warning("Relais Gmail indisponible pour %s : envoi par Brevo", message.to, exc_info=True)
            super()._send(message)

    def _send_gmail(self, message):
        name, _ = parseaddr(message.from_email or settings.DEFAULT_FROM_EMAIL)
        payload = {
            "secret": settings.GMAIL_RELAY_SECRET,
            "to": ",".join(message.to),
            "subject": message.subject,
            "text": message.body,
            "name": name or "MOOV",
        }
        for content, mimetype in getattr(message, "alternatives", []):
            if mimetype == "text/html":
                payload["html"] = content
        request = urllib.request.Request(
            settings.GMAIL_RELAY_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={"content-type": "application/json"},
            method="POST",
        )
        # Google répond par une redirection vers le résultat : urllib la suit automatiquement.
        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8") or "{}")
        if not result.get("ok"):
            raise RuntimeError(f"Relais Gmail : {result.get('error', 'réponse inattendue')}")
