"""Forms. Field names are part of the UI contract (handbook/UI_INTEGRATION.md):
templates must post exactly these names."""
import re
import uuid
import zipfile

from django import forms
from django.conf import settings
from django.utils import timezone

from .models import Reviewer, ReviewerFeedback, normalize_reviewer_name

SLIDE_PART = re.compile(r"^ppt/slides/slide\d+\.xml$")


def validate_pptx_upload(upload):
    """Check the real archive before anything parses it (CONTRACTS.md).
    Returns the slide count."""
    name = (upload.name or "").lower()
    if not name.endswith(".pptx"):
        raise forms.ValidationError(
            "Hanya file PowerPoint (.pptx). File .pptm/.ppt tidak didukung.",
            code="extension",
        )
    if upload.size > settings.DECK_MAX_UPLOAD_BYTES:
        mb = settings.DECK_MAX_UPLOAD_BYTES // (1024 * 1024)
        raise forms.ValidationError(f"Ukuran file maks. {mb} MB.", code="size")

    upload.seek(0)
    try:
        with zipfile.ZipFile(upload) as archive:
            names = set(archive.namelist())
    except zipfile.BadZipFile:
        raise forms.ValidationError(
            "File rusak atau bukan PowerPoint yang valid.", code="invalid"
        )
    finally:
        upload.seek(0)

    if "ppt/presentation.xml" not in names:
        raise forms.ValidationError(
            "File rusak atau bukan PowerPoint yang valid.", code="invalid"
        )
    if "ppt/vbaProject.bin" in names:
        raise forms.ValidationError("File berisi makro tidak didukung.", code="macro")
    slide_count = sum(1 for n in names if SLIDE_PART.match(n))
    if slide_count > settings.DECK_MAX_SLIDES:
        raise forms.ValidationError(
            f"Maks. {settings.DECK_MAX_SLIDES} slide (file ini {slide_count}).",
            code="slides",
        )
    return slide_count


class ReviewerChoiceMixin:
    """Pick an existing reviewer (scoped by workspace) or type a new name."""

    reviewer_required_message = "Pilih reviewer atau tambah reviewer baru."

    def _scope_reviewers(self, workspace_key):
        self.workspace_key = workspace_key
        self.fields["reviewer"].queryset = Reviewer.objects.filter(workspace_key=workspace_key)

    def _clean_reviewer_choice(self, cleaned):
        reviewer = cleaned.get("reviewer")
        new_name = (cleaned.get("new_reviewer_name") or "").strip()
        if reviewer and new_name:
            raise forms.ValidationError("Pilih reviewer yang ada atau tambah baru, bukan keduanya.")
        if not reviewer and not new_name and "reviewer" not in self.errors:
            raise forms.ValidationError(self.reviewer_required_message)
        cleaned["new_reviewer_name"] = new_name
        return cleaned

    def resolve_reviewer(self):
        """Existing reviewer, or the one matching the new name (reused if duplicate)."""
        if self.cleaned_data.get("reviewer"):
            return self.cleaned_data["reviewer"]
        return Reviewer.get_or_create_by_name(
            self.workspace_key,
            self.cleaned_data["new_reviewer_name"],
            role=(self.cleaned_data.get("new_reviewer_role") or "").strip(),
        )


class DeckUploadForm(ReviewerChoiceMixin, forms.Form):
    deck_file = forms.FileField(label="PowerPoint (.pptx)")
    title = forms.CharField(label="Deck title", max_length=255, required=False)
    category = forms.CharField(label="Category", max_length=80, required=False)
    business_question = forms.CharField(
        label="Business question", max_length=1000, widget=forms.Textarea(attrs={"rows": 3})
    )
    # The reviewer this review is prepared for. Their KB feeds the AI.
    reviewer = forms.ModelChoiceField(
        label="Reviewer", queryset=Reviewer.objects.none(), required=False
    )
    new_reviewer_name = forms.CharField(label="Tambah reviewer", max_length=120, required=False)
    new_reviewer_role = forms.CharField(label="Role", max_length=120, required=False)

    def __init__(self, *args, workspace_key, **kwargs):
        super().__init__(*args, **kwargs)
        self._scope_reviewers(workspace_key)
        self.slide_count = 0

    def clean_deck_file(self):
        upload = self.cleaned_data["deck_file"]
        self.slide_count = validate_pptx_upload(upload)
        return upload

    def clean_business_question(self):
        question = self.cleaned_data["business_question"].strip()
        if not question:
            raise forms.ValidationError("Business question wajib diisi.")
        return question

    def clean(self):
        return self._clean_reviewer_choice(super().clean())

    def deck_title(self):
        typed = (self.cleaned_data.get("title") or "").strip()
        if typed:
            return typed[:255]
        name = self.cleaned_data["deck_file"].name
        return (name.rsplit(".", 1)[0] or "Untitled deck")[:255]


