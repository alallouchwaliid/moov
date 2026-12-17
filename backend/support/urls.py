from django.urls import path
from rest_framework.routers import DefaultRouter

from . import staff
from .views import ComplaintViewSet

router = DefaultRouter()
router.register("complaints", ComplaintViewSet, basename="complaint")
router.register("staff/cards", staff.StaffCardViewSet, basename="staff-card")
router.register("staff/complaints", staff.StaffComplaintViewSet, basename="staff-complaint")
router.register("staff/sos", staff.StaffSosViewSet, basename="staff-sos")
router.register("staff/users", staff.StaffUserViewSet, basename="staff-user")
router.register("staff/reviews", staff.StaffReviewViewSet, basename="staff-review")

urlpatterns = [
    path("staff/dashboard/", staff.DashboardView.as_view(), name="staff-dashboard"),
    path("staff/card-image/<str:token>/", staff.card_image, name="staff-card-image"),
] + router.urls
