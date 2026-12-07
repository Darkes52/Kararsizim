from django.core.exceptions import ValidationError

MIN_OPTIONS = 2
MAX_OPTIONS = 5


def validate_option_texts(texts):
    """Check the rules that apply to the options of one poll as a whole."""
    if not MIN_OPTIONS <= len(texts) <= MAX_OPTIONS:
        raise ValidationError(f"Bir ankette en az {MIN_OPTIONS}, en fazla {MAX_OPTIONS} seçenek olmalı.")
    normalized = [text.strip().casefold() for text in texts]
    if len(set(normalized)) != len(normalized):
        raise ValidationError("Aynı seçenek birden fazla kez yazılamaz.")
