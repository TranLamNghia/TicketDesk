from pathlib import Path

from django.core.exceptions import ValidationError
from rest_framework import serializers

# US06 KB3 / US14 KB4: attachments only accept .png / .jpg images up to 5MB.
ALLOWED_IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg")
MAX_ATTACHMENT_SIZE = 5 * 1024 * 1024  # 5MB


def check_image_attachment(file_obj) -> None:
    extension = Path(file_obj.name or "").suffix.lower()
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            "Only .png or .jpg images are accepted.", code="invalid_file_type"
        )

    if file_obj.size > MAX_ATTACHMENT_SIZE:
        raise ValidationError("File size must not exceed 5MB.", code="file_too_large")


def validate_image_attachment(file_obj):
    if not file_obj:
        return None

    try:
        check_image_attachment(file_obj)
    except ValidationError as ex:
        raise serializers.ValidationError(ex.messages[0], code=ex.code) from ex

    return file_obj
