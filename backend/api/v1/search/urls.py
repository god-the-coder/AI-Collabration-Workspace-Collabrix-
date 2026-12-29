from django.urls import path

from api.v1.search.views import GlobalSearchAPIView

urlpatterns = [
    path("", GlobalSearchAPIView.as_view(), name="global-search"),
]
