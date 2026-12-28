
from decimal import Decimal
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.core.paginator import Paginator
from django.db.models import Count, Max, Prefetch, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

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
from rooms.forms import RoomForm
from rooms.models import Room


# ---------------------------------------------------------
# SHARED HELPERS
# ---------------------------------------------------------

def add_validation_messages(request, error):
    """Display Django model/form validation errors as messages."""
    if hasattr(error, "message_dict"):
        for field_errors in error.message_dict.values():
            for message in field_errors:
                messages.error(request, message)
    else:
        for message in error.messages:
            messages.error(request, message)


def booking_whatsapp_url(booking):
    phone_digits = "".join(
        character
        for character in booking.phone_number
        if character.isdigit()
    )
    if len(phone_digits) == 10:
        phone_digits = f"91{phone_digits}"
    if len(phone_digits) != 12 or not phone_digits.startswith("91"):
        return None

    message = "\n".join([
        f"Hello {booking.guest_name},",
        "Your booking at Chandana Sai Residency:",
        f"Room: {booking.room.room_number} ({booking.room.get_room_type_display()})",
        f"Check-in: {booking.check_in:%d %b %Y}",
        f"Check-out: {booking.check_out:%d %b %Y}",
        f"Guests: {booking.number_of_guests}",
        f"Room bill: ₹{booking.total_amount:.2f}",
        f"Amount paid: ₹{booking.amount_paid:.2f}",
        f"Room balance due: ₹{booking.balance_due:.2f}",
        (
            "Security deposit refundable after checkout inspection: "
            f"₹{booking.deposit_balance:.2f}"
        ),
    ])
    return f"https://wa.me/{phone_digits}?{urlencode({'text': message})}"


# ---------------------------------------------------------
# DASHBOARD
# ---------------------------------------------------------

@login_required
def home(request):
    today = timezone.localdate()

    active_rooms = Room.objects.filter(is_active=True)
    room_counts = active_rooms.aggregate(
        total_rooms=Count("id"),
        available_rooms=Count("id", filter=Q(status="AVAILABLE")),
        occupied_rooms=Count("id", filter=Q(status="OCCUPIED")),
        maintenance_rooms=Count("id", filter=Q(status="MAINTENANCE")),
    )

    active_bookings = Booking.objects.exclude(
        booking_status__in=["CANCELLED", "CHECKED_OUT"]
    )
    pending_totals = active_bookings.aggregate(
        total_amount=Sum("total_amount"),
        amount_paid=Sum("amount_paid"),
    )
    total_pending = (
        (pending_totals["total_amount"] or Decimal("0.00"))
        - (pending_totals["amount_paid"] or Decimal("0.00"))
    )

    today_payments = PaymentRecord.objects.filter(
        payment_date__date=today
    )

    today_deposits = SecurityDepositTransaction.objects.filter(
        transaction_date__date=today
    )

    today_room_payments = (
        today_payments.aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )

    today_deposit_collections = (
        today_deposits.filter(
            transaction_type="COLLECTION"
        ).aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )

    today_deposit_refunds = (
        today_deposits.filter(
            transaction_type="REFUND"
        ).aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )

    today_arrivals = Booking.objects.filter(
        check_in=today,
        booking_status="BOOKED",
    ).select_related("room").order_by("room__room_number")

    today_departures = Booking.objects.filter(
        check_out=today,
        booking_status="CHECKED_IN",
    ).select_related("room").order_by("room__room_number")

    context = {
        "today": today,

        "total_rooms": room_counts["total_rooms"],
        "available_rooms": room_counts["available_rooms"],
        "occupied_rooms": room_counts["occupied_rooms"],
        "maintenance_rooms": room_counts["maintenance_rooms"],

        "total_bookings": Booking.objects.exclude(
            booking_status="CANCELLED"
        ).count(),

        "checked_in_bookings": Booking.objects.filter(
            booking_status="CHECKED_IN"
        ).count(),

        "today_arrivals": today_arrivals,
        "today_departures": today_departures,
        "today_arrivals_count": today_arrivals.count(),
        "today_departures_count": today_departures.count(),

        "total_pending": total_pending,
        "today_room_payments": today_room_payments,
        "today_deposit_collections": today_deposit_collections,
        "today_deposit_refunds": today_deposit_refunds,

    }

    return render(request, "dashboard/dashboard.html", context)


