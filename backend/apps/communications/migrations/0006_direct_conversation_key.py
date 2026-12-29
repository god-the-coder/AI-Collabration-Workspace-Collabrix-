from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("communications", "0005_chatconnection"),
    ]

    operations = [
        migrations.AddField(
            model_name="conversation",
            name="direct_key",
            field=models.CharField(blank=True, max_length=73, null=True),
        ),
        migrations.AddConstraint(
            model_name="conversation",
            constraint=models.UniqueConstraint(
                condition=(
                    models.Q(("conversation_type", "DIRECT"))
                    & models.Q(("direct_key__isnull", False))
                ),
                fields=("workspace", "direct_key"),
                name="unique_direct_pair_per_workspace",
            ),
        ),
        migrations.AddConstraint(
            model_name="conversation",
            constraint=models.CheckConstraint(
                condition=(
                    ~models.Q(("conversation_type", "DIRECT"))
                    | models.Q(("direct_key__isnull", False))
                ),
                name="direct_conversation_requires_pair_key",
            ),
        ),
    ]
