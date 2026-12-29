from rest_framework import serializers

from apps.files.models import File
from apps.accounts.models import UserModel

MAX_UPLOAD_SIZE = 50 * 1024 * 1024  # 50 MB
BLOCKED_EXTENSIONS = {
    "exe", "bat", "cmd", "sh", "msi", "ps1", "vbs", "com", "scr", "pif", "jar",
}


class FileUploaderSerializer(serializers.ModelSerializer):
    avatar = serializers.SerializerMethodField()
    initials = serializers.SerializerMethodField()

    class Meta:
        model = UserModel
        fields = [
            "id",
            "username",
            "avatar",
            "initials",
        ]

    def get_avatar(self, obj):
        if obj.avatar:
            return obj.avatar.file.url
        return None

    def get_initials(self, obj):
        first = obj.first_name[:1].upper() if obj.first_name else ""
        last = obj.last_name[:1].upper() if obj.last_name else ""

        if first or last:
            return f"{first}{last}"

        return obj.username[:2].upper() if obj.username else ""


class FileSerializer(serializers.ModelSerializer):
    uploaded_by = FileUploaderSerializer(read_only=True)
    url = serializers.SerializerMethodField()

    class Meta:
        model = File
        fields = [
            "id",
            "original_name",
            "extension",
            "mime_type",
            "file_type",
            "file_size",
            "url",
            "uploaded_by",
            "created_at",
        ]

    def get_url(self, obj):
        return obj.file.url if obj.file else None


class FileUploadSerializer(serializers.Serializer):

    file = serializers.FileField(required=True)

    def validate_file(self, value):
        if value.size > MAX_UPLOAD_SIZE:
            raise serializers.ValidationError(
                "File is too large. Maximum upload size is 50MB."
            )
        ext = value.name.rsplit(".", 1)[-1].lower() if "." in value.name else ""
        if ext in BLOCKED_EXTENSIONS:
            raise serializers.ValidationError(
                f"Files with .{ext} extension are not permitted for security reasons."
            )
        return value


class FileRenameSerializer(serializers.Serializer):

    original_name = serializers.CharField(
        required=True,
        max_length=255,
        allow_blank=False,
    )
