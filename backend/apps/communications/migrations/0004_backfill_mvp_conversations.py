from django.db import migrations


def create_existing_conversations(apps, schema_editor):
    Conversation = apps.get_model("communications", "Conversation")
    ConversationParticipant = apps.get_model(
        "communications",
        "ConversationParticipant",
    )
    Workspace = apps.get_model("workspaces", "Workspace")
    WorkspaceMember = apps.get_model("workspaces", "WorkspaceMember")
    Project = apps.get_model("projects", "Project")
    ProjectMember = apps.get_model("projects", "ProjectMember")

    for workspace in Workspace.objects.all().iterator():
        conversation, _ = Conversation.objects.get_or_create(
            workspace_id=workspace.id,
            conversation_type="GENERAL",
            defaults={"name": workspace.name[:32]},
        )
        for user_id in WorkspaceMember.objects.filter(
            workspace_id=workspace.id,
        ).values_list("user_id", flat=True):
            ConversationParticipant.objects.get_or_create(
                conversation_id=conversation.id,
                user_id=user_id,
            )

    for project in Project.objects.all().iterator():
        conversation, _ = Conversation.objects.get_or_create(
            project_id=project.id,
            defaults={
                "workspace_id": project.workspace_id,
                "conversation_type": "PROJECT",
                "name": project.name[:32],
            },
        )
        for user_id in ProjectMember.objects.filter(
            project_id=project.id,
        ).values_list("user_id", flat=True):
            ConversationParticipant.objects.get_or_create(
                conversation_id=conversation.id,
                user_id=user_id,
            )


class Migration(migrations.Migration):

    dependencies = [
        ("communications", "0003_conversation_mvp_constraints_and_indexes"),
        ("projects", "0001_initial"),
        ("workspaces", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            create_existing_conversations,
            migrations.RunPython.noop,
        ),
    ]
