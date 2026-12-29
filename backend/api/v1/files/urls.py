from django.urls import path

from .views import FileDetailAPIView, FileDownloadAPIView

urlpatterns = [
    path(
        "<uuid:file_id>/",
        FileDetailAPIView.as_view()
    ),
    path(
        "<uuid:file_id>/download/",
        FileDownloadAPIView.as_view(),
        name="file-download",
    ),
]
