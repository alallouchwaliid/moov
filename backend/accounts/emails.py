"""Emails MOOV : version HTML aux couleurs de l'application + version texte de secours."""
from email.mime.image import MIMEImage
from pathlib import Path

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

LOGO_PATH = Path(__file__).resolve().parent / "email_assets" / "logo.jpeg"
LOGO_CID = "moov-logo"


def send_code_email(*, to, subject, first_name, title, intro, code, badge="", tip="", safe_note=""):
    """Envoie un email contenant un code à 6 chiffres (vérification d'école, mot de passe oublié…)."""
    logo_url = settings.EMAIL_LOGO_URL
    has_logo = not logo_url and LOGO_PATH.exists()  # logo intégré seulement sans lien public
    context = {
        "subject": subject,
        "preheader": f"Ton code MOOV : {code} (valable 15 minutes)",
        "first_name": first_name,
        "title": title,
        "intro": intro,
        "code": code,
        "badge": badge,
        "tip": tip,
        "safe_note": safe_note,
        "to": to,
        "logo_src": logo_url or (f"cid:{LOGO_CID}" if has_logo else ""),
    }
    text = (
        f"Ton code de vérification MOOV : {code}\n\nBonjour {first_name},\n\n{intro}\n\n"
        "Il est valable 15 minutes. Saisis-le dans l'application MOOV.\n"
        f"Si tu n'es pas à l'origine de cette demande, ignore cet email{' : ' + safe_note if safe_note else ''}.\n\n"
        "— L'équipe MOOV"
    )
    message = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [to])
    message.attach_alternative(render_to_string("emails/code.html", context), "text/html")
    if has_logo:
        message.mixed_subtype = "related"  # le logo s'affiche dans l'email, pas en pièce jointe
        logo = MIMEImage(LOGO_PATH.read_bytes(), "jpeg")
        logo.add_header("Content-ID", f"<{LOGO_CID}>")
        logo.add_header("Content-Disposition", "inline", filename="moov.jpg")
        message.attach(logo)
    message.send()
