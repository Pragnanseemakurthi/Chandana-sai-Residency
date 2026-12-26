from decimal import Decimal

from django import forms
from django.utils import timezone

from .models import (
    Booking,
    PaymentRecord,
    SecurityDepositTransaction,
)
from rooms.models import Room


class BookingForm(forms.ModelForm):
    deposit_collection_method = forms.ChoiceField(
        choices=[
            ("", "Select collection method"),
            ("CASH", "Cash"),
            ("UPI", "UPI"),
        ],
        required=False,
        label="Payment method",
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
            "phone_number": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Mobile number",
            }),
            "guest_place": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Town / Village",
            }),
            "guest_state": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "State",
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
            "number_of_guests": forms.NumberInput(attrs={
                "class": "form-control",
                "min": "1",
            }),
            "total_amount": forms.NumberInput(attrs={
                "class": "form-control",
                "min": "0",
                "step": "0.01",
            }),
            "security_deposit_amount": forms.NumberInput(attrs={
                "class": "form-control",
                "min": "0",
                "step": "0.01",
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

        self.fields["room"].queryset = Room.objects.filter(
            is_active=True
        ).exclude(
            status="MAINTENANCE"
        ).order_by("room_number")

        for field in self.fields.values():
            field.required = field.required
            if "class" not in field.widget.attrs:
                field.widget.attrs["class"] = "form-control"

        if self.instance and self.instance.pk:
            self.fields["security_deposit_amount"].disabled = True
            self.fields["deposit_collection_method"].disabled = True
            self.fields["deposit_collection_method"].help_text = (
                "Use the deposit ledger to record additional collections."
            )

    def clean(self):
        cleaned_data = super().clean()

        deposit = cleaned_data.get("security_deposit_amount") or Decimal("0")
        method = cleaned_data.get("deposit_collection_method")

        if deposit < 0:
            self.add_error(
                "security_deposit_amount",
                "Deposit cannot be negative.",
            )

        if not self.instance.pk and deposit > 0 and not method:
            self.add_error(
                "deposit_collection_method",
                "Select Cash or UPI for the deposit collected.",
            )

        return cleaned_data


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
                "min": "0.01",
                "step": "0.01",
                "placeholder": "Enter payment amount",
            }),
            "payment_method": forms.Select(attrs={
                "class": "form-control",
            }),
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
                "min": "0.01",
                "step": "0.01",
                "placeholder": "Enter amount manually",
            }),
            "payment_method": forms.Select(attrs={
                "class": "form-control",
            }),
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