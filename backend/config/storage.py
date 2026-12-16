"""Stockage Supabase (S3) : Supabase refuse les noms de fichiers avec accents ou caractères spéciaux."""
import re
import unicodedata

from storages.backends.s3 import S3Storage


def ascii_name(name):
    """« Capture d’écran 2026.png » -> « Capture_decran_2026.png » (dossiers conservés)."""
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    return "/".join(re.sub(r"[^A-Za-z0-9._-]+", "_", part).strip("_") or "fichier" for part in name.split("/"))


class SupabaseStorage(S3Storage):
    def get_valid_name(self, name):
        return ascii_name(super().get_valid_name(name))
