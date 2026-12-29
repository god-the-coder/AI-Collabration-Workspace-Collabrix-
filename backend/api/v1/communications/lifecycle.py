"""Keep chat conversations aligned with workspace and project membership."""

from apps.communications.models import (
    Conversation,
    ConversationParticipant,
    ConversationType,
)


class ConversationLifecycleService:
    @staticmethod
    def ensure_workspace_conversation(workspace, owner):
        conversation, _ = Conversation.objects.get_or_create(
            workspace=workspace,
            conversation_type=ConversationType.GENERAL,
            defaults={"name": workspace.name[:32]},
        )
        ConversationParticipant.objects.get_or_create(
            conversation=conversation,
            user=owner,
        )
        return conversation

    @staticmethod
    def add_workspace_member(workspace, user):
        conversation = ConversationLifecycleService.ensure_workspace_conversation(
            workspace=workspace,
            owner=workspace.owner,
        )
        ConversationParticipant.objects.get_or_create(
            conversation=conversation,
            user=user,
        )
        return conversation

    @staticmethod
    def remove_workspace_member(workspace, user):
        """Remove access to every workspace and project chat in this workspace."""
        ConversationParticipant.objects.filter(
            conversation__workspace=workspace,
            user=user,
        ).delete()

    @staticmethod
    def ensure_project_conversation(project, owner):
        conversation, _ = Conversation.objects.get_or_create(
            project=project,
            defaults={
                "workspace": project.workspace,
                "conversation_type": ConversationType.PROJECT,
                "name": project.name[:32],
            },
        )
        ConversationParticipant.objects.get_or_create(
            conversation=conversation,
            user=owner,
        )
        return conversation

    @staticmethod
    def add_project_member(project, user):
        conversation = ConversationLifecycleService.ensure_project_conversation(
            project=project,
            owner=project.owner,
        )
        ConversationParticipant.objects.get_or_create(
            conversation=conversation,
            user=user,
        )
        return conversation

    @staticmethod
    def remove_project_member(project, user):
        ConversationParticipant.objects.filter(
            conversation__project=project,
            user=user,
        ).delete()
