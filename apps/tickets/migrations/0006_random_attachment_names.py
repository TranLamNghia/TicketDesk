from django.db import migrations, models

import apps.tickets.models


class Migration(migrations.Migration):
    dependencies = (("tickets", "0005_alter_assignmenthistory_options_and_more"),)

    operations = (
        migrations.AlterField(
            model_name="attachmentcomment",
            name="url",
            field=models.FileField(
                max_length=255,
                upload_to=apps.tickets.models.comment_attachment_path,
                verbose_name="Attachment",
            ),
        ),
        migrations.AlterField(
            model_name="attachmentticket",
            name="url",
            field=models.FileField(
                max_length=255,
                upload_to=apps.tickets.models.ticket_attachment_path,
                verbose_name="Attachment",
            ),
        ),
    )
