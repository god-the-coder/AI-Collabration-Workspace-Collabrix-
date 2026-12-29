import os
import re
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from api.v1.notifications.services import NotificationService
from apps.communications.models import (
    Conversation,
    ConversationParticipant,
    ConversationType,
    Message,
    MessageMention,
    MessageReaction,
)
from apps.files.models import AttachmentResourceType, File, FileAttach, FileType
from apps.projects.models import ProjectMember, ProjectRole
from apps.workspaces.models import WorkspaceMember, WorkspaceRole

from .realtime import broadcast_message_event


class CommunicationService:
    EDIT_WINDOW = timedelta(minutes=15)
    MENTION_PATTERN = re.compile(r"(?<!\w)@([A-Za-z0-9_.-]+)")
    MAX_ATTACHMENTS_PER_MESSAGE = 5
    MAX_ATTACHMENT_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB

    @staticmethod
    def _detect_file_type(mime_type):
        mime = (mime_type or "").lower()
        if mime.startswith("image/"):
            return FileType.IMAGE
        if mime.startswith("video/"):
            return FileType.VIDEO
        if mime.startswith("audio/"):
            return FileType.AUDIO
        if any(
            token in mime
            for token in (
                "pdf",
                "msword",
                "wordprocessingml",
                "spreadsheetml",
                "presentationml",
                "text/",
                "csv",
            )
        ):
            return FileType.DOCUMENT
        if any(token in mime for token in ("zip", "tar", "rar", "7z", "gzip")):
            return FileType.ARCHIVE
        return FileType.OTHER

    @staticmethod
    def attach_files_to_messages(messages):
        message_list = list(messages)
        if not message_list:
            return message_list

        message_ids = [msg.id for msg in message_list]
        attachments_by_msg = {msg_id: [] for msg_id in message_ids}
        links = (
            FileAttach.objects
            .filter(
                resource_type=AttachmentResourceType.MESSAGE,
                resource_id__in=message_ids,
                file__is_deleted=False,
            )
            .select_related("file")
            .order_by("created_at")
        )
        for link in links:
            attachments_by_msg[link.resource_id].append(link.file)

        for msg in message_list:
            msg.attached_files = attachments_by_msg.get(msg.id, [])
        return message_list

    @staticmethod
    def _sync_mentions(actor, conversation, message):
        raw_usernames = {
            match.lower()
            for match in CommunicationService.MENTION_PATTERN.findall(message.content)
        }
        if not raw_usernames:
            return []

        participant_users = (
            ConversationParticipant.objects
            .filter(conversation=conversation)
            .exclude(user=actor)
            .select_related("user")
        )
        workspace_member_ids = set(
            WorkspaceMember.objects
            .filter(workspace=conversation.workspace)
            .values_list("user_id", flat=True)
        )
        project_member_ids = None
        if conversation.conversation_type == ConversationType.PROJECT:
            project_member_ids = set(
                ProjectMember.objects
                .filter(project=conversation.project)
                .values_list("user_id", flat=True)
            )

        matched_users = []
        for participant in participant_users:
            user = participant.user
            if user.username.lower() not in raw_usernames:
                continue
            if user.id not in workspace_member_ids:
                continue
            if project_member_ids is not None and user.id not in project_member_ids:
                continue
            matched_users.append(user)

        if not matched_users:
            return []

        existing_user_ids = set(
            MessageMention.objects
            .filter(message=message, mention_user__in=matched_users)
            .values_list("mention_user_id", flat=True)
        )
        newly_mentioned = [u for u in matched_users if u.id not in existing_user_ids]
        if not newly_mentioned:
            return []

        MessageMention.objects.bulk_create(
            [
                MessageMention(message=message, mention_user=user)
                for user in newly_mentioned
            ],
            ignore_conflicts=True,
        )
        NotificationService.message_mentioned(
            actor=actor,
            recipients=newly_mentioned,
            workspace=conversation.workspace,
            conversation=conversation,
            message=message,
        )
        return newly_mentioned

    @staticmethod
    def _get_participant(user, conversation_id):
        participant = (
            ConversationParticipant.objects
            .select_related(
                "conversation",
                "conversation__workspace",
                "conversation__project",
                "last_read_message",
            )
            .filter(conversation_id=conversation_id, user=user)
            .first()
        )

        if participant is None:
            raise NotFound("Conversation not found.")

        conversation = participant.conversation

        if not WorkspaceMember.objects.filter(
            workspace=conversation.workspace,
            user=user,
        ).exists():
            raise PermissionDenied("You don't have access to this workspace.")

        if conversation.conversation_type == ConversationType.PROJECT:
            if not ProjectMember.objects.filter(
                project=conversation.project,
                user=user,
            ).exists():
                raise PermissionDenied("You don't have access to this project.")

        return participant

    @staticmethod
    def list_conversations(user):
        participants = (
            ConversationParticipant.objects
            .filter(user=user)
            .select_related(
                "conversation",
                "conversation__workspace",
                "conversation__project",
                "last_read_message",
            )
        )

        conversations = []
        for participant in participants:
            conversation = participant.conversation

            # Memberships are checked here as well as on every detail action so
            # a stale participant record can never reveal a conversation.
            if not WorkspaceMember.objects.filter(
                workspace=conversation.workspace,
                user=user,
            ).exists():
                continue

            if (
                conversation.conversation_type == ConversationType.PROJECT
                and not ProjectMember.objects.filter(
                    project=conversation.project,
                    user=user,
                ).exists()
            ):
                continue

            messages = (
                Message.objects
                .filter(conversation=conversation)
                .select_related("sender", "sender__avatar")
                .order_by("-created_at")
            )
            latest_message = messages.first()
            unread_messages = messages.exclude(sender=user)

            if participant.last_read_message_id:
                unread_messages = unread_messages.filter(
                    created_at__gt=participant.last_read_message.created_at,
                )

            conversation.latest_message = latest_message
            conversation.unread_count = unread_messages.count()
            conversation.can_moderate = CommunicationService._can_moderate(
                user,
                conversation,
            )
            conversations.append(conversation)

        return sorted(
            conversations,
            key=lambda conversation: (
                conversation.latest_message.created_at
                if conversation.latest_message
                else conversation.created_at
            ),
            reverse=True,
        )

    @staticmethod
    def get_messages(user, conversation_id):
        CommunicationService._get_participant(user, conversation_id)

        return (
            Message.objects
            .filter(conversation_id=conversation_id)
            .select_related("sender", "sender__avatar")
            .prefetch_related("message_reactions", "message_mentions__mention_user")
            .order_by("-created_at")
        )

    @staticmethod
    @transaction.atomic
    def create_message(user, conversation_id, content="", uploaded_files=None):
        participant = CommunicationService._get_participant(user, conversation_id)
        files = list(uploaded_files or [])
        cleaned_content = (content or "").strip()

        if not cleaned_content and not files:
            raise ValidationError("Message content or at least one attachment is required.")

        if len(files) > CommunicationService.MAX_ATTACHMENTS_PER_MESSAGE:
            raise ValidationError(
                f"You can attach at most {CommunicationService.MAX_ATTACHMENTS_PER_MESSAGE} files per message."
            )

        for uploaded in files:
            if uploaded.size > CommunicationService.MAX_ATTACHMENT_SIZE_BYTES:
                raise ValidationError(
                    f"'{uploaded.name}' exceeds the 10 MB attachment size limit."
                )

        message = Message.objects.create(
            conversation=participant.conversation,
            sender=user,
            content=cleaned_content,
        )
        message.sender = user
        message.conversation = participant.conversation

        created_files = []
        for uploaded in files:
            mime_type = getattr(uploaded, "content_type", "") or "application/octet-stream"
            extension = os.path.splitext(uploaded.name)[1].lstrip(".").lower()[:10]
            file_obj = File.objects.create(
                workspace=participant.conversation.workspace,
                uploaded_by=user,
                original_name=uploaded.name[:255],
                file=uploaded,
                mime_type=mime_type[:100],
                file_type=CommunicationService._detect_file_type(mime_type),
                extension=extension,
                file_size=uploaded.size,
            )
            FileAttach.objects.create(
                file=file_obj,
                resource_type=AttachmentResourceType.MESSAGE,
                resource_id=message.id,
                attached_by=user,
            )
            created_files.append(file_obj)

        message.attached_files = created_files
        if cleaned_content:
            CommunicationService._sync_mentions(user, participant.conversation, message)
        transaction.on_commit(
            lambda: broadcast_message_event("message.created", message)
        )
        return message

    @staticmethod
    def _get_message_for_member(user, message_id):
        message = (
            Message.objects
            .select_related(
                "conversation",
                "conversation__workspace",
                "conversation__project",
                "sender",
                "sender__avatar",
            )
            .filter(id=message_id)
            .first()
        )

        if message is None:
            raise NotFound("Message not found.")

        CommunicationService._get_participant(user, message.conversation_id)
        return message

    @staticmethod
    def _can_moderate(user, conversation):
        if conversation.conversation_type == ConversationType.PROJECT:
            return ProjectMember.objects.filter(
                project=conversation.project,
                user=user,
                role=ProjectRole.ADMIN,
            ).exists()

        return WorkspaceMember.objects.filter(
            workspace=conversation.workspace,
            user=user,
            role__in=[WorkspaceRole.OWNER, WorkspaceRole.ADMIN],
        ).exists()

    @staticmethod
    @transaction.atomic
    def update_message(user, message_id, content):
        message = CommunicationService._get_message_for_member(user, message_id)

        if message.is_deleted:
            raise ValidationError("Deleted messages cannot be edited.")

        if message.sender_id != user.id:
            raise PermissionDenied("You can only edit your own messages.")

        if timezone.now() - message.created_at > CommunicationService.EDIT_WINDOW:
            raise ValidationError("Messages can only be edited within 15 minutes.")

        message.content = content
        message.is_edited = True
        message.edited_at = timezone.now()
        message.save(update_fields=["content", "is_edited", "edited_at", "updated_at"])
        CommunicationService._sync_mentions(user, message.conversation, message)
        transaction.on_commit(
            lambda: broadcast_message_event("message.updated", message)
        )
        return message

    @staticmethod
    @transaction.atomic
    def delete_message(user, message_id):
        message = CommunicationService._get_message_for_member(user, message_id)

        if message.is_deleted:
            return message

        if message.sender_id != user.id and not CommunicationService._can_moderate(
            user,
            message.conversation,
        ):
            raise PermissionDenied(
                "Only the sender or an authorized conversation admin can delete this message."
            )

        message.is_deleted = True
        message.deleted_by = user
        message.deleted_at = timezone.now()
        message.is_pinned = False
        message.pinned_by = None
        message.pinned_at = None
        message.save(
            update_fields=[
                "is_deleted",
                "deleted_by",
                "deleted_at",
                "is_pinned",
                "pinned_by",
                "pinned_at",
                "updated_at",
            ]
        )
        transaction.on_commit(
            lambda: broadcast_message_event("message.deleted", message)
        )
        return message

    @staticmethod
    def search_messages(user, conversation_id, query):
        CommunicationService._get_participant(user, conversation_id)
        cleaned = (query or "").strip()
        if not cleaned:
            return []

        messages = (
            Message.objects
            .filter(
                conversation_id=conversation_id,
                is_deleted=False,
                content__icontains=cleaned,
            )
            .select_related("sender", "sender__avatar")
            .prefetch_related("message_reactions", "message_mentions__mention_user")
            .order_by("-created_at")[:50]
        )
        return CommunicationService.attach_files_to_messages(messages)

    @staticmethod
    def get_pinned_messages(user, conversation_id):
        CommunicationService._get_participant(user, conversation_id)
        return (
            Message.objects
            .filter(conversation_id=conversation_id, is_pinned=True, is_deleted=False)
            .select_related("sender", "sender__avatar")
            .prefetch_related("message_reactions", "message_mentions__mention_user")
            .order_by("-pinned_at", "-created_at")
        )

    @staticmethod
    @transaction.atomic
    def toggle_pin_message(user, message_id):
        message = CommunicationService._get_message_for_member(user, message_id)

        if message.is_deleted:
            raise ValidationError("Deleted messages cannot be pinned.")

        if not CommunicationService._can_moderate(user, message.conversation):
            raise PermissionDenied(
                "Only authorized conversation admins can pin or unpin messages."
            )

        if message.is_pinned:
            message.is_pinned = False
            message.pinned_by = None
            message.pinned_at = None
        else:
            message.is_pinned = True
            message.pinned_by = user
            message.pinned_at = timezone.now()

        message.save(
            update_fields=["is_pinned", "pinned_by", "pinned_at", "updated_at"]
        )
        transaction.on_commit(
            lambda: broadcast_message_event("message.updated", message)
        )
        return message

    @staticmethod
    @transaction.atomic
    def toggle_reaction(user, message_id, reaction):
        message = CommunicationService._get_message_for_member(user, message_id)

        if message.is_deleted:
            raise ValidationError("Cannot react to a deleted message.")

        existing = MessageReaction.objects.filter(
            message=message,
            user=user,
            reaction=reaction,
        ).first()

        if existing:
            existing.delete()
        else:
            MessageReaction.objects.create(
                message=message,
                user=user,
                reaction=reaction,
            )

        message = (
            Message.objects
            .select_related(
                "conversation",
                "conversation__workspace",
                "conversation__project",
                "sender",
                "sender__avatar",
            )
            .prefetch_related("message_reactions")
            .get(id=message.id)
        )
        transaction.on_commit(
            lambda: broadcast_message_event("message.updated", message)
        )
        return message

    @staticmethod
    @transaction.atomic
    def mark_conversation_read(user, conversation_id):
        participant = CommunicationService._get_participant(user, conversation_id)
        latest_message = (
            Message.objects
            .filter(conversation_id=conversation_id)
            .order_by("-created_at")
            .first()
        )

        if participant.last_read_message_id != getattr(latest_message, "id", None):
            participant.last_read_message = latest_message
            participant.save(update_fields=["last_read_message"])

        return {"conversation_id": str(conversation_id), "unread_count": 0}
