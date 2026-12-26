from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Sum
from django.utils import timezone

from config.validators import validate_whole_rupees


ZERO = Decimal("0.00")


class Booking(models.Model):
    BOOKING_STATUS = [
        ("BOOKED", "Booked"),
        ("CHECKED_IN", "Checked In"),
        ("CHECKED_OUT", "Checked Out"),
        ("CANCELLED", "Cancelled"),
    ]

    PAYMENT_STATUS = [
        ("PENDING", "Pending"),
        ("PARTIAL", "Partially Paid"),
        ("PAID", "Paid"),
    ]

    guest_name = models.CharField(max_length=150)
    phone_number = models.CharField(max_length=15)
    guest_place = models.CharField(max_length=100, blank=True)
    guest_state = models.CharField(max_length=100, blank=True)

    id_proof_type = models.CharField(max_length=50, blank=True)
    id_proof = models.CharField(
        max_length=12,
        blank=True,
        verbose_name="Aadhaar card number",
    )
    id_verified = models.BooleanField(default=False)

    room = models.ForeignKey(
        "rooms.Room",
        on_delete=models.PROTECT,
        related_name="bookings",
    )

    check_in = models.DateField()
    check_out = models.DateField()

    check_in_at = models.DateTimeField(null=True, blank=True)
    check_out_at = models.DateTimeField(null=True, blank=True)

    number_of_guests = models.PositiveIntegerField(default=1)

    total_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=ZERO,
        validators=[validate_whole_rupees],
    )

    # This is the initially entered deposit amount, not a room payment.
    # Actual collections and refunds are recorded in the separate ledger.
    security_deposit_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=ZERO,
        verbose_name="Security Deposit Amount",
        validators=[validate_whole_rupees],
    )

    # Retained temporarily for compatibility with older records.
    security_deposit_method = models.CharField(
        max_length=10,
        blank=True,
        choices=[("CASH", "Cash"), ("UPI", "UPI")],
    )
    deposit_refunded = models.BooleanField(default=False)
    deposit_refund_method = models.CharField(max_length=10, blank=True)
    deposit_refunded_at = models.DateTimeField(null=True, blank=True)

    amount_paid = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=ZERO,
        validators=[validate_whole_rupees],
    )

    payment_status = models.CharField(
        max_length=10,
        choices=PAYMENT_STATUS,
        default="PENDING",
    )

    booking_status = models.CharField(
        max_length=15,
        choices=BOOKING_STATUS,
        default="BOOKED",
    )

    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["booking_status", "-created_at"]),
            models.Index(fields=["room", "booking_status", "check_in"]),
            models.Index(fields=["phone_number"]),
            models.Index(fields=["payment_status"]),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.check_in and self.check_out:
            if self.check_out <= self.check_in:
                errors["check_out"] = (
                    "Check-out date must be after check-in date."
                )

        if self.total_amount is not None and self.total_amount < ZERO:
            errors["total_amount"] = "Room bill cannot be negative."

        if (
            self.security_deposit_amount is not None
            and self.security_deposit_amount < ZERO
        ):
            errors["security_deposit_amount"] = (
                "Security deposit cannot be negative."
            )

        if self.number_of_guests < 1:
            errors["number_of_guests"] = (
                "At least one guest is required."
            )

        if self.room_id and self.check_in and self.check_out:
            overlapping = Booking.objects.filter(
                room_id=self.room_id,
                booking_status__in=["BOOKED", "CHECKED_IN"],
                check_in__lt=self.check_out,
                check_out__gt=self.check_in,
            )

            if self.pk:
                overlapping = overlapping.exclude(pk=self.pk)

            if overlapping.exists():
                errors["room"] = (
                    "This room already has a booking during those dates."
                )

        if errors:
            raise ValidationError(errors)

    def update_payment_summary(self):
        total = self.payments.aggregate(
            total=Sum("amount")
        )["total"] or ZERO

        self.amount_paid = total

        if total <= ZERO:
            self.payment_status = "PENDING"
        elif total < self.total_amount:
            self.payment_status = "PARTIAL"
        else:
            self.payment_status = "PAID"

        self.save(
            update_fields=["amount_paid", "payment_status"]
        )

    @property
    def balance_due(self):
        return max(self.total_amount - self.amount_paid, ZERO)

    @property
    def deposit_collected_total(self):
        transactions = self.deposit_transactions.all()
        return sum(
            (
                transaction.amount
                for transaction in transactions
                if transaction.transaction_type == "COLLECTION"
            ),
            ZERO,
        )

    @property
    def deposit_refunded_total(self):
        transactions = self.deposit_transactions.all()
        return sum(
            (
                transaction.amount
                for transaction in transactions
                if transaction.transaction_type == "REFUND"
            ),
            ZERO,
        )

    @property
    def deposit_balance(self):
        return self.deposit_collected_total - self.deposit_refunded_total

    def __str__(self):
        return f"{self.guest_name} - Room {self.room.room_number}"


