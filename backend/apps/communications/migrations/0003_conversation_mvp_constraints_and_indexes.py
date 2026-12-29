# Generated for the Collabrix chat MVP.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("communications", "0002_initial"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="conversation",
            constraint=models.UniqueConstraint(
                condition=models.Q(("conversation_type", "GENERAL")),
                fields=("workspace",),
                name="unique_general_conversation_per_workspace",
            ),
        ),
        migrations.AddConstraint(
            model_name="conversation",
            constraint=models.CheckConstraint(
                condition=(
                    ~models.Q(("conversation_type", "PROJECT"))
                    | models.Q(("project__isnull", False))
                )
                & (
                    ~models.Q(("conversation_type", "GENERAL"))
                    | models.Q(("project__isnull", True))
                ),
                name="valid_workspace_or_project_conversation_scope",
            ),
        ),
        migrations.AddIndex(
            model_name="conversation",
            index=models.Index(
                fields=["workspace", "conversation_type"],
                name="communicati_workspa_762832_idx",
            ),
        ),
        migrations.AddIndex(
            model_name="message",
            index=models.Index(
                fields=["conversation", "-created_at"],
                name="communicati_convers_0fc6f2_idx",
            ),
        ),
    ]