# ---------------------------------------------------------
# ROOMS
# ---------------------------------------------------------

@login_required
def rooms_page(request):
    rooms = Room.objects.filter(
        is_active=True
    ).prefetch_related(
        Prefetch(
            "bookings",
            queryset=Booking.objects.filter(
                booking_status="CHECKED_IN",
            ).order_by("-check_in_at"),
            to_attr="current_bookings",
        ),
        Prefetch(
            "bookings",
            queryset=Booking.objects.filter(
                booking_status="BOOKED",
                check_in__gte=timezone.localdate(),
            ).order_by("check_in", "id"),
            to_attr="next_bookings",
        ),
    ).order_by("room_number")

    room_rows = []

    for room in rooms:
        current_booking = room.current_bookings[0] if room.current_bookings else None
        next_booking = room.next_bookings[0] if room.next_bookings else None

        room_rows.append({
            "room": room,
            "current_booking": current_booking,
            "next_booking": next_booking,
        })

    return render(
        request,
        "dashboard/rooms.html",
        {"room_rows": room_rows},
    )


@login_required
def room_create(request):
    if request.method == "POST":
        form = RoomForm(request.POST)

        if form.is_valid():
            form.save()
            messages.success(request, "Room added successfully.")
            return redirect("rooms_page")
    else:
        form = RoomForm()

    return render(
        request,
        "dashboard/room_form.html",
        {
            "form": form,
            "page_title": "Add Room",
        },
    )


@login_required
def room_edit(request, room_id):
    room = get_object_or_404(Room, pk=room_id)

    if request.method == "POST":
        form = RoomForm(request.POST, instance=room)

        if form.is_valid():
            form.save()
            messages.success(request, "Room updated successfully.")
            return redirect("rooms_page")
    else:
        form = RoomForm(instance=room)

    return render(
        request,
        "dashboard/room_form.html",
        {
            "form": form,
            "page_title": "Edit Room",
            "room": room,
        },
    )


@login_required
@require_POST
def toggle_room_maintenance(request, room_id):
    with transaction.atomic():
        room = get_object_or_404(
            Room.objects.select_for_update(),
            pk=room_id,
        )

        if not room.is_active:
            messages.error(request, "This room is inactive.")
            return redirect("rooms_page")

        checked_in_exists = Booking.objects.filter(
            room=room,
            booking_status="CHECKED_IN",
        ).exists()

        if checked_in_exists:
            messages.error(
                request,
                "Maintenance cannot be enabled while a guest is checked in.",
            )
            return redirect("rooms_page")

        if room.status == "MAINTENANCE":
            room.status = "AVAILABLE"
            messages.success(request, "Room marked as available.")
        else:
            room.status = "MAINTENANCE"
            messages.success(request, "Room marked for maintenance.")

        room.save(update_fields=["status"])

    return redirect("rooms_page")


@login_required
@require_POST
def deactivate_room(request, room_id):
    with transaction.atomic():
        room = get_object_or_404(
            Room.objects.select_for_update(),
            pk=room_id,
        )

        checked_in_exists = Booking.objects.filter(
            room=room,
            booking_status="CHECKED_IN",
        ).exists()

        future_booking_exists = Booking.objects.filter(
            room=room,
            booking_status="BOOKED",
            check_out__gt=timezone.localdate(),
        ).exists()

        if checked_in_exists:
            messages.error(
                request,
                "A room with a checked-in guest cannot be deactivated.",
            )
        elif future_booking_exists:
            messages.error(
                request,
                "This room has upcoming bookings. Reassign or cancel those "
                "bookings before deactivating the room.",
            )
        else:
            room.is_active = False
            room.save(update_fields=["is_active"])
            messages.success(request, "Room deactivated successfully.")

    return redirect("rooms_page")


# ---------------------------------------------------------
# BOOKINGS
# ---------------------------------------------------------

