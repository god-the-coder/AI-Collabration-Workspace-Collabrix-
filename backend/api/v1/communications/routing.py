from django.urls import path

from .consumers import ChatConsumer

websocket_urlpatterns = [
    path("ws/communications/", ChatConsumer.as_asgi()),
]
