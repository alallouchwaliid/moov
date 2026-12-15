"""Copie les fichiers locaux (photos de profil, cartes en attente) vers le stockage configuré (Supabase).

    python manage.py upload_media chemin/vers/media chemin/vers/private_media

À lancer une fois, après avoir importé la base, avec les variables SUPABASE_* définies.
"""
from pathlib import Path

from django.core.files import File
from django.core.files.storage import storages
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Envoie les dossiers media (public) et private_media (cartes) vers le stockage configuré."

    def add_arguments(self, parser):
        parser.add_argument("media_dir")
        parser.add_argument("private_dir", nargs="?")

    def handle(self, *args, media_dir, private_dir=None, **options):
        self._copy(Path(media_dir), storages["default"], "public")
        if private_dir:
            self._copy(Path(private_dir), storages["private"], "privé")

    def _copy(self, root, storage, label):
        if not root.is_dir():
            self.stdout.write(self.style.WARNING(f"Dossier absent : {root}"))
            return
        count = 0
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            name = path.relative_to(root).as_posix()
            if storage.exists(name):
                continue
            with path.open("rb") as fh:
                storage.save(name, File(fh, name=path.name))
            count += 1
        self.stdout.write(self.style.SUCCESS(f"{count} fichier(s) envoyé(s) vers le stockage {label}."))
