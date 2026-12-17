"""Crée le compte administrateur à partir de variables d'environnement (ou promeut le compte existant).

Utile sur un hébergeur sans console (offre gratuite Render) :
  DJANGO_SUPERUSER_EMAIL, DJANGO_SUPERUSER_PASSWORD
Sans ces variables, la commande ne fait rien.
"""
import os

from django.core.management.base import BaseCommand

from accounts.models import User


class Command(BaseCommand):
    help = "Crée l'administrateur défini par DJANGO_SUPERUSER_EMAIL / DJANGO_SUPERUSER_PASSWORD."

    def handle(self, *args, **options):
        email = os.environ.get("DJANGO_SUPERUSER_EMAIL", "").strip().lower()
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD", "")
        if not email or not password:
            self.stdout.write("Pas de DJANGO_SUPERUSER_EMAIL/PASSWORD : aucun administrateur créé.")
            return
        user = User.objects.filter(email=email).first()
        if user is not None:
            if user.is_superuser and user.is_staff and user.is_active:
                self.stdout.write(f"Administrateur {email} déjà présent.")
            else:
                # Compte déjà inscrit avec cet email : il devient administrateur (son mot de passe ne change pas).
                user.is_staff = user.is_superuser = user.is_active = True
                user.save(update_fields=["is_staff", "is_superuser", "is_active"])
                self.stdout.write(self.style.SUCCESS(f"Compte {email} promu administrateur."))
            return
        User.objects.create_superuser(email=email, password=password, first_name="Admin", last_name="MOOV")
        self.stdout.write(self.style.SUCCESS(f"Administrateur {email} créé."))