@login_required
def bookings_page(request):
    bookings = Booking.objects.select_related(
        "room"
    ).prefetch_related(
        "payments",
        "deposit_transactions",
    ).order_by("-created_at")

    search = request.GET.get("search", request.GET.get("q", "")).strip()
    selected_status = request.GET.get("status", "").strip()

    if search:
        bookings = bookings.filter(
            Q(guest_name__icontains=search)
            | Q(phone_number__icontains=search)
            | Q(room__room_number__icontains=search)
            | Q(id_proof__icontains=search)
        )

    if selected_status:
        bookings = bookings.filter(
            booking_status=selected_status
        )

    bookings = Paginator(bookings, 24).get_page(request.GET.get("page"))
    for booking in bookings:
        booking.whatsapp_message_url = booking_whatsapp_url(booking)

    created_booking_id = request.session.pop("created_booking_id", None)
    created_booking = None
    if created_booking_id is not None:
        created_booking = (
            Booking.objects.select_related("room").prefetch_related(
                "payments",
                "deposit_transactions",
            ).filter(pk=created_booking_id).first()
        )
        if created_booking:
            created_booking.whatsapp_message_url = booking_whatsapp_url(
                created_booking
            )

    context = {
        "bookings": bookings,
        "created_booking": created_booking,
        "search": search,
        "selected_status": selected_status,
        "status_choices": Booking.BOOKING_STATUS,
    }

    return render(
        request,
        "dashboard/bookings.html",
        context,
    )


@login_required
def booking_create(request):
    if request.method == "POST":
        form = BookingForm(request.POST)

        if form.is_valid():
            try:
                with transaction.atomic():
                    booking = form.save(commit=False)

                    # Lock the selected room before checking availability.
                    room = get_object_or_404(
                        Room.objects.select_for_update(),
                        pk=booking.room_id,
                    )

                    if not room.is_active:
                        raise ValidationError(
                            "This room is inactive and cannot be booked."
                        )

                    if room.status == "MAINTENANCE":
                        raise ValidationError(
                            "This room is currently under maintenance."
                        )

                    booking.full_clean()
                    booking.save()

                    # Record the initial deposit separately from room payments.
                    deposit_amount = booking.security_deposit_amount

                    if deposit_amount and deposit_amount > 0:
                        SecurityDepositTransaction.objects.create(
                            booking=booking,
                            transaction_type="COLLECTION",
                            amount=deposit_amount,
                            payment_method=form.cleaned_data[
                                "room_payment_method"
                            ],
                            transaction_date=timezone.now(),
                            notes="Initial security deposit collection.",
                        )

                    initial_payment = (
                        form.cleaned_data.get("initial_payment_amount")
                        or Decimal("0.00")
                    )
                    if initial_payment > 0:
                        PaymentRecord.objects.create(
                            booking=booking,
                            amount=initial_payment,
                            payment_method=form.cleaned_data[
                                "room_payment_method"
                            ],
                            payment_date=timezone.now(),
                        )

                messages.success(
                    request,
                    "Booking created successfully.",
                )
                request.session["created_booking_id"] = booking.pk
                return redirect("bookings_page")

            except ValidationError as error:
                add_validation_messages(request, error)

    else:
        form = BookingForm()

    return render(
        request,
        "dashboard/booking_form.html",
        {
            "form": form,
            "page_title": "Create Booking",
        },
    )


@login_required
def booking_edit(request, booking_id):
    if request.method == "POST":
        with transaction.atomic():
            booking = get_object_or_404(
                Booking.objects.select_for_update().select_related("room"),
                pk=booking_id,
            )

            if booking.booking_status != "BOOKED":
                messages.error(
                    request,
                    "Only bookings that have not checked in can be edited.",
                )
                return redirect("bookings_page")

            form = BookingForm(
                request.POST,
                instance=booking,
            )

            if form.is_valid():
                try:
                    updated_booking = form.save(commit=False)

                    # Lock the selected room if the booking changes rooms.
                    room = get_object_or_404(
                        Room.objects.select_for_update(),
                        pk=updated_booking.room_id,
                    )

                    if not room.is_active:
                        raise ValidationError(
                            "This room is inactive and cannot be booked."
                        )

                    if room.status == "MAINTENANCE":
                        raise ValidationError(
                            "This room is currently under maintenance."
                        )

                    updated_booking.full_clean()
                    updated_booking.save()

                    messages.success(
                        request,
                        "Booking updated successfully.",
                    )
                    return redirect("bookings_page")

                except ValidationError as error:
                    add_validation_messages(request, error)

    else:
        booking = get_object_or_404(
            Booking.objects.select_related("room"),
            pk=booking_id,
        )

        if booking.booking_status != "BOOKED":
            messages.error(
                request,
                "Only bookings that have not checked in can be edited.",
            )
            return redirect("bookings_page")

        form = BookingForm(instance=booking)

    return render(
        request,
        "dashboard/booking_form.html",
        {
            "form": form,
            "page_title": "Edit Booking",
            "booking": booking,
        },
    )


