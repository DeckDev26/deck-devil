"""Seed the 5 default KBs from the safe folder kb-deck-devil-synthetic/.

Runs on `manage.py migrate`, so a fresh clone starts with all default KBs at v1.
On an existing database it adds a new "seed" version only where the folder
differs from the current version; older versions are kept. Reviewer KBs are
not touched. Reverse is a no-op (versions are never deleted)."""
from django.conf import settings
from django.db import migrations

DEFAULT_KINDS = ("macro", "shopee", "content", "competitor", "topline")


def seed(apps, schema_editor):
    from reviews.kb import validate_content
    from reviews.kb_loader import DEFAULT_NAMES, DEFAULT_SOURCES, load_default_content

    KnowledgeBase = apps.get_model("reviews", "KnowledgeBase")
    Version = apps.get_model("reviews", "KnowledgeBaseVersion")
    root = settings.DEFAULT_KB_DIR
    workspaces = {settings.DEMO_WORKSPACE_KEY} | set(
        KnowledgeBase.objects.values_list("workspace_key", flat=True))

    for workspace_key in sorted(workspaces):
        for kind in DEFAULT_KINDS:
            raw = load_default_content(root, kind)
            content = validate_content(kind, raw if raw is not None else {})
            kb, created = KnowledgeBase.objects.get_or_create(
                workspace_key=workspace_key, kind=kind, defaults={"name": DEFAULT_NAMES[kind]})
            current = Version.objects.filter(pk=kb.current_version_id).first()
            if current is not None and current.content == content:
                continue
            if current is not None and raw is None:
                continue  # folder missing: keep what the KB already has
            number = (current.number if current else 0) + 1
            version = Version.objects.create(
                kb=kb, number=number, content=content, source="seed",
                change_note=(f"Impor dari {root.name}/{DEFAULT_SOURCES[kind]}" if raw is not None
                             else "Sumber KB belum ada"),
            )
            kb.current_version = version
            kb.save(update_fields=["current_version", "updated_at"])


class Migration(migrations.Migration):

    dependencies = [
        ("reviews", "0003_kb_content_kind"),
    ]

    operations = [
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
