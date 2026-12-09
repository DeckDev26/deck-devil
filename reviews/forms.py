"""Upload and feedback forms. Field names are part of the UI contract
(handbook/UI_INTEGRATION.md): templates must post exactly these names."""
import re
import zipfile

from django import forms
from django.conf import settings

from .models import Reviewer

SLIDE_PART = re.compile(r"^ppt/slides/slide\d+\.xml$")


def validate_pptx_upload(upload):
    """Check the real archive before anything parses it (CONTRACTS.md)."""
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


class DeckUploadForm(forms.Form):
    deck_file = forms.FileField(label="PowerPoint (.pptx)")
    business_question = forms.CharField(
        label="Business question", max_length=1000, widget=forms.Textarea(attrs={"rows": 3})
    )
    # Pick an existing reviewer by ID, or type a new name. Exactly one.
    reviewer = forms.ModelChoiceField(
        label="Reviewer", queryset=Reviewer.objects.none(), required=False
    )
    new_reviewer_name = forms.CharField(label="Tambah reviewer", max_length=120, required=False)

    def __init__(self, *args, workspace_key, **kwargs):
        super().__init__(*args, **kwargs)
        self.workspace_key = workspace_key
        # Scope choices server-side: a posted ID from another workspace is invalid.
        self.fields["reviewer"].queryset = Reviewer.objects.filter(workspace_key=workspace_key)

    def clean_deck_file(self):
        upload = self.cleaned_data["deck_file"]
        validate_pptx_upload(upload)
        return upload

    def clean_business_question(self):
        question = self.cleaned_data["business_question"].strip()
        if not question:
            raise forms.ValidationError("Business question wajib diisi.")
        return question

    def clean(self):
        cleaned = super().clean()
        reviewer = cleaned.get("reviewer")
        new_name = (cleaned.get("new_reviewer_name") or "").strip()
        if reviewer and new_name:
            raise forms.ValidationError("Pilih reviewer yang ada atau tambah baru, bukan keduanya.")
        if not reviewer and not new_name and "reviewer" not in self.errors:
            raise forms.ValidationError("Pilih reviewer atau tambah reviewer baru.")
        cleaned["new_reviewer_name"] = new_name
        return cleaned

    def resolve_reviewer(self):
        """Existing reviewer, or the one matching the new name (reused if duplicate)."""
        if self.cleaned_data.get("reviewer"):
            return self.cleaned_data["reviewer"]
        return Reviewer.get_or_create_by_name(
            self.workspace_key, self.cleaned_data["new_reviewer_name"]
        )


class FeedbackForm(forms.Form):
    note = forms.CharField(
        label="Catatan rapat", max_length=4000, widget=forms.Textarea(attrs={"rows": 4})
    )

    def clean_note(self):
        note = self.cleaned_data["note"].strip()
        if not note:
            raise forms.ValidationError("Catatan tidak boleh kosong.")
        return note
