from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from common.tasks import get_queue_metrics, get_task_status, retry_task


def _public_state(state):
    return {k: v for k, v in state.items() if not k.startswith("_")}


class JobStatusAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, job_id):
        state = get_task_status(job_id)
        if not state:
            raise NotFound("Background job not found.")
        if state.get("owner_id") != str(request.user.id):
            raise PermissionDenied("You do not have access to this job.")
        return Response(_public_state(state), status=status.HTTP_200_OK)


class JobRetryAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, job_id):
        res = retry_task(job_id, owner_id=request.user.id)
        if res is None:
            raise NotFound("Background job not found.")
        if res == "forbidden":
            raise PermissionDenied("You do not have access to this job.")
        if res == "unretryable":
            raise ValidationError("This job cannot be retried.")
        return Response(_public_state(res), status=status.HTTP_202_ACCEPTED)


class JobMetricsAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(get_queue_metrics(), status=status.HTTP_200_OK)
