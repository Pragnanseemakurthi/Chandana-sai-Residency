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
    SecurityDepositTransaction,
)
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
        self.assertEqual(
            booking_form.fields["deposit_collection_method"].label,
            "Payment method",
        )
        self.assertEqual(
            payment_form.fields["payment_method"].label,
            "Payment method",
        )
        self.assertEqual(
            deposit_form.fields["payment_method"].label,
            "Payment method",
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
