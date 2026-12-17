from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import DeviceRemoveView, DeviceView, NotificationViewSet

router = DefaultRouter()
router.register("notifications", NotificationViewSet, basename="notification")

urlpatterns = [
    path("devices/", DeviceView.as_view(), name="device-register"),
    path("devices/remove/", DeviceRemoveView.as_view(), name="device-remove"),
] + router.urls
