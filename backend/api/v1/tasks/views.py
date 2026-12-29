from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.exceptions import ValidationError, PermissionDenied, NotFound

from apps.workspaces.models import Workspace

from api.v1.tasks.services import TaskActionService, TaskService, TaskCommentService
from api.v1.tasks.serializers import (
    CreateTaskSerializer,
    CreateTaskResponseSerializer,
    UpdateTaskSerializer,
    TaskCommentSerializer,
    TaskCommentInputSerializer,
)
from api.v1.projects.serializers import TaskCardSerializer

from api.v1.tasks.services import GlobalTaskService, TaskDetailService
from api.v1.tasks.serializers import GlobalTaskResponseSerializer, TaskDetailSerializer


class CompleteTaskAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, task_id):

        try:
            task = TaskActionService.complete_task(user=request.user, task_id=task_id)

            # return updated task using TaskCardSerializer
            serializer = TaskCardSerializer(task)

            return Response(serializer.data, status=status.HTTP_200_OK)
        except ValidationError:
            raise
        except PermissionDenied:
            raise
        except Exception:
            raise



class DeleteTaskAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, task_id):
        serializer = UpdateTaskSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        task = TaskActionService.update_task(
            user=request.user,
            task_id=task_id,
            validated_data=serializer.validated_data,
        )
        return Response(TaskDetailSerializer(task).data, status=status.HTTP_200_OK)

    def put(self, request, task_id):
        return self.patch(request, task_id)

    def delete(self, request, task_id):
    
        try:
            result = TaskActionService.delete_task(user=request.user, task_id=task_id)
            return Response(result, status=status.HTTP_200_OK)
        except PermissionDenied:
            raise
        except Exception:
            raise



class CreateTaskAPIView(APIView):


    permission_classes = [IsAuthenticated]

    def post(self, request, workspace_id):

        workspace = Workspace.objects.filter(
            id=workspace_id
        ).first()

        if workspace is None:
            raise NotFound("Workspace not found.")

        serializer = CreateTaskSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        task = TaskService.create_task(
            user=request.user,
            workspace=workspace,
            validated_data=serializer.validated_data
        )

        return Response(
            CreateTaskResponseSerializer(task).data,
            status=status.HTTP_201_CREATED
        )



class GlobalTaskAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):

        try:
            data = GlobalTaskService.get_global_tasks(
                user=request.user
            )

            serializer = GlobalTaskResponseSerializer(data)

            return Response(
                serializer.data,
                status=status.HTTP_200_OK
            )

        except Exception:
            raise


class TaskDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, task_id):
        task = TaskDetailService.get_task_detail(
            user=request.user,
            task_id=task_id,
        )

        serializer = TaskDetailSerializer(task)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )


class TaskCommentsAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, task_id):
        comments = TaskCommentService.list_comments(user=request.user, task_id=task_id)
        return Response(TaskCommentSerializer(comments, many=True).data, status=status.HTTP_200_OK)

    def post(self, request, task_id):
        serializer = TaskCommentInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = TaskCommentService.create_comment(
            user=request.user,
            task_id=task_id,
            content=serializer.validated_data["content"],
        )
        return Response(TaskCommentSerializer(comment).data, status=status.HTTP_201_CREATED)


class TaskCommentDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, comment_id):
        serializer = TaskCommentInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = TaskCommentService.update_comment(
            user=request.user,
            comment_id=comment_id,
            content=serializer.validated_data["content"],
        )
        return Response(TaskCommentSerializer(comment).data, status=status.HTTP_200_OK)

    def delete(self, request, comment_id):
        result = TaskCommentService.delete_comment(user=request.user, comment_id=comment_id)
        return Response(result, status=status.HTTP_200_OK)


