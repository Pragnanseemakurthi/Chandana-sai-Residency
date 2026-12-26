from django.core.exceptions import ValidationError


def validate_whole_rupees(value):
    if value != value.to_integral_value():
        raise ValidationError(
            "Enter a whole amount in rupees.",
            code="whole_rupees",
        )
