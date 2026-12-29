from django.urls import path

from .views import FileDetailAPIView

urlpatterns = [
    path(
        "<uuid:file_id>/",
        FileDetailAPIView.as_view()
    ),
]
