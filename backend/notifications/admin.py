from django.contrib import admin

from .models import Device, Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ["recipient", "kind", "title", "is_read", "created_at"]
    list_filter = ["kind", "is_read"]
    raw_id_fields = ["recipient", "trip", "booking"]


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ["user", "platform", "last_seen", "created_at"]
    list_filter = ["platform"]
    raw_id_fields = ["user"]
    readonly_fields = ["token", "created_at", "last_seen"]