# ---------------------------------------------------------
# CHECK-IN
# ---------------------------------------------------------

@login_required
@require_POST
def check_in_booking(request, booking_id):
    today = timezone.localdate()

    with transaction.atomic():
        booking = get_object_or_404(
            Booking.objects.select_for_update().select_related("room"),
            pk=booking_id,
        )

        if booking.booking_status != "BOOKED":
            messages.error(
                request,
                "This booking cannot be checked in.",
            )
            return redirect("bookings_page")

        if booking.check_in > today:
            messages.error(
                request,
                "This booking is scheduled for a future date.",
            )
            return redirect("bookings_page")

        if booking.check_out <= today:
            messages.error(
                request,
                "The booking checkout date has already passed. Edit the "
                "booking dates before checking in.",
            )
            return redirect("bookings_page")

        room = get_object_or_404(
            Room.objects.select_for_update(),
            pk=booking.room_id,
        )

        if not room.is_active:
            messages.error(
                request,
                "This room is inactive.",
            )
            return redirect("bookings_page")

        if room.status == "MAINTENANCE":
            messages.error(
                request,
                "This room is under maintenance.",
            )
            return redirect("bookings_page")

        another_checked_in_booking = Booking.objects.filter(
            room=room,
            booking_status="CHECKED_IN",
        ).exclude(
            pk=booking.pk,
        ).exists()

        if another_checked_in_booking:
            messages.error(
                request,
                "Another guest is already checked into this room.",
            )
            return redirect("bookings_page")

        # If the room says OCCUPIED but no active checked-in booking exists,
        # treat the booking records as the source of truth and reconcile it.
        booking.booking_status = "CHECKED_IN"
        booking.check_in_at = timezone.now()
        booking.save(
            update_fields=[
                "booking_status",
                "check_in_at",
            ]
        )

        room.status = "OCCUPIED"
        room.save(update_fields=["status"])

    messages.success(
        request,
        f"Guest checked into Room {room.room_number} successfully.",
    )
    return redirect("bookings_page")


# ---------------------------------------------------------
# CHECK-OUT
# ---------------------------------------------------------

@login_required
@require_POST
def check_out_booking(request, booking_id):
    with transaction.atomic():
        booking = get_object_or_404(
            Booking.objects.select_for_update().select_related("room"),
            pk=booking_id,
        )

        if booking.booking_status != "CHECKED_IN":
            messages.error(
                request,
                "Only checked-in bookings can be checked out.",
            )
            return redirect("bookings_page")

        booking.update_payment_summary()

        if booking.balance_due > 0:
            confirmation = request.POST.get(
                "confirm_outstanding_balance"
            )

            if confirmation != "yes":
                messages.error(
                    request,
                    "This guest has an outstanding room balance. "
                    "Confirm the outstanding balance before checkout.",
                )
                return redirect("bookings_page")

        room = get_object_or_404(
            Room.objects.select_for_update(),
            pk=booking.room_id,
        )

        booking.booking_status = "CHECKED_OUT"
        booking.check_out_at = timezone.now()
        booking.save(
            update_fields=[
                "booking_status",
                "check_out_at",
            ]
        )

        another_checked_in_booking = Booking.objects.filter(
            room=room,
            booking_status="CHECKED_IN",
        ).exclude(
            pk=booking.pk,
        ).exists()

        if not another_checked_in_booking and room.status != "MAINTENANCE":
            room.status = "AVAILABLE"
            room.save(update_fields=["status"])

        outstanding_balance = booking.balance_due

    if outstanding_balance > 0:
        messages.warning(
            request,
            f"Checkout completed. Outstanding room balance: "
            f"₹{outstanding_balance}. This amount remains receivable.",
        )
    else:
        messages.success(
            request,
            "Guest checked out successfully.",
        )

    return redirect("bookings_page")


