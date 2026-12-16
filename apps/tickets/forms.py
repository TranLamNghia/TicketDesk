from pathlib import Path
from typing import cast

from django import forms

from apps.tickets.models import AttachmentTicket, Category, Ticket, TicketHistory
from apps.tickets.validators import ALLOWED_IMAGE_EXTENSIONS, MAX_ATTACHMENT_SIZE


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.FileField):
    """
    Accepts several images in one input. Same rule as the API
    (US06 KB3): only .png / .jpg, max 5MB per file.
    """

    widget = MultipleFileInput

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("required", False)
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        files = data if isinstance(data, (list, tuple)) else [data]
        files = [f for f in files if f]

        cleaned = []
        for file_obj in files:
            file_obj = super().clean(file_obj, initial)
            extension = Path(file_obj.name or "").suffix.lower()
            if extension not in ALLOWED_IMAGE_EXTENSIONS:
                raise forms.ValidationError(
                    f"{file_obj.name}: only .png or .jpg images are accepted."
                )
            if file_obj.size > MAX_ATTACHMENT_SIZE:
                raise forms.ValidationError(
                    f"{file_obj.name}: file size must not exceed 5MB."
                )
            cleaned.append(file_obj)

        return cleaned


class TicketForm(forms.ModelForm):
    attachments = MultipleImageField()
    # Only used when editing: existing images the requester ticked to remove.
    remove_attachments = forms.ModelMultipleChoiceField(
        queryset=AttachmentTicket.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = Ticket
        fields = ("title", "description", "category", "priority")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            remove_attachments = cast(
                forms.ModelMultipleChoiceField, self.fields["remove_attachments"]
            )
            remove_attachments.queryset = self.instance.attachments.all()

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if len(title) < 5:
            raise forms.ValidationError("Title must be at least 5 characters long.")
        return title

    def clean_description(self):
        description = self.cleaned_data["description"].strip()
        if not description:
            raise forms.ValidationError("Description cannot be empty.")
        return description


class TicketFilterForm(forms.Form):
    """
    Filters of the ticket list (GET params). An invalid value is simply
    ignored: only fields that pass validation end up in cleaned_data.
    """

    # value -> label shown in "Sort by"; "" is the queue default
    ORDERING_CHOICES = (
        ("", "Priority, then oldest"),
        ("-created_at", "Newest first"),
        ("created_at", "Oldest first"),
    )

    q = forms.CharField(required=False)
    status = forms.ChoiceField(
        choices=(("", "All"), *TicketHistory.Status.choices), required=False
    )
    priority = forms.ChoiceField(
        choices=(("", "All"), *Ticket.Priority.choices), required=False
    )
    category = forms.ModelChoiceField(
        queryset=Category.objects.all(), required=False, empty_label="All"
    )
    ordering = forms.ChoiceField(choices=ORDERING_CHOICES, required=False)

    def filters(self) -> dict:
        self.is_valid()
        return {name: value for name, value in self.cleaned_data.items() if value}
