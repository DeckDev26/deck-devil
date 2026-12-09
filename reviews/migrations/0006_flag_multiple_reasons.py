"""A flag can now carry several reasons. Existing single reasons are kept."""
from django.db import migrations, models


def copy_reason(apps, schema_editor):
    QuestionFlag = apps.get_model("reviews", "QuestionFlag")
    for flag in QuestionFlag.objects.all():
        flag.reasons = [flag.reason] if flag.reason else []
        flag.save(update_fields=["reasons"])


def copy_back(apps, schema_editor):
    QuestionFlag = apps.get_model("reviews", "QuestionFlag")
    for flag in QuestionFlag.objects.all():
        flag.reason = (flag.reasons or ["other"])[0]
        flag.save(update_fields=["reason"])


class Migration(migrations.Migration):

    dependencies = [
        ("reviews", "0005_question_flags"),
    ]

    operations = [
        migrations.AddField(
            model_name="questionflag",
            name="reasons",
            field=models.JSONField(default=list),
        ),
        migrations.RunPython(copy_reason, copy_back),
        migrations.RemoveField(
            model_name="questionflag",
            name="reason",
        ),
    ]
