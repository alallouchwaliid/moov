"""Vérifie au démarrage que le stockage des fichiers (Supabase S3) accepte l'écriture.

Affiche la configuration sans les secrets (seulement leur longueur) puis tente d'écrire
et de supprimer un petit fichier. N'arrête jamais le démarrage du serveur.
"""

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Teste l'écriture dans le stockage des fichiers (sans afficher les secrets)."

    def handle(self, *args, **options):
        opts = settings.STORAGES["default"].get("OPTIONS", {})
        if not opts:
            self.stdout.write("Stockage : disque local.")
            return
        key, secret = opts.get("access_key", ""), opts.get("secret_key", "")
        self.stdout.write(
            f"Stockage : {opts.get('endpoint_url')} | région {opts.get('region_name')} | "
            f"bucket {opts.get('bucket_name')} | clé {len(key)} caractères | secret {len(secret)} caractères"
            + (" | ATTENTION espaces dans la clé ou le secret" if key != key.strip() or secret != secret.strip() else "")
        )
        try:
            name = default_storage.save("healthcheck/test.txt", ContentFile(b"ok"))
            default_storage.delete(name)
            self.stdout.write("Stockage : écriture OK.")
        except Exception as exc:  # noqa: BLE001 - diagnostic seulement
            self.stdout.write(f"Stockage : ÉCHEC de l'écriture ({exc.__class__.__name__}: {exc})")
