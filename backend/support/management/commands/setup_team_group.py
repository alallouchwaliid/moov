"""Crée ou met à jour le groupe « Équipe MOOV » : les droits d'un membre simple de l'équipe.

Il valide les cartes, traite réclamations et SOS, modère avis et trajets, consulte les membres.
Il ne peut ni créer d'administrateur, ni changer un mot de passe, ni supprimer des données.
"""
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand

GROUP = "Équipe MOOV"
RIGHTS = {
    ("communities", "membership"): ["view", "change"],
    ("communities", "community"): ["view"],
    ("communities", "university"): ["view"],
    ("support", "complaint"): ["view", "change"],
    ("trips", "sosalert"): ["view", "change"],
    ("trips", "trip"): ["view", "change"],
    ("bookings", "booking"): ["view"],
    ("reviews", "review"): ["view", "change"],
    ("accounts", "user"): ["view", "change"],
    ("accounts", "vehicle"): ["view"],
    ("notifications", "notification"): ["view"],
}


class Command(BaseCommand):
    help = "Crée le groupe « Équipe MOOV » avec les droits d'un membre simple de l'équipe."

    def handle(self, *args, **options):
        group, _ = Group.objects.get_or_create(name=GROUP)
        perms = []
        for (app, model), actions in RIGHTS.items():
            for action in actions:
                perm = Permission.objects.filter(content_type__app_label=app, codename=f"{action}_{model}").first()
                if perm:
                    perms.append(perm)
        group.permissions.set(perms)
        self.stdout.write(f"Groupe « {GROUP} » : {len(perms)} droits.")
