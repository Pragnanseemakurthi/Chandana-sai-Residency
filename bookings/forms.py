import re
from decimal import Decimal

from django import forms
from django.utils import timezone

from .models import (
    Booking,
    PaymentRecord,
    SecurityDepositTransaction,
)
from rooms.models import Room


INDIAN_STATES = (
    ("Andhra Pradesh", "Andhra Pradesh"),
    ("Arunachal Pradesh", "Arunachal Pradesh"),
    ("Assam", "Assam"),
    ("Bihar", "Bihar"),
    ("Chhattisgarh", "Chhattisgarh"),
    ("Goa", "Goa"),
    ("Gujarat", "Gujarat"),
    ("Haryana", "Haryana"),
    ("Himachal Pradesh", "Himachal Pradesh"),
    ("Jharkhand", "Jharkhand"),
    ("Karnataka", "Karnataka"),
    ("Kerala", "Kerala"),
    ("Madhya Pradesh", "Madhya Pradesh"),
    ("Maharashtra", "Maharashtra"),
    ("Manipur", "Manipur"),
    ("Meghalaya", "Meghalaya"),
    ("Mizoram", "Mizoram"),
    ("Nagaland", "Nagaland"),
    ("Odisha", "Odisha"),
    ("Punjab", "Punjab"),
    ("Rajasthan", "Rajasthan"),
    ("Sikkim", "Sikkim"),
    ("Tamil Nadu", "Tamil Nadu"),
    ("Telangana", "Telangana"),
    ("Tripura", "Tripura"),
    ("Uttar Pradesh", "Uttar Pradesh"),
    ("Uttarakhand", "Uttarakhand"),
    ("West Bengal", "West Bengal"),
)


class BookingForm(forms.ModelForm):
    phone_number = forms.CharField(
        max_length=10,
        label="Mobile number",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "type": "tel",
            "placeholder": "9876543210",
            "pattern": r"[6-9][0-9]{9}",
            "minlength": "10",
            "maxlength": "10",
            "inputmode": "numeric",
            "autocomplete": "tel-national",
        }),
    )

    guest_state = forms.ChoiceField(
        choices=(("", "Select state"), *INDIAN_STATES),
        required=False,
        label="State",
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    initial_payment_amount = forms.DecimalField(
        label="Amount paid",
        required=False,
        min_value=Decimal("0.00"),
        max_digits=10,
        decimal_places=2,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "inputmode": "numeric",
            "pattern": "[0-9]*",
        }),
    )

    room_payment_method = forms.ChoiceField(
        choices=[
            ("CASH", "Cash"),
            ("UPI", "UPI"),
        ],
        required=False,
        label="Payment method",
        widget=forms.RadioSelect,
    )

    class Meta:
        model = Booking
        fields = [
            "guest_name",
            "phone_number",
            "guest_place",
            "guest_state",
            "id_proof",
            "room",
            "check_in",
            "check_out",
            "number_of_guests",
            "total_amount",
            "security_deposit_amount",
            "notes",
        ]

        widgets = {
            "guest_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Guest full name",
            }),
            "guest_place": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Town / Village",
            }),
            "id_proof": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Aadhaar card number",
            }),
            "room": forms.Select(attrs={
                "class": "form-control",
            }),
            "check_in": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),
            "check_out": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),
            "number_of_guests": forms.TextInput(attrs={
                "class": "form-control",
                "inputmode": "numeric",
                "pattern": "[0-9]*",
            }),
            "total_amount": forms.TextInput(attrs={
                "class": "form-control",
                "inputmode": "numeric",
                "pattern": "[0-9]*",
            }),
            "security_deposit_amount": forms.TextInput(attrs={
                "class": "form-control",
                "inputmode": "numeric",
                "pattern": "[0-9]*",
                "placeholder": "Enter deposit amount manually",
            }),
            "notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Additional notes",
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if self.instance.pk and self.instance.guest_state:
            state_choices = dict(self.fields["guest_state"].choices)
            if self.instance.guest_state not in state_choices:
                self.fields["guest_state"].choices = (
                    *self.fields["guest_state"].choices,
                    (self.instance.guest_state, self.instance.guest_state),
                )

        if self.instance.pk:
            phone_digits = "".join(
                character
                for character in self.instance.phone_number
                if character.isdigit()
            )
            if len(phone_digits) == 12 and phone_digits.startswith("91"):
                self.initial["phone_number"] = phone_digits[2:]
            elif len(phone_digits) == 10:
                self.initial["phone_number"] = phone_digits

        if not self.instance.pk:
            self.fields["security_deposit_amount"].required = False

        if not self.is_bound and not self.instance.pk:
            for field_name in (
                "total_amount",
                "security_deposit_amount",
                "initial_payment_amount",
            ):
                self.initial[field_name] = ""

        self.fields["room"].queryset = Room.objects.filter(
            is_active=True
        ).exclude(
            status="MAINTENANCE"
        ).order_by("room_number")

        for field in self.fields.values():
            field.required = field.required
            if "class" not in field.widget.attrs:
                field.widget.attrs["class"] = "form-control"

        field_order = [
            "guest_name",
            "phone_number",
            "guest_place",
            "guest_state",
            "id_proof",
            "room",
            "check_in",
            "check_out",
            "number_of_guests",
            "total_amount",
            "security_deposit_amount",
            "initial_payment_amount",
            "room_payment_method",
            "notes",
        ]

        if self.instance and self.instance.pk:
            self.fields["security_deposit_amount"].disabled = True
            self.fields.pop("initial_payment_amount")
            self.fields.pop("room_payment_method")

        self.order_fields(
            [name for name in field_order if name in self.fields]
        )

    def clean(self):
        cleaned_data = super().clean()

        deposit = cleaned_data.get("security_deposit_amount")
        if deposit is None:
            deposit = Decimal("0.00")
            cleaned_data["security_deposit_amount"] = deposit

        initial_payment = (
            cleaned_data.get("initial_payment_amount") or Decimal("0")
        )
        total_amount = cleaned_data.get("total_amount")
        payment_method = cleaned_data.get("room_payment_method")

        if deposit < 0:
            self.add_error(
                "security_deposit_amount",
                "Deposit cannot be negative.",
            )

        if total_amount is not None and initial_payment > total_amount:
            self.add_error(
                "initial_payment_amount",
                "Amount paid cannot exceed the room bill.",
            )

        if (
            not self.instance.pk
            and (initial_payment > 0 or deposit > 0)
            and not payment_method
        ):
            self.add_error(
                "room_payment_method",
                "Select Cash or UPI for the amounts collected.",
            )

        return cleaned_data

    def clean_phone_number(self):
        phone_digits = self.cleaned_data["phone_number"].strip()
        if not re.fullmatch(r"[6-9][0-9]{9}", phone_digits):
            raise forms.ValidationError(
                "Enter a valid 10-digit Indian mobile number."
            )
        return f"+91{phone_digits}"