class PresentationRecordForm(ReviewerChoiceMixin, forms.Form):
    """Create or edit a presentation record (ReviewerFeedback)."""

    presented_on = forms.DateField(label="Presentation date", widget=forms.DateInput(attrs={"type": "date"}))
    reviewer = forms.ModelChoiceField(
        label="Reviewer name", queryset=Reviewer.objects.none(), required=False
    )
    new_reviewer_name = forms.CharField(label="Tambah reviewer", max_length=120, required=False)
    new_reviewer_role = forms.CharField(label="Role", max_length=120, required=False)
    session_type = forms.ChoiceField(
        label="Session type", choices=ReviewerFeedback.SessionType.choices,
        initial=ReviewerFeedback.SessionType.OTHER,
    )
    note = forms.CharField(
        label="Reviewer feedback", max_length=4000, widget=forms.Textarea(attrs={"rows": 5})
    )

    def __init__(self, *args, workspace_key, **kwargs):
        super().__init__(*args, **kwargs)
        self._scope_reviewers(workspace_key)
        if not self.is_bound and "presented_on" not in self.initial:
            self.initial["presented_on"] = timezone.localdate()

    @classmethod
    def for_record(cls, record, data=None):
        initial = {
            "presented_on": record.presented_on, "reviewer": record.reviewer_id,
            "session_type": record.session_type, "note": record.note,
        }
        return cls(data, initial=initial, workspace_key=record.deck.workspace_key)

    def clean_note(self):
        note = self.cleaned_data["note"].strip()
        if not note:
            raise forms.ValidationError("Catatan tidak boleh kosong.")
        return note

    def clean_presented_on(self):
        value = self.cleaned_data["presented_on"]
        if value > timezone.localdate():
            raise forms.ValidationError("Tanggal presentasi tidak boleh di masa depan.")
        return value

    def clean(self):
        return self._clean_reviewer_choice(super().clean())


class ReviewerForm(forms.Form):
    name = forms.CharField(label="Name", max_length=120)
    role = forms.CharField(label="Role", max_length=120, required=False)

    def __init__(self, *args, reviewer, **kwargs):
        super().__init__(*args, **kwargs)
        self.reviewer = reviewer
        if not self.is_bound:
            self.initial.update({"name": reviewer.name, "role": reviewer.role})

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        clash = Reviewer.objects.filter(
            workspace_key=self.reviewer.workspace_key,
            normalized_name=normalize_reviewer_name(name),
        ).exclude(pk=self.reviewer.pk)
        if clash.exists():
            raise forms.ValidationError("Sudah ada reviewer dengan nama ini.")
        return name


# --- Knowledge base forms -------------------------------------------------------

class KBEditMetaForm(forms.Form):
    """Shared by every KB edit: the version you started from + why."""

    expected_version = forms.IntegerField(widget=forms.HiddenInput, min_value=0)
    change_note = forms.CharField(label="Catatan perubahan", max_length=255, required=False)


class CardForm(forms.Form):
    card_id = forms.CharField(max_length=64)
    title = forms.CharField(max_length=200)
    topic = forms.CharField(max_length=80, required=False)
    market = forms.CharField(max_length=80, required=False)
    published_date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    source_url = forms.URLField(max_length=500, assume_scheme="https")
    summary = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}), max_length=2000)
    implication = forms.CharField(widget=forms.Textarea(attrs={"rows": 2}), max_length=2000, required=False)


CardFormSet = forms.formset_factory(CardForm, extra=1, can_delete=True)


class ReviewerItemForm(forms.Form):
    key = forms.CharField(widget=forms.HiddenInput, required=False)
    origin = forms.CharField(widget=forms.HiddenInput, required=False)
    feedback_id = forms.IntegerField(widget=forms.HiddenInput, required=False)
    presented_on = forms.CharField(widget=forms.HiddenInput, required=False)
    session_type = forms.CharField(widget=forms.HiddenInput, required=False)
    deck_title = forms.CharField(widget=forms.HiddenInput, required=False)
    text = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}), max_length=4000)

    def item(self):
        data = dict(self.cleaned_data)
        data.pop("DELETE", None)
        if not data.get("key"):
            data["key"] = f"manual-{uuid.uuid4().hex[:12]}"
            data["origin"] = "manual"
        data["origin"] = data.get("origin") or "manual"
        return data


ReviewerItemFormSet = forms.formset_factory(ReviewerItemForm, extra=1, can_delete=True)


class ToplineCSVForm(forms.Form):
    csv_text = forms.CharField(
        label="Topline CSV", widget=forms.Textarea(attrs={"rows": 20, "spellcheck": "false"})
    )


class ArchiveForm(forms.Form):
    typed_name = forms.CharField(label="Ketik nama KB persis", max_length=160)
    reason = forms.CharField(label="Alasan", widget=forms.Textarea(attrs={"rows": 3}), max_length=2000)
