from django import forms

MAX_UPLOAD_BYTES = 15 * 1024 * 1024


class UploadForm(forms.Form):
    """Contract: title, .pptx file, business question and reviewer (name or id)."""

    title = forms.CharField(max_length=200, label="Deck title")
    deck_file = forms.FileField(label="PowerPoint file")
    business_question = forms.CharField(max_length=500, label="Business question")
    reviewer = forms.CharField(max_length=120, label="Reviewer")

    def clean_deck_file(self):
        f = self.cleaned_data["deck_file"]
        if not f.name.lower().endswith(".pptx"):
            raise forms.ValidationError("Only .pptx files are accepted (not .ppt or other types).")
        if f.size > MAX_UPLOAD_BYTES:
            raise forms.ValidationError("File is larger than 15 MB. Please upload a smaller deck.")
        return f

    def clean_title(self):
        return self.cleaned_data["title"].strip()

    def clean_reviewer(self):
        return " ".join(self.cleaned_data["reviewer"].split())


class FeedbackForm(forms.Form):
    reviewer = forms.CharField(max_length=120, label="Reviewer name")
    presentation_date = forms.DateField(required=False, label="Presentation date")
    note = forms.CharField(max_length=4000, widget=forms.Textarea, label="Reviewer feedback")

    def clean_note(self):
        note = self.cleaned_data["note"].strip()
        if not note:
            raise forms.ValidationError("Feedback cannot be empty.")
        return note