class PaymentRecordForm(forms.ModelForm):
    class Meta:
        model = PaymentRecord
        labels = {
            "payment_method": "Payment method",
        }
        fields = [
            "booking",
            "amount",
            "payment_method",
            "payment_date",
            "transaction_reference",
            "notes",
        ]

        widgets = {
            "booking": forms.Select(attrs={
                "class": "form-control",
            }),
            "amount": forms.NumberInput(attrs={
                "class": "form-control",
                "min": "1",
                "step": "1",
                "inputmode": "numeric",
                "placeholder": "Enter payment amount",
            }),
            "payment_method": forms.RadioSelect,
            "payment_date": forms.DateTimeInput(
                attrs={
                    "class": "form-control",
                    "type": "datetime-local",
                },
                format="%Y-%m-%dT%H:%M",
            ),
            "transaction_reference": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "UPI reference (if applicable)",
            }),
            "notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["booking"].queryset = Booking.objects.exclude(
            booking_status="CANCELLED"
        ).select_related("room").order_by("-created_at")

        self.fields["payment_date"].input_formats = [
            "%Y-%m-%dT%H:%M",
        ]

        if not self.is_bound and not self.initial.get("payment_date"):
            self.initial["payment_date"] = timezone.localtime().strftime(
                "%Y-%m-%dT%H:%M"
            )

        for field in self.fields.values():
            if "class" not in field.widget.attrs:
                field.widget.attrs["class"] = "form-control"


class SecurityDepositTransactionForm(forms.ModelForm):
    class Meta:
        model = SecurityDepositTransaction
        labels = {
            "payment_method": "Payment method",
        }
        fields = [
            "booking",
            "transaction_type",
            "amount",
            "payment_method",
            "transaction_date",
            "transaction_reference",
            "notes",
        ]

        widgets = {
            "booking": forms.Select(attrs={
                "class": "form-control",
            }),
            "transaction_type": forms.Select(attrs={
                "class": "form-control",
            }),
            "amount": forms.NumberInput(attrs={
                "class": "form-control",
                "min": "1",
                "step": "1",
                "inputmode": "numeric",
                "placeholder": "Enter amount manually",
            }),
            "payment_method": forms.RadioSelect,
            "transaction_date": forms.DateTimeInput(
                attrs={
                    "class": "form-control",
                    "type": "datetime-local",
                },
                format="%Y-%m-%dT%H:%M",
            ),
            "transaction_reference": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "UPI reference (if applicable)",
            }),
            "notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["booking"].queryset = Booking.objects.exclude(
            booking_status="CANCELLED"
        ).select_related("room").order_by("-created_at")

        self.fields["transaction_date"].input_formats = [
            "%Y-%m-%dT%H:%M",
        ]

        if not self.is_bound and not self.initial.get("transaction_date"):
            self.initial["transaction_date"] = timezone.localtime().strftime(
                "%Y-%m-%dT%H:%M"
            )

        for field in self.fields.values():
            if "class" not in field.widget.attrs:
                field.widget.attrs["class"] = "form-control"