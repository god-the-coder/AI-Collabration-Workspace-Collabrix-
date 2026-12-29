from django.http import FileResponse
from rest_framework import generics
from rest_framework.exceptions import NotFound
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .serializers import FileSerializer, FileUploadSerializer, FileRenameSerializer
from .services import FileService


class WorkspaceFilesAPIView(generics.ListAPIView):

    permission_classes = [IsAuthenticated]
    serializer_class = FileSerializer

    def get_queryset(self):
        return FileService.get_workspace_files(
            user=self.request.user,
            workspace_id=self.kwargs["workspace_id"],
        )

    def post(self, request, workspace_id):
        try:
            serializer = FileUploadSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)

            file = FileService.upload_file(
                user=request.user,
                workspace_id=workspace_id,
                uploaded_file=serializer.validated_data["file"],
            )

            return Response(
                FileSerializer(file, context={"request": request}).data
            )
        except Exception as e:
            print(type(e))
            print(e)
            raise


class FileDetailAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def patch(self, request, file_id):
        try:
            serializer = FileRenameSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)

            file = FileService.rename_file(
                user=request.user,
                file_id=file_id,
                new_name=serializer.validated_data["original_name"],
            )

            return Response(
                FileSerializer(file, context={"request": request}).data
            )
        except Exception as e:
            print(type(e))
            print(e)
            raise

    def delete(self, request, file_id):
        try:
            data = FileService.delete_file(
                user=request.user,
                file_id=file_id,
            )

            return Response(data)
        except Exception as e:
            print(type(e))
            print(e)
            raise


class FileDownloadAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, file_id):
        file_obj = FileService.get_file_for_download(user=request.user, file_id=file_id)
        if not file_obj.file:
            raise NotFound("File content is unavailable.")

        return FileResponse(
            file_obj.file.open("rb"),
            as_attachment=True,
            filename=file_obj.original_name,
            content_type=file_obj.mime_type or "application/octet-stream",
        )
