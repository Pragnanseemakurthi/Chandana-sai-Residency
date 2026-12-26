from django.urls import path

from . import views


urlpatterns = [
    path("", views.home, name="dashboard"),

    # Rooms
    path("rooms/", views.rooms_page, name="rooms_page"),
    path("rooms/add/", views.room_create, name="room_create"),
    path("rooms/<int:room_id>/edit/", views.room_edit, name="room_edit"),
    path(
        "rooms/<int:room_id>/maintenance/",
        views.toggle_room_maintenance,
        name="toggle_room_maintenance",
    ),
    path(
        "rooms/<int:room_id>/deactivate/",
        views.deactivate_room,
        name="deactivate_room",
    ),

    # Bookings
    path("bookings/", views.bookings_page, name="bookings_page"),
    path("bookings/add/", views.booking_create, name="booking_create"),
    path(
        "bookings/<int:booking_id>/edit/",
        views.booking_edit,
        name="booking_edit",
    ),
    path(
        "bookings/<int:booking_id>/check-in/",
        views.check_in_booking,
        name="check_in_booking",
    ),
    path(
        "bookings/<int:booking_id>/check-out/",
        views.check_out_booking,
        name="check_out_booking",
    ),

    # Room payments
    path("payments/", views.payments_page, name="payments_page"),
    path("payments/add/", views.payment_create, name="payment_create"),
    path(
        "payments/<int:payment_id>/",
        views.payment_detail,
        name="payment_detail",
    ),

    # Security deposit ledger
    path(
        "deposits/",
        views.deposit_transactions_page,
        name="deposit_transactions_page",
    ),
    path(
        "deposits/add/",
        views.deposit_transaction_create,
        name="deposit_transaction_create",
    ),
    path(
        "bookings/<int:booking_id>/deposit-refund/",
        views.refund_security_deposit,
        name="refund_security_deposit",
    ),

    # Guest records
    path("guests/", views.guests_page, name="guests_page"),
    path("guests/detail/", views.guest_detail, name="guest_detail"),
]