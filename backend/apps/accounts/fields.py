"""Phone number field for Nepali mobile numbers."""
import re

from django.core.validators import RegexValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

# Ten digits starting with 9. \Z means "the very end of the text".
validate_nepali_mobile = RegexValidator(
    regex=r"^9[0-9]{9}\Z",
    message=_("Enter a valid Nepali mobile number: 10 digits starting with 9."),
)


def normalise_phone(value):
    """Turn '+977 980-0000000' into '9800000000'.

    Text that is not a Nepali mobile number keeps its digits and prefix,
    so the validator can reject it.
    """
    value = re.sub(r"[\s-]", "", value)
    match = re.fullmatch(r"(?:\+977|00977|977)?(9[0-9]{9})", value)
    return match.group(1) if match else value


class PhoneField(models.CharField):
    """Text field that always stores and searches for the normalised number."""

    default_validators = [validate_nepali_mobile]

    def to_python(self, value):
        # Django calls this when validating, saving and looking up exact values.
        value = super().to_python(value)
        return normalise_phone(value) if value else value
