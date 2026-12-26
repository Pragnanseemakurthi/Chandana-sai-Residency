
from django import forms
from django.contrib import admin, messages
from django.db import models
from django.utils import timezone
from .models import (
    Booking,
    PaymentRecord,
    SecurityDepositTransaction,
)


@admin.action(description="Check in selected guests")
def check_in_guests(modeladmin, request, queryset):
    today = timezone.localdate()
    success = 0

    for booking in queryset:
        if booking.booking_status != 'BOOKED':
            continue
        if booking.check_in > today:
            continue

        booking.booking_status = 'CHECKED_IN'
        booking.check_in_at = timezone.now()
        booking.save(
            update_fields=['booking_status', 'check_in_at']
        )
        if booking.room.status != 'MAINTENANCE':
            booking.room.status = 'OCCUPIED'
            booking.room.save(update_fields=['status'])
        success += 1

    messages.success(
        request,
        f"{success} guest(s) checked in."
    )


@admin.action(description="Check out selected guests")
def check_out_guests(modeladmin, request, queryset):
    success = 0

    for booking in queryset:
        if booking.booking_status != 'CHECKED_IN':
            continue

        booking.booking_status = 'CHECKED_OUT'
        booking.check_out_at = timezone.now()
        booking.save(
            update_fields=['booking_status', 'check_out_at']
        )
        booking.update_payment_summary()
        another_guest = Booking.objects.filter(
            room=booking.room,
            booking_status='CHECKED_IN',
        ).exclude(pk=booking.pk).exists()
        if not another_guest and booking.room.status != 'MAINTENANCE':
            booking.room.status = 'AVAILABLE'
            booking.room.save(update_fields=['status'])
        success += 1

    messages.success(
        request,
        f"{success} guest(s) checked out. Outstanding balances remain recorded."
    )


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    exclude = ('id_proof_type',)
    formfield_overrides = {
        models.DecimalField: {
            "widget": forms.NumberInput(attrs={
                "min": "0",
                "step": "1",
                "inputmode": "numeric",
            }),
        },
    }

    list_display = (
        'guest_name',
        'phone_number',
        'room',
        'check_in',
        'check_out',
        'booking_status',
        'total_amount',
        'amount_paid',
        'payment_status',
    )

    list_filter = (
        'booking_status',
        'payment_status',
        'check_in',
    )

    search_fields = (
        'guest_name',
        'phone_number',
        'room__room_number',
    )

    ordering = ('-created_at',)

    actions = [check_in_guests, check_out_guests]


@admin.register(PaymentRecord)
class PaymentRecordAdmin(admin.ModelAdmin):
    formfield_overrides = {
        models.DecimalField: {
            "widget": forms.NumberInput(attrs={
                "min": "0",
                "step": "1",
                "inputmode": "numeric",
            }),
        },
    }

    list_display = (
        'booking',
        'amount',
        'payment_method',
        'payment_date',
        'transaction_reference',
    )

    list_filter = (
        'payment_method',
        'payment_date',
    )

    search_fields = (
        'booking__guest_name',
        'booking__phone_number',
        'transaction_reference',
    )

    ordering = ('-payment_date',)


@admin.register(SecurityDepositTransaction)
class SecurityDepositTransactionAdmin(admin.ModelAdmin):
    formfield_overrides = {
        models.DecimalField: {
            "widget": forms.NumberInput(attrs={
                "min": "0",
                "step": "1",
                "inputmode": "numeric",
            }),
        },
    }
    list_display = (
        'booking',
        'transaction_type',
        'amount',
        'payment_method',
        'transaction_date',
        'transaction_reference',
    )
    list_filter = (
        'transaction_type',
        'payment_method',
        'transaction_date',
    )
    search_fields = (
        'booking__guest_name',
        'booking__phone_number',
        'transaction_reference',
    )
    ordering = ('-transaction_date',)
