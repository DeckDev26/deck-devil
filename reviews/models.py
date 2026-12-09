"""Deck Review data model. Fields follow handbook/CONTRACTS.md exactly.

Agree any field change in CONTRACTS.md first. Templates read the helper
properties at the bottom of each model; see handbook/UI_INTEGRATION.md.
"""
import re
import uuid

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models
from django.utils import timezone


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
    role = models.CharField(max_length=120, blank=True)  # e.g. "Head of Product"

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
    def get_or_create_by_name(cls, workspace_key, name, role=""):
        """Duplicate normalized names reuse the existing reviewer (PRODUCT.md).
        A role is only filled in when the reviewer has none yet."""
        reviewer, created = cls.objects.get_or_create(
            workspace_key=workspace_key,
            normalized_name=normalize_reviewer_name(name),
            defaults={"name": name, "role": role or ""},
        )
        if not created and role and not reviewer.role:
            reviewer.role = role
            reviewer.save(update_fields=["role"])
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
    original_filename = models.CharField(max_length=255, blank=True)
    slide_count = models.PositiveIntegerField(default=0)
    category = models.CharField(max_length=80, blank=True)  # e.g. "Product & strategy"
    slide_previews = models.PositiveIntegerField(default=0)  # PNGs rendered by reviews.slide_render
    private_file = models.FileField(
        upload_to=private_deck_path, storage=private_deck_storage, max_length=255
    )
    business_question = models.TextField()
    # The reviewer this review is prepared for: their KB feeds the AI review.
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
    def preview_numbers(self):
        return range(1, self.slide_previews + 1)

    @property
    def sorted_checks(self):
        """Things to fix first, then unverified, then matches (stable inside each group)."""
        order = {"mismatch": 0, "unverified": 1, "match": 2}
        return sorted(self.topline_checks, key=lambda c: order.get(c.get("status"), 1))

    @property
    def check_counts(self):
        counts = {"match": 0, "mismatch": 0, "unverified": 0}
        for check in self.topline_checks:
            counts[check.get("status", "unverified")] = counts.get(check.get("status", "unverified"), 0) + 1
        return counts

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
    """A presentation record: what one reviewer said after a presentation.
    Human words only, never an AI output. Saving or editing it updates the
    reviewer's KB (reviews/kb.py), never the deck's stored AI result."""

    class SessionType(models.TextChoices):
        LEADERSHIP_REVIEW = "leadership_review", "Leadership review"
        TEAM_REHEARSAL = "team_rehearsal", "Team rehearsal"
        PEER_REVIEW = "peer_review", "Peer review"
        OTHER = "other", "Other"

    deck = models.ForeignKey(Deck, on_delete=models.CASCADE, related_name="feedback")
    # Chosen on the form; views validate it belongs to the deck's workspace.
    reviewer = models.ForeignKey(Reviewer, on_delete=models.PROTECT, related_name="feedback")
    presented_on = models.DateField(default=timezone.localdate)
    session_type = models.CharField(
        max_length=32, choices=SessionType.choices, default=SessionType.OTHER
    )
    note = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-presented_on", "-created_at", "-id"]

    def save(self, *args, **kwargs):
        if self.reviewer.workspace_key != self.deck.workspace_key:
            raise ValueError("Reviewer and deck must be in the same workspace.")
        super().save(*args, **kwargs)

    @property
    def was_edited(self):
        return (self.updated_at - self.created_at).total_seconds() > 1

    def __str__(self):
        return f"{self.reviewer} – {self.note[:40]}"


