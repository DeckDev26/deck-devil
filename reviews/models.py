"""Deck Review data model. Fields follow handbook/CONTRACTS.md exactly.

Agree any field change in CONTRACTS.md first. Templates read the helper
properties at the bottom of each model; see handbook/UI_INTEGRATION.md.
"""
import re
import uuid

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models


def private_deck_storage():
    """Storage outside any served directory (callable keeps migrations stable)."""
    return FileSystemStorage(location=settings.PRIVATE_UPLOAD_ROOT)


def private_deck_path(instance, filename):
    # Never reuse the uploaded file name on disk; keep only the extension.
    return f"decks/{instance.workspace_key}/{uuid.uuid4().hex}.pptx"


def normalize_reviewer_name(name):
    """'  Reviewer   A ' and 'reviewer a' are the same reviewer."""
    return re.sub(r"\s+", " ", (name or "").strip()).casefold()


class Reviewer(models.Model):
    workspace_key = models.CharField(max_length=64, db_index=True)
    name = models.CharField(max_length=120)
    normalized_name = models.CharField(max_length=120, editable=False)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["workspace_key", "normalized_name"],
                name="unique_reviewer_per_workspace",
            )
        ]

    def save(self, *args, **kwargs):
        self.name = re.sub(r"\s+", " ", self.name.strip())
        self.normalized_name = normalize_reviewer_name(self.name)
        super().save(*args, **kwargs)

    @classmethod
    def get_or_create_by_name(cls, workspace_key, name):
        """Duplicate normalized names reuse the existing reviewer (PRODUCT.md)."""
        reviewer, _ = cls.objects.get_or_create(
            workspace_key=workspace_key,
            normalized_name=normalize_reviewer_name(name),
            defaults={"name": name},
        )
        return reviewer

    def __str__(self):
        return self.name


class Deck(models.Model):
    class Status(models.TextChoices):
        PROCESSING = "processing", "Processing"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    workspace_key = models.CharField(max_length=64, db_index=True)
    title = models.CharField(max_length=255)
    private_file = models.FileField(
        upload_to=private_deck_path, storage=private_deck_storage, max_length=255
    )
    business_question = models.TextField()
    reviewer = models.ForeignKey(Reviewer, on_delete=models.PROTECT, related_name="decks")
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.PROCESSING, db_index=True
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    result = models.JSONField(null=True, blank=True)
    error_code = models.CharField(max_length=64, null=True, blank=True)

    class Meta:
        ordering = ["-uploaded_at", "-id"]

    def __str__(self):
        return self.title

    # --- Read-only helpers for templates (no DB writes) -------------------

    @property
    def findings(self):
        return list((self.result or {}).get("findings") or [])

    @property
    def top_findings(self):
        """History row shows one or two findings only (DESIGN.md)."""
        return self.findings[:2]

    @property
    def more_findings_count(self):
        return max(len(self.findings) - 2, 0)

    @property
    def topline_checks(self):
        return list((self.result or {}).get("topline_checks") or [])

    @property
    def warnings(self):
        return list((self.result or {}).get("warnings") or [])

    @property
    def review_mode(self):
        """'live', 'demo_fixture' or None while processing/failed."""
        return (self.result or {}).get("mode")

    @property
    def is_demo(self):
        return self.review_mode == "demo_fixture"

    @property
    def error_message(self):
        from .errors import message_for

        return message_for(self.error_code) if self.error_code else ""

    @property
    def can_retry(self):
        return self.status == self.Status.FAILED


class ReviewerFeedback(models.Model):
    """A human note saved after a meeting. Never an AI output."""

    deck = models.ForeignKey(Deck, on_delete=models.CASCADE, related_name="feedback")
    # Derived from the deck on save; never taken from a form.
    reviewer = models.ForeignKey(
        Reviewer, on_delete=models.PROTECT, related_name="feedback", editable=False
    )
    note = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def save(self, *args, **kwargs):
        self.reviewer_id = self.deck.reviewer_id
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.reviewer} – {self.note[:40]}"