# ---------------------------------------------------------
# ROOM PAYMENT LEDGER
# ---------------------------------------------------------

@login_required
def payments_page(request):
    payments = PaymentRecord.objects.select_related(
        "booking",
        "booking__room",
    ).order_by("-payment_date")

    search = request.GET.get("search", request.GET.get("q", "")).strip()

    if search:
        payments = payments.filter(
            Q(booking__guest_name__icontains=search)
            | Q(booking__phone_number__icontains=search)
            | Q(booking__room__room_number__icontains=search)
            | Q(transaction_reference__icontains=search)
        )

    total_received = (
        payments.aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )
    payments = Paginator(payments, 25).get_page(request.GET.get("page"))

    return render(
        request,
        "dashboard/payments.html",
        {
            "payments": payments,
            "search": search,
            "total_received": total_received,
        },
    )


@login_required
def payment_create(request):
    if request.method == "POST":
        form = PaymentRecordForm(request.POST)

        if form.is_valid():
            try:
                with transaction.atomic():
                    booking_id = form.cleaned_data["booking"].pk

                    booking = get_object_or_404(
                        Booking.objects.select_for_update(),
                        pk=booking_id,
                    )

                    if booking.booking_status == "CANCELLED":
                        raise ValidationError(
                            "Payments cannot be added to cancelled bookings."
                        )

                    payment = form.save(commit=False)
                    payment.booking = booking
                    payment.full_clean()
                    payment.save()

                messages.success(
                    request,
                    "Room payment recorded successfully.",
                )
                return redirect("payments_page")

            except ValidationError as error:
                add_validation_messages(request, error)

    else:
        booking_id = request.GET.get("booking")
        initial = {}
        if booking_id:
            try:
                initial["booking"] = Booking.objects.get(pk=booking_id)
            except (Booking.DoesNotExist, ValueError, TypeError):
                pass
        form = PaymentRecordForm(initial=initial)

    return render(
        request,
        "dashboard/payment_form.html",
        {
            "form": form,
            "page_title": "Record Room Payment",
        },
    )


@login_required
def payment_detail(request, payment_id):
    payment = get_object_or_404(
        PaymentRecord.objects.select_related(
            "booking",
            "booking__room",
        ),
        pk=payment_id,
    )

    return render(
        request,
        "dashboard/payment_detail.html",
        {"payment": payment},
    )


# ---------------------------------------------------------
# SECURITY DEPOSIT LEDGER
# ---------------------------------------------------------

@login_required
def deposit_transactions_page(request):
    transactions = SecurityDepositTransaction.objects.select_related(
        "booking",
        "booking__room",
    ).order_by("-transaction_date")

    search = request.GET.get("search", request.GET.get("q", "")).strip()

    if search:
        transactions = transactions.filter(
            Q(booking__guest_name__icontains=search)
            | Q(booking__phone_number__icontains=search)
            | Q(booking__room__room_number__icontains=search)
            | Q(transaction_reference__icontains=search)
        )

    total_collected = (
        transactions.filter(
            transaction_type="COLLECTION"
        ).aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )

    total_refunded = (
        transactions.filter(
            transaction_type="REFUND"
        ).aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )
    transactions = Paginator(
        transactions,
        25,
    ).get_page(request.GET.get("page"))

    return render(
        request,
        "dashboard/deposit_transactions.html",
        {
            "transactions": transactions,
            "search": search,
            "total_collected": total_collected,
            "total_refunded": total_refunded,
            "deposit_balance_total": total_collected - total_refunded,
        },
    )


