import hashlib

from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, NotFound

from apps.files.models import File, FileType
from apps.workspaces.models import Workspace, WorkspaceMember, WorkspaceRole
from apps.audit.models import EventLog, EventType, EventResourceType
from common.tasks import enqueue_task, register_task


@register_task("files.cleanup_deleted_storage")
def _cleanup_deleted_file_storage(file_id):
    file_obj = File.objects.filter(id=file_id, is_deleted=True).first()
    if not file_obj or not file_obj.file:
        return {"cleaned": False}
    storage_name = file_obj.file.name
    still_referenced = (
        File.objects
        .filter(file=storage_name, is_deleted=False)
        .exclude(id=file_obj.id)
        .exists()
    )
    if not still_referenced:
        file_obj.file.delete(save=False)
    return {"cleaned": not still_referenced}


def compute_file_checksum(uploaded_file):
    hasher = hashlib.sha256()
    if hasattr(uploaded_file, "chunks"):
        for chunk in uploaded_file.chunks(65536):
            hasher.update(chunk)
    else:
        while True:
            chunk = uploaded_file.read(65536)
            if not chunk:
                break
            hasher.update(chunk)
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)
    return hasher.hexdigest()

IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp", "svg", "bmp"}
DOCUMENT_EXTENSIONS = {"pdf", "doc", "docx", "txt", "md", "csv", "xls", "xlsx", "ppt", "pptx"}
VIDEO_EXTENSIONS = {"mp4", "mov", "avi", "mkv", "webm"}
AUDIO_EXTENSIONS = {"mp3", "wav", "ogg", "m4a"}
ARCHIVE_EXTENSIONS = {"zip", "rar", "7z", "tar", "gz"}


def infer_file_type(extension):
    ext = (extension or "").lower()

    if ext in IMAGE_EXTENSIONS:
        return FileType.IMAGE
    if ext in DOCUMENT_EXTENSIONS:
        return FileType.DOCUMENT
    if ext in VIDEO_EXTENSIONS:
        return FileType.VIDEO
    if ext in AUDIO_EXTENSIONS:
        return FileType.AUDIO
    if ext in ARCHIVE_EXTENSIONS:
        return FileType.ARCHIVE

    return FileType.OTHER


class FileService:

    @staticmethod
    def get_workspace_files(user, workspace_id):

        is_member = WorkspaceMember.objects.filter(
            workspace_id=workspace_id,
            user=user,
        ).exists()

        if not is_member:
            raise PermissionDenied(
                "You don't have access to this workspace."
            )

        return (
            File.objects
            .filter(
                workspace_id=workspace_id,
                is_deleted=False,
            )
            .exclude(workspaces_logo__isnull=False)
            .exclude(projects_logo__isnull=False)
            .select_related("uploaded_by", "uploaded_by__avatar")
            .order_by("-created_at")
        )

    @staticmethod
    def upload_file(user, workspace_id, uploaded_file):

        workspace = Workspace.objects.filter(
            id=workspace_id,
            members__user=user,
        ).first()

        if workspace is None:
            raise PermissionDenied(
                "You don't have access to this workspace."
            )

        extension = (
            uploaded_file.name.rsplit(".", 1)[-1]
            if "." in uploaded_file.name
            else ""
        )
        checksum = compute_file_checksum(uploaded_file)

        existing = (
            File.objects
            .filter(
                workspace=workspace,
                checksum=checksum,
                file_size=uploaded_file.size,
                is_deleted=False,
            )
            .select_related("uploaded_by", "uploaded_by__avatar")
            .first()
        )
        if existing is not None:
            return existing

        file = File.objects.create(
            workspace=workspace,
            uploaded_by=user,
            original_name=uploaded_file.name,
            file=uploaded_file,
            mime_type=uploaded_file.content_type or "application/octet-stream",
            file_type=infer_file_type(extension),
            extension=extension,
            file_size=uploaded_file.size,
            checksum=checksum,
        )

        EventLog.objects.create(
            workspace=workspace,
            actor=user,
            event_type=EventType.FILE_UPLOADED,
            title="File uploaded",
            description=f"{user.username} uploaded '{file.original_name}'.",
            resource_type=EventResourceType.FILE,
            resource_id=file.id,
            metadata={},
        )

        return file

    @staticmethod
    def _get_file_for_management(user, file_id):

        file = (
            File.objects
            .filter(id=file_id, is_deleted=False)
            .select_related("workspace")
            .first()
        )

        if file is None:
            raise NotFound("File not found.")

        membership = WorkspaceMember.objects.filter(
            workspace=file.workspace,
            user=user,
        ).first()

        if membership is None:
            raise PermissionDenied(
                "You don't have access to this workspace."
            )

        is_owner_or_admin = membership.role in [
            WorkspaceRole.OWNER,
            WorkspaceRole.ADMIN,
        ]

        if file.uploaded_by_id != user.id and not is_owner_or_admin:
            raise PermissionDenied(
                "Only the uploader or a workspace admin can manage this file."
            )

        return file

    @staticmethod
    def rename_file(user, file_id, new_name):

        file = FileService._get_file_for_management(user, file_id)

        file.original_name = new_name
        file.save(update_fields=["original_name"])

        return file

    @staticmethod
    def get_file_for_download(user, file_id):
        file = (
            File.objects
            .filter(id=file_id, is_deleted=False)
            .select_related("workspace")
            .first()
        )
        if file is None:
            raise NotFound("File not found.")

        is_member = WorkspaceMember.objects.filter(
            workspace=file.workspace,
            user=user,
        ).exists()
        if not is_member:
            raise PermissionDenied("You don't have access to this file.")
        return file

    @staticmethod
    def delete_file(user, file_id):

        file = FileService._get_file_for_management(user, file_id)

        file.is_deleted = True
        file.deleted_at = timezone.now()
        file.save(update_fields=["is_deleted", "deleted_at"])

        enqueue_task(
            _cleanup_deleted_file_storage,
            str(file.id),
            owner_id=user.id,
            idempotency_key=f"file_cleanup:{file.id}",
            max_retries=1,
            timeout_seconds=15,
            sync_fallback=bool(getattr(settings, "TESTING", False)),
        )

        return {
            "detail": "File deleted successfully."
        }
