from django.contrib import admin, messages
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.utils.html import format_html

from .models import Community, Membership, University
from .views import notify_membership_decision


class CommunityInline(admin.TabularInline):
    model = Community
    extra = 0
    fields = ["short_name", "name", "city", "is_active"]


@admin.register(University)
class UniversityAdmin(admin.ModelAdmin):
    list_display = ["short_name", "name", "city", "email_domains"]
    search_fields = ["name", "short_name", "email_domains"]
    inlines = [CommunityInline]


@admin.register(Community)
class CommunityAdmin(admin.ModelAdmin):
    list_display = ["__str__", "name", "university", "is_active", "verified_members"]
    list_filter = ["is_active", "university", "city"]
    search_fields = ["name", "short_name", "city", "university__name"]

    @admin.display(description="membres vérifiés")
    def verified_members(self, obj):
        return obj.memberships.filter(status="verified").count()


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ["user", "community", "status", "method", "school_email", "card_link", "expires_at", "created_at"]
    list_filter = ["status", "method", "community__university", "community"]
    search_fields = ["user__email", "user__first_name", "user__last_name", "school_email", "community__short_name"]
    readonly_fields = ["card_preview", "verified_at", "created_at", "updated_at"]
    exclude = ["card_image"]
    raw_id_fields = ["user"]
    actions = ["approve", "reject"]

    def get_urls(self):
        custom = [
            path("<int:pk>/card/", self.admin_site.admin_view(self.card_view), name="communities_membership_card"),
        ]
        return custom + super().get_urls()

    def card_view(self, request, pk):
        """Photo de la carte, visible uniquement par le personnel du back-office."""
        membership = get_object_or_404(Membership, pk=pk)
        if not membership.card_image:
            raise Http404("Pas de carte (déjà traitée ou supprimée).")
        return FileResponse(membership.card_image.open("rb"))

    @admin.display(description="carte")
    def card_link(self, obj):
        if not obj.card_image:
            return "—"
        return format_html('<a href="{}" target="_blank">Voir la carte</a>', reverse("admin:communities_membership_card", args=[obj.pk]))

    @admin.display(description="photo de la carte")
    def card_preview(self, obj):
        if not obj.card_image:
            return "Aucune photo (vérification par email, ou photo supprimée après décision)."
        url = reverse("admin:communities_membership_card", args=[obj.pk])
        return format_html('<a href="{0}" target="_blank"><img src="{0}" style="max-width:420px;border-radius:8px"></a>', url)

    @admin.action(description="✅ Valider (carte conforme)")
    def approve(self, request, queryset):
        n = 0
        for m in queryset.exclude(status=Membership.Status.VERIFIED):
            m.mark_verified(Membership.Method.CARD if m.method == Membership.Method.CARD else m.method)
            m.save()
            notify_membership_decision(m)
            n += 1
        self.message_user(request, f"{n} appartenance(s) validée(s). Les photos des cartes ont été supprimées.")

    @admin.action(description="❌ Refuser (carte illisible ou non conforme)")
    def reject(self, request, queryset):
        n = 0
        for m in queryset.exclude(status=Membership.Status.REJECTED):
            m.status = Membership.Status.REJECTED
            m.rejection_reason = m.rejection_reason or "Carte illisible ou non conforme."
            m.delete_card()
            m.save()
            notify_membership_decision(m)
            n += 1
        self.message_user(request, f"{n} demande(s) refusée(s).", level=messages.WARNING)