class KnowledgeBase(models.Model):
    """One knowledge base. Content lives in immutable versions (see
    KnowledgeBaseVersion); this row points at the current one."""

    class Kind(models.TextChoices):
        MACRO = "macro", "Makro ekonomi"
        SHOPEE = "shopee", "Shopee KB"
        CONTENT = "content", "Content & Creator KB"
        COMPETITOR = "competitor", "Competitor KB"
        TOPLINE = "topline", "Topline numbers"
        REVIEWER = "reviewer", "Reviewer KB"

    DEFAULT_KINDS = (Kind.MACRO, Kind.SHOPEE, Kind.CONTENT, Kind.COMPETITOR, Kind.TOPLINE)
    # Default KBs whose content is Markdown documents (sent to the AI as context).
    DOC_KINDS = (Kind.MACRO, Kind.SHOPEE, Kind.CONTENT, Kind.COMPETITOR)
    PUBLIC_KINDS = DOC_KINDS  # kept for older callers

    workspace_key = models.CharField(max_length=64, db_index=True)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    name = models.CharField(max_length=160)
    reviewer = models.OneToOneField(
        Reviewer, on_delete=models.PROTECT, null=True, blank=True, related_name="kb"
    )
    current_version = models.ForeignKey(
        "KnowledgeBaseVersion", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)
    archive_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["is_archived", "kind", "name"]
        constraints = [
            # Exactly one of each default KB per workspace.
            models.UniqueConstraint(
                fields=["workspace_key", "kind"],
                condition=~models.Q(kind="reviewer"),
                name="one_default_kb_per_kind",
            ),
            models.CheckConstraint(
                condition=(models.Q(kind="reviewer", reviewer__isnull=False)
                           | (~models.Q(kind="reviewer") & models.Q(reviewer__isnull=True))),
                name="reviewer_kb_has_reviewer",
            ),
        ]

    def __str__(self):
        return self.name

    @property
    def is_default(self):
        return self.kind in self.DEFAULT_KINDS

    @property
    def is_public(self):
        return self.kind in self.PUBLIC_KINDS

    @property
    def can_archive(self):
        return not self.is_default and not self.is_archived

    @property
    def content(self):
        return self.current_version.content if self.current_version else {}

    @property
    def version_number(self):
        return self.current_version.number if self.current_version else 0

    @property
    def entry_count(self):
        content = self.content
        return len(content.get("docs") or content.get("rows") or content.get("items") or [])


class KnowledgeBaseVersion(models.Model):
    """Immutable snapshot of a KB's content. Never edited or deleted."""

    class Source(models.TextChoices):
        SEED = "seed", "Seed"
        FEEDBACK_CREATED = "feedback_created", "Presentation record added"
        FEEDBACK_EDITED = "feedback_edited", "Presentation record edited"
        MANUAL_EDIT = "manual_edit", "Manual update"
        RESTORE = "restore", "Restored"

    kb = models.ForeignKey(KnowledgeBase, on_delete=models.PROTECT, related_name="versions")
    number = models.PositiveIntegerField()
    content = models.JSONField(default=dict)
    source = models.CharField(max_length=24, choices=Source.choices)
    change_note = models.CharField(max_length=255, blank=True)
    feedback = models.ForeignKey(
        ReviewerFeedback, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    restored_from_number = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-number"]
        constraints = [
            models.UniqueConstraint(fields=["kb", "number"], name="unique_kb_version_number")
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValueError("KB versions are immutable; create a new version instead.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("KB versions are never deleted.")

    def __str__(self):
        return f"{self.kb} v{self.number}"


class QuestionFlag(models.Model):
    """A person marked one AI question as unhelpful. Saved once per question;
    it also becomes a note in the deck reviewer's KB so the next review avoids it."""

    class Reason(models.TextChoices):
        NOT_RELEVANT = "not_relevant", "Tidak relevan dengan deck ini"
        WRONG_FACT = "wrong_fact", "Faktanya salah"
        ALREADY_ANSWERED = "already_answered", "Sudah dijawab di deck"
        TOO_VAGUE = "too_vague", "Terlalu umum atau sulit dipahami"
        OTHER = "other", "Lainnya"

    deck = models.ForeignKey(Deck, on_delete=models.CASCADE, related_name="flags")
    finding_index = models.PositiveIntegerField()           # 1-based position in result findings
    question = models.TextField()                           # snapshot of the flagged question
    reasons = models.JSONField(default=list)                # one or more Reason values
    comment = models.TextField(blank=True)
    kb_key = models.CharField(max_length=64, blank=True)    # key of the reviewer-KB note it created
    kb_version = models.PositiveIntegerField(null=True, blank=True)  # reviewer-KB version it created
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["finding_index"]
        constraints = [
            models.UniqueConstraint(fields=["deck", "finding_index"], name="one_flag_per_question")
        ]

    @property
    def reason_labels(self):
        labels = dict(self.Reason.choices)
        return [labels.get(r, r) for r in self.reasons]

    def __str__(self):
        return f"Flag #{self.finding_index} on {self.deck}"
