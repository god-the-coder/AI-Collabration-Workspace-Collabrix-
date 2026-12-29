from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from api.v1.notifications.services import NotificationService
from api.v1.notifications.serializers import NotificationListSerializer, NotificationSerializer


class NotificationListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
     try:
        page = request.query_params.get("page", 1)
        page_size = request.query_params.get("page_size", 30)
        unread_param = str(request.query_params.get("unread", "")).lower() in ("1", "true", "yes")
        query = request.query_params.get("q", "")

        data = NotificationService.get_notifications(
            request.user,
            page=page,
            page_size=page_size,
            unread_only=unread_param,
            query=query,
        )

        serializer = NotificationListSerializer(data)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK
        )
     except Exception as e:
        print(type(e))
        print(e)
        raise


class NotificationMarkReadAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, notification_id):
        notification = NotificationService.mark_as_read(
            user=request.user,
            notification_id=notification_id,
        )

        serializer = NotificationSerializer(notification)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )


class NotificationMarkAllReadAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = NotificationService.mark_all_as_read(user=request.user)

        return Response(
            data,
            status=status.HTTP_200_OK,
        )


class NotificationDeleteAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, notification_id):
        data = NotificationService.delete_notification(
            user=request.user,
            notification_id=notification_id,
        )

        return Response(
            data,
            status=status.HTTP_200_OK,
        )


class NotificationClearAllAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request):
        data = NotificationService.clear_all(user=request.user)

        return Response(
            data,
            status=status.HTTP_200_OK,
        )


