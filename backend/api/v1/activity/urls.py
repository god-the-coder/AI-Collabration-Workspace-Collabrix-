from django.urls import path

from .views import MyActivityAPIView

urlpatterns = [
    path(
        "me/",
        MyActivityAPIView.as_view()
    ),
]