class PaymentRecord(models.Model):
    PAYMENT_METHODS = [
        ("CASH", "Cash"),
        ("UPI", "UPI"),
    ]

    booking = models.ForeignKey(
        Booking,
        on_delete=models.PROTECT,
        related_name="payments",
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[validate_whole_rupees],
    )

    payment_method = models.CharField(
        max_length=10,
        choices=PAYMENT_METHODS,
    )

    transaction_reference = models.CharField(
        max_length=100,
        blank=True,
    )

    payment_date = models.DateTimeField(default=timezone.now)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-payment_date", "-id"]
        indexes = [
            models.Index(fields=["payment_date"]),
            models.Index(fields=["booking", "-payment_date"]),
        ]

    def clean(self):
        super().clean()

        if self.amount is None or self.amount <= ZERO:
            raise ValidationError({
                "amount": "Payment amount must be greater than zero."
            })

        if not self.booking_id:
            return

        other_payments = PaymentRecord.objects.filter(
            booking_id=self.booking_id
        )

        if self.pk:
            other_payments = other_payments.exclude(pk=self.pk)

        already_paid = other_payments.aggregate(
            total=Sum("amount")
        )["total"] or ZERO

        if already_paid + self.amount > self.booking.total_amount:
            remaining = max(
                self.booking.total_amount - already_paid,
                ZERO,
            )
            raise ValidationError({
                "amount": (
                    f"Payment exceeds the remaining room balance "
                    f"of ₹{remaining:.2f}."
                )
            })

    def save(self, *args, **kwargs):
        self.full_clean()
        result = super().save(*args, **kwargs)
        self.booking.update_payment_summary()
        return result

    def delete(self, *args, **kwargs):
        booking = self.booking
        result = super().delete(*args, **kwargs)
        booking.update_payment_summary()
        return result

    def __str__(self):
        return f"₹{self.amount} - {self.booking.guest_name}"


class SecurityDepositTransaction(models.Model):
    TRANSACTION_TYPES = [
        ("COLLECTION", "Deposit Collected"),
        ("REFUND", "Deposit Refunded"),
    ]

    PAYMENT_METHODS = [
        ("CASH", "Cash"),
        ("UPI", "UPI"),
    ]

    booking = models.ForeignKey(
        Booking,
        on_delete=models.PROTECT,
        related_name="deposit_transactions",
    )

    transaction_type = models.CharField(
        max_length=12,
        choices=TRANSACTION_TYPES,
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[validate_whole_rupees],
    )

    payment_method = models.CharField(
        max_length=10,
        choices=PAYMENT_METHODS,
    )

    transaction_date = models.DateTimeField(default=timezone.now)

    transaction_reference = models.CharField(
        max_length=100,
        blank=True,
    )

    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-transaction_date", "-id"]
        indexes = [
            models.Index(fields=["transaction_date"]),
            models.Index(fields=["booking", "transaction_type"]),
        ]

    def clean(self):
        super().clean()

        if self.amount is None or self.amount <= ZERO:
            raise ValidationError({
                "amount": "Deposit transaction amount must be positive."
            })

        if not self.booking_id:
            return

        if self.transaction_type == "REFUND":
            collections = SecurityDepositTransaction.objects.filter(
                booking_id=self.booking_id,
                transaction_type="COLLECTION",
            )

            refunds = SecurityDepositTransaction.objects.filter(
                booking_id=self.booking_id,
                transaction_type="REFUND",
            )

            if self.pk:
                refunds = refunds.exclude(pk=self.pk)

            collected = collections.aggregate(
                total=Sum("amount")
            )["total"] or ZERO

            refunded = refunds.aggregate(
                total=Sum("amount")
            )["total"] or ZERO

            remaining = collected - refunded

            if self.amount > remaining:
                raise ValidationError({
                    "amount": (
                        f"Refund exceeds the available deposit balance "
                        f"of ₹{remaining:.2f}."
                    )
                })

    def __str__(self):
        return (
            f"{self.get_transaction_type_display()} "
            f"₹{self.amount} - {self.booking.guest_name}"
        )