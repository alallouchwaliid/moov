from django.contrib import admin

from .models import Complaint


@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    list_display = ["created_at", "kind", "category", "author", "target_user", "trip", "status"]
    list_filter = ["status", "kind", "category"]
    search_fields = ["message", "author__email", "target_user__email"]
    raw_id_fields = ["author", "target_user", "trip", "handled_by"]
