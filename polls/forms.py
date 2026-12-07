from django import forms
from django.db import transaction

from .models import Option, Poll
from .validators import MIN_OPTIONS, validate_option_texts

OPTION_MAX_LENGTH = Option._meta.get_field("text").max_length


class MultilineField(forms.CharField):
    """Count a line break as one character, the way the browser counter does."""

    def to_python(self, value):
        return super().to_python((value or "").replace("\r\n", "\n"))


class PollForm(forms.ModelForm):
    """A poll plus its options, which arrive as repeated `options` inputs."""

    description = MultilineField(
        label="Açıklama (isteğe bağlı)",
        max_length=Poll._meta.get_field("description").max_length,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    class Meta:
        model = Poll
        fields = ("question", "description")
        labels = {"question": "Neyde kararsızsın?"}
        widgets = {
            "question": forms.TextInput(attrs={"placeholder": "Bugün sinemaya mı gitsem, restorana mı?"})
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.option_errors = []

    @property
    def raw_options(self):
        return self.data.getlist("options") if self.is_bound else []

    @property
    def option_values(self):
        """What to put back into the inputs, never fewer than the minimum."""
        values = self.raw_options
        return values + [""] * (MIN_OPTIONS - len(values))

    def clean(self):
        data = super().clean()
        texts = [text.strip() for text in self.raw_options if text.strip()]
        try:
            if any(len(text) > OPTION_MAX_LENGTH for text in texts):
                raise forms.ValidationError(f"Bir seçenek en fazla {OPTION_MAX_LENGTH} karakter olabilir.")
            validate_option_texts(texts)
        except forms.ValidationError as error:
            self.option_errors = error.messages
            self.add_error(None, error)
        data["options"] = texts
        return data

    @transaction.atomic
    def save(self, author):
        self.instance.author = author
        poll = super().save()
        Option.objects.bulk_create(
            Option(poll=poll, text=text, order=order) for order, text in enumerate(self.cleaned_data["options"])
        )
        return poll
