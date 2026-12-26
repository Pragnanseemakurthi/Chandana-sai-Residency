from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from bookings.forms import (
    BookingForm,
    PaymentRecordForm,
    SecurityDepositTransactionForm,
)
from bookings.models import (
    Booking,
    PaymentRecord,
    SecurityDepositTransaction,
)
from config.validators import validate_whole_rupees
from rooms.forms import RoomForm
from rooms.models import Room


class PaymentMethodLabelTests(TestCase):
    def test_booking_and_transaction_forms_use_consistent_field_labels(self):
        booking_form = BookingForm()
        payment_form = PaymentRecordForm()
        deposit_form = SecurityDepositTransactionForm()

        self.assertNotIn("id_proof_type", booking_form.fields)
        self.assertEqual(
            booking_form.fields["id_proof"].label,
            "Aadhaar card number",
        )
        self.assertNotIn("deposit_collection_method", booking_form.fields)
        self.assertEqual(
            booking_form.fields["room_payment_method"].label,
            "Payment method",
        )
        self.assertEqual(
            booking_form.fields["room_payment_method"].widget.input_type,
            "radio",
        )
        self.assertEqual(
            list(booking_form.fields)[-2:],
            ["room_payment_method", "notes"],
        )
        state_values = dict(booking_form.fields["guest_state"].choices)
        self.assertIn("Telangana", state_values)
        self.assertNotIn("Puducherry", state_values)
        self.assertEqual(
            booking_form.fields["initial_payment_amount"].label,
            "Amount paid",
        )
        self.assertEqual(
            booking_form.fields["phone_number"].widget.attrs["pattern"],
            r"[6-9][0-9]{9}",
        )
        self.assertEqual(
            booking_form.fields["phone_number"].widget.attrs["maxlength"],
            "10",
        )
        self.assertEqual(
            booking_form.fields["initial_payment_amount"].widget.input_type,
            "text",
        )
        self.assertEqual(
            booking_form.fields["total_amount"].widget.input_type,
            "text",
        )
        self.assertEqual(
            booking_form.fields["security_deposit_amount"].widget.input_type,
            "text",
        )
        self.assertEqual(
            booking_form.fields["number_of_guests"].widget.input_type,
            "text",
        )
        self.assertEqual(
            payment_form.fields["amount"].widget.attrs["step"],
            "1",
        )
        self.assertEqual(
            payment_form.fields["payment_method"].widget.input_type,
            "radio",
        )
        self.assertIn(
            ("CASH", "Cash"),
            payment_form.fields["payment_method"].choices,
        )
        self.assertIn(
            ("UPI", "UPI"),
            payment_form.fields["payment_method"].choices,
        )
        self.assertEqual(
            deposit_form.fields["amount"].widget.attrs["step"],
            "1",
        )
        self.assertEqual(
            deposit_form.fields["payment_method"].widget.input_type,
            "radio",
        )
        for field_name in (
            "total_amount",
            "security_deposit_amount",
            "initial_payment_amount",
        ):
            self.assertIn(
                booking_form[field_name].value(),
                ("", None),
            )
        self.assertFalse(
            booking_form.fields["security_deposit_amount"].required
        )
        self.assertEqual(
            RoomForm().fields["price_per_night"].widget.attrs["step"],
            "1",
        )
        self.assertEqual(
            payment_form.fields["payment_method"].label,
            "Payment method",
        )
        self.assertEqual(
            deposit_form.fields["payment_method"].label,
            "Payment method",
        )


class WholeRupeeAmountTests(TestCase):
    def test_every_money_field_rejects_fractional_rupees(self):
        money_fields = (
            Booking._meta.get_field("total_amount"),
            Booking._meta.get_field("security_deposit_amount"),
            Booking._meta.get_field("amount_paid"),
            PaymentRecord._meta.get_field("amount"),
            SecurityDepositTransaction._meta.get_field("amount"),
            Room._meta.get_field("price_per_night"),
        )

        for field in money_fields:
            with self.subTest(field=field.name, model=field.model.__name__):
                with self.assertRaises(ValidationError):
                    field.clean(Decimal("10.01"), None)
                self.assertEqual(
                    field.clean(Decimal("10"), None),
                    Decimal("10"),
                )


class SecurityDepositTests(TestCase):
    def setUp(self):
        today = timezone.localdate()
        room = Room.objects.create(
            room_number="202",
            room_type="SUITE",
            price_per_night=Decimal("2500.00"),
        )
        self.booking = Booking.objects.create(
            guest_name="Deposit Guest",
            phone_number="8888888888",
            room=room,
            check_in=today,
            check_out=today + timedelta(days=1),
            number_of_guests=1,
            total_amount=Decimal("2500.00"),
        )

    def test_deposit_refund_cannot_exceed_collections(self):
        SecurityDepositTransaction.objects.create(
            booking=self.booking,
            transaction_type="COLLECTION",
            amount=Decimal("500.00"),
            payment_method="CASH",
        )

        refund = SecurityDepositTransaction(
            booking=self.booking,
            transaction_type="REFUND",
            amount=Decimal("600.00"),
            payment_method="CASH",
        )

        with self.assertRaises(ValidationError):
            refund.full_clean()
