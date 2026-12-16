"""Copie les fichiers locaux (photos de profil, cartes en attente) vers le stockage configuré (Supabase).

    python manage.py upload_media chemin/vers/media chemin/vers/private_media

À lancer une fois, après avoir importé la base, avec les variables SUPABASE_* définies.
Si le stockage renomme un fichier (accents retirés), les liens en base sont mis à jour.
"""
from pathlib import Path

from django.apps import apps
from django.core.files import File
from django.core.files.storage import storages
from django.core.management.base import BaseCommand
from django.db import models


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
            target = storage.generate_filename(name).replace("\\", "/")
            if not storage.exists(target):
                with path.open("rb") as fh:
                    target = storage.save(target, File(fh, name=path.name))
                count += 1
            if target != name:
                self._rename_references(name, target)
        self.stdout.write(self.style.SUCCESS(f"{count} fichier(s) envoyé(s) vers le stockage {label}."))

    def _rename_references(self, old, new):
        for model in apps.get_models():
            for field in model._meta.get_fields():
                if isinstance(field, models.FileField):
                    updated = model._default_manager.filter(**{field.name: old}).update(**{field.name: new})
                    if updated:
                        self.stdout.write(f"{model.__name__}.{field.name} : {old} -> {new}")
