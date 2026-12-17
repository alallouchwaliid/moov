from django.contrib import admin
from django.utils.html import format_html

from bookings.models import Booking

from .models import SavedRoute, SosAlert, Trip


class BookingInline(admin.TabularInline):
    model = Booking
    extra = 0
    fields = ["reference", "passenger", "seats", "status", "created_at"]
    readonly_fields = ["reference", "created_at"]


@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    list_display = ["__str__", "driver", "seats_total", "price_per_seat", "status", "created_at"]
    list_filter = ["status", "departure_city", "arrival_city"]
    search_fields = ["departure_city", "arrival_city", "driver__email", "driver__last_name"]
    date_hierarchy = "departure_time"
    autocomplete_fields = ["driver"]
    inlines = [BookingInline]
    actions = ["cancel_trips"]

    @admin.action(description="Annuler les trajets sélectionnés (modération)")
    def cancel_trips(self, request, queryset):
        n = queryset.filter(status=Trip.Status.PUBLISHED).update(status=Trip.Status.CANCELLED)
        self.message_user(request, f"{n} trajet(s) annulé(s).")


@admin.register(SavedRoute)
class SavedRouteAdmin(admin.ModelAdmin):
    list_display = ["__str__", "user", "created_at"]


@admin.register(SosAlert)
class SosAlertAdmin(admin.ModelAdmin):
    """Alertes d'urgence : à rappeler en priorité, puis cocher « traitée » et noter le suivi."""

    list_display = ["created_at", "user", "trip", "action", "carte", "handled"]
    list_filter = ["handled", "action"]
    list_editable = ["handled"]
    search_fields = ["user__email", "user__last_name", "trip__departure_city", "trip__arrival_city"]
    raw_id_fields = ["user", "trip"]
    readonly_fields = ["created_at", "carte"]

    @admin.display(description="position")
    def carte(self, obj):
        return format_html('<a href="{}" target="_blank">Voir sur la carte</a>', obj.map_url) if obj.map_url else "—"

