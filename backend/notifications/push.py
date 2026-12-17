"""Notifications push sur les téléphones, par Firebase Cloud Messaging (API HTTP v1, gratuite).

Configuration : variable FIREBASE_SERVICE_ACCOUNT = contenu du fichier JSON du « compte de service »
Firebase (Paramètres du projet > Comptes de service > Générer une nouvelle clé privée).
Sans cette variable, rien n'est envoyé (les notifications restent visibles dans l'app).
"""
import json
import logging
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import jwt
from django.conf import settings

logger = logging.getLogger(__name__)

TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
_cache = {"token": None, "expires": 0.0}
_lock = threading.Lock()


def _service_account():
    raw = settings.FIREBASE_SERVICE_ACCOUNT
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        logger.error("FIREBASE_SERVICE_ACCOUNT n'est pas un JSON valide : push désactivé.")
        return None


def is_enabled():
    return _service_account() is not None


def _access_token(account):
    """Jeton OAuth Google (valable 1 h), gardé en mémoire et renouvelé avant expiration."""
    with _lock:
        if _cache["token"] and _cache["expires"] - 60 > time.time():
            return _cache["token"]
        now = int(time.time())
        assertion = jwt.encode(
            {"iss": account["client_email"], "scope": SCOPE, "aud": TOKEN_URL, "iat": now, "exp": now + 3600},
            account["private_key"],
            algorithm="RS256",
        )
        body = urllib.parse.urlencode(
            {"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion}
        ).encode()
        with urllib.request.urlopen(urllib.request.Request(TOKEN_URL, data=body), timeout=15) as res:
            data = json.loads(res.read())
        _cache.update(token=data["access_token"], expires=time.time() + data.get("expires_in", 3600))
        return _cache["token"]


def _send_one(account, token, title, body, data):
    """Envoie à un téléphone. Renvoie False si le jeton n'est plus valide (app désinstallée…)."""
    url = f"https://fcm.googleapis.com/v1/projects/{account['project_id']}/messages:send"
    message = {
        "message": {
            "token": token,
            "notification": {"title": title, "body": body},
            "data": {k: str(v) for k, v in data.items() if v is not None},
            "android": {"priority": "high", "notification": {"channel_id": "moov", "sound": "default"}},
        }
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(message).encode(),
        headers={"Authorization": f"Bearer {_access_token(account)}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=15):
            return True
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        if exc.code == 404 or "UNREGISTERED" in detail or ("INVALID_ARGUMENT" in detail and "token" in detail):
            return False
        logger.warning("Push refusé par Firebase (%s) : %s", exc.code, detail[:300])
        return True


def send_to_user(user_id, title, body, data):
    """Envoie la notification à tous les téléphones du membre (en arrière-plan, sans ralentir l'API)."""
    account = _service_account()
    if account is None:
        return

    def run():
        from .models import Device

        for device in Device.objects.filter(user_id=user_id):
            try:
                if not _send_one(account, device.token, title, body, data):
                    device.delete()  # jeton périmé : on l'oublie
            except Exception:
                logger.exception("Échec de l'envoi push à l'appareil %s", device.pk)

    if settings.PUSH_SYNC:
        run()
    else:
        threading.Thread(target=run, daemon=True).start()
