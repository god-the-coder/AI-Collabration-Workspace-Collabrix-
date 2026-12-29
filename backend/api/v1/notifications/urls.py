from rest_framework.urls import path
from .views import (
    NotificationListAPIView,
    NotificationMarkReadAPIView,
    NotificationMarkAllReadAPIView,
    NotificationDeleteAPIView,
    NotificationClearAllAPIView,
)

urlpatterns = [
    path(
        "all/",
        NotificationListAPIView.as_view()
    ),
    path(
        "mark-all-read/",
        NotificationMarkAllReadAPIView.as_view()
    ),
    path(
        "clear/",
        NotificationClearAllAPIView.as_view()
    ),
    path(
        "<uuid:notification_id>/read/",
        NotificationMarkReadAPIView.as_view()
    ),
    path(
        "<uuid:notification_id>/",
        NotificationDeleteAPIView.as_view()
    ),
]
