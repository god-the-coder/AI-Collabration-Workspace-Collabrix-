from django.urls import path
from .views import ProfilePageAPIView, UserProfilePageAPIView


urlpatterns = [
    path(
        "me/",
        ProfilePageAPIView.as_view(),
        name="profile-me",
    ),
    path(
        "<uuid:user_id>/",
        UserProfilePageAPIView.as_view(),
        name="profile-detail",
    ),
]