@login_required
def deposit_transaction_create(request):
    if request.method == "POST":
        form = SecurityDepositTransactionForm(request.POST)

        if form.is_valid():
            try:
                with transaction.atomic():
                    booking_id = form.cleaned_data["booking"].pk

                    booking = get_object_or_404(
                        Booking.objects.select_for_update(),
                        pk=booking_id,
                    )

                    if booking.booking_status == "CANCELLED":
                        raise ValidationError(
                            "Deposit transactions cannot be added to "
                            "cancelled bookings."
                        )

                    deposit_transaction = form.save(commit=False)
                    deposit_transaction.booking = booking
                    deposit_transaction.full_clean()
                    deposit_transaction.save()

                messages.success(
                    request,
                    "Security deposit transaction recorded successfully.",
                )
                return redirect("deposit_transactions_page")

            except ValidationError as error:
                add_validation_messages(request, error)

    else:
        booking_id = request.GET.get("booking")
        transaction_type = request.GET.get("type", "")
        initial = {}
        if booking_id:
            try:
                initial["booking"] = Booking.objects.get(pk=booking_id)
            except (Booking.DoesNotExist, ValueError, TypeError):
                pass
        if transaction_type in dict(SecurityDepositTransaction.TRANSACTION_TYPES):
            initial["transaction_type"] = transaction_type
        form = SecurityDepositTransactionForm(
            initial=initial,
        )

    return render(
        request,
        "dashboard/transaction_form.html",
        {
            "form": form,
            "page_title": "Record Security Deposit Transaction",
        },
    )


@login_required
@require_POST
def refund_security_deposit(request, booking_id):
    """
    Compatibility endpoint for older templates.
    Creates a refund ledger transaction rather than changing room payments.
    """
    with transaction.atomic():
        booking = get_object_or_404(
            Booking.objects.select_for_update(),
            pk=booking_id,
        )

        if booking.booking_status == "CANCELLED":
            messages.error(
                request,
                "A cancelled booking cannot receive a deposit refund.",
            )
            return redirect("bookings_page")

        amount = request.POST.get("amount")
        payment_method = request.POST.get("payment_method")
        reference = request.POST.get(
            "transaction_reference",
            request.POST.get("reference", ""),
        ).strip()

        try:
            refund = SecurityDepositTransaction(
                booking=booking,
                transaction_type="REFUND",
                amount=amount,
                payment_method=payment_method,
                transaction_date=timezone.now(),
                transaction_reference=reference,
            )
            refund.full_clean()
            refund.save()

        except (ValidationError, TypeError, ValueError) as error:
            if isinstance(error, ValidationError):
                add_validation_messages(request, error)
            else:
                messages.error(
                    request,
                    "Enter a valid refund amount.",
                )
            return redirect("bookings_page")

    messages.success(
        request,
        "Security deposit refund recorded successfully.",
    )
    return redirect("bookings_page")


# ---------------------------------------------------------
# GUESTS
# ---------------------------------------------------------

@login_required
def guests_page(request):
    guests = Booking.objects.exclude(
        booking_status="CANCELLED"
    ).values(
        "guest_name",
        "phone_number",
    ).annotate(
        total_bookings=Count("id"),
        last_visit=Max("check_in"),
        total_paid=Sum("amount_paid"),
    ).order_by("guest_name")

    search = request.GET.get("search", request.GET.get("q", "")).strip()

    if search:
        guests = guests.filter(
            Q(guest_name__icontains=search)
            | Q(phone_number__icontains=search)
        )

    guests = Paginator(guests, 25).get_page(request.GET.get("page"))

    return render(
        request,
        "dashboard/guests.html",
        {
            "guests": guests,
            "search": search,
        },
    )


@login_required
def guest_detail(request):
    phone = request.GET.get("phone", "").strip()

    if not phone:
        messages.error(request, "Guest phone number was not provided.")
        return redirect("guests_page")

    bookings = Booking.objects.filter(
        phone_number=phone,
    ).select_related(
        "room",
    ).prefetch_related(
        "payments",
        "deposit_transactions",
    ).order_by("-created_at")

    guest = bookings.first()

    if not guest:
        messages.error(request, "Guest record was not found.")
        return redirect("guests_page")

    return render(
        request,
        "dashboard/guest_detail.html",
        {
            "guest": guest,
            "bookings": bookings,
        },
    )
