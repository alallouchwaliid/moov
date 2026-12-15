"""Vérifie la configuration email : python manage.py test_email adresse@exemple.ma"""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from accounts.emails import send_code_email


class Command(BaseCommand):
    help = "Envoie un email de test pour vérifier la configuration SMTP (Gmail)."

    def add_arguments(self, parser):
        parser.add_argument("to", help="Adresse qui doit recevoir l'email de test")

    def handle(self, *args, to, **options):
        if not settings.EMAIL_CONFIGURED:
            raise CommandError(
                "Aucun serveur SMTP configuré : ajoute EMAIL_HOST, EMAIL_HOST_USER et EMAIL_HOST_PASSWORD "
                "dans backend/.env (voir DEPLOIEMENT.md), puis relance."
            )
        self.stdout.write(f"Serveur : {settings.EMAIL_HOST}:{settings.EMAIL_PORT} — compte : {settings.EMAIL_HOST_USER}")
        self.stdout.write(f"Expéditeur : {settings.DEFAULT_FROM_EMAIL}")
        try:
            send_code_email(
                to=to,
                subject="MOOV – email de test",
                first_name="",
                badge="✅ Test",
                title="L'envoi d'emails fonctionne",
                intro="Si tu lis ceci, MOOV peut envoyer ses emails. Voici à quoi ressemble un code de vérification.",
                code="123456",
            )
        except Exception as exc:
            raise CommandError(f"Échec de l'envoi : {exc.__class__.__name__}: {exc}") from exc
        self.stdout.write(self.style.SUCCESS(f"Email envoyé à {to}. Pense à regarder dans les spams."))
