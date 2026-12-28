from datetime import timedelta
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from bookings.models import (
    Booking,
    PaymentRecord,
    SecurityDepositTransaction,
)
from rooms.models import Room


class DashboardRegressionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="reception",
            password="test-password",
        )
        self.client.force_login(self.user)
        self.room = Room.objects.create(
            room_number="101",
            room_type="DELUXE",
            price_per_night=Decimal("1500.00"),
        )
        today = timezone.localdate()
        self.booking = Booking.objects.create(
            guest_name="Test Guest",
            phone_number="9999999999",
            room=self.room,
            check_in=today,
            check_out=today + timedelta(days=1),
            number_of_guests=1,
            total_amount=Decimal("1500.00"),
        )

    def test_guest_detail_displays_booking_history(self):
        response = self.client.get(
            reverse("guest_detail"),
            {"phone": self.booking.phone_number},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Guest")
        self.assertContains(response, "Room 101")
        self.assertContains(response, "booking-booked")
        self.assertContains(response, "metric-room-paid")
        self.assertContains(response, "ledger-deposit-transactions")

    def test_dashboard_renders_loading_indicator(self):
        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="loading-overlay"')
        self.assertContains(response, 'class="app-shell page-dashboard"')
        self.assertContains(response, "Aswaraopet")
        self.assertNotContains(response, "Lodge operations overview")
        self.assertNotContains(response, "Recent bookings")
        self.assertContains(response, 'class="btn btn-new-booking"')
        self.assertContains(
            response,
            ".btn-new-booking{background:#b42318;padding:15px 22px;font-size:17px}",
        )
        self.assertContains(response, 'class="btn btn-room-payment"')
        self.assertContains(
            response,
            ".btn-room-payment{background:#16834a;padding:15px 22px;font-size:17px}",
        )
        self.assertNotContains(response, "+ Deposit")

    def test_rooms_page_shows_phone_for_upcoming_guest(self):
        Room.objects.create(
            room_number="102",
            room_type="SUITE",
            price_per_night=Decimal("2000.00"),
        )
        response = self.client.get(reverse("rooms_page"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.booking.guest_name)
        self.assertContains(response, self.booking.phone_number)
        self.assertContains(response, "No booking currently.")
        self.assertNotContains(
            response,
            "Room availability, current guests and upcoming bookings.",
        )
        self.assertNotContains(response, "Since ")
        self.assertContains(response, 'class="btn primary room-add-button"')
        self.assertContains(
            response,
            ".btn.room-add-button{background:#7656b5;color:#fff;padding:12px 16px;font-size:15px}",
        )
        self.assertContains(response, ".primary{background:#c4b5fd;color:#312e81}")
        self.assertContains(
            response,
            ".card.room-type-deluxe{background:#fff1d6;border-color:#e2c89b}",
        )
        self.assertContains(
            response,
            ".card.room-type-suite{background:#d7b89d;border-color:#b99170}",
        )

    def test_booking_create_records_initial_room_payment(self):
        form_response = self.client.get(reverse("booking_create"))
        self.assertContains(
            form_response,
            '<span class="phone-prefix" aria-hidden="true">+91</span>',
        )
        self.assertContains(form_response, "cash-icon")
        self.assertContains(form_response, "upi-icon")

        check_in = timezone.localdate() + timedelta(days=3)
        response = self.client.post(
            reverse("booking_create"),
            {
                "guest_name": "New Guest",
                "phone_number": "8888888888",
                "guest_place": "Hyderabad",
                "guest_state": "Telangana",
                "id_proof": "",
                "room": self.room.pk,
                "check_in": check_in.isoformat(),
                "check_out": (check_in + timedelta(days=1)).isoformat(),
                "number_of_guests": 1,
                "total_amount": "1500.00",
                "security_deposit_amount": "",
                "initial_payment_amount": "500.00",
                "room_payment_method": "UPI",
                "notes": "Initial payment test",
            },
        )

        self.assertRedirects(
            response,
            reverse("bookings_page"),
            fetch_redirect_response=False,
        )
        bookings_response = self.client.get(response.url)
        self.assertContains(
            bookings_response,
            "Send booking details on WhatsApp",
        )
        self.assertContains(bookings_response, "wa.me/918888888888")
        self.assertNotContains(
            self.client.get(reverse("bookings_page")),
            "Send booking details on WhatsApp",
        )
        booking = Booking.objects.get(phone_number="+918888888888")
        payment = PaymentRecord.objects.get(booking=booking)
        self.assertEqual(booking.amount_paid, Decimal("500.00"))
        self.assertEqual(booking.security_deposit_amount, Decimal("0.00"))
        self.assertEqual(booking.payment_status, "PARTIAL")
        self.assertEqual(payment.payment_method, "UPI")
        self.assertFalse(
            SecurityDepositTransaction.objects.filter(
                booking=booking,
                transaction_type="COLLECTION",
            ).exists()
        )

    def test_bookings_page_offers_whatsapp_booking_and_balance_details(self):
        PaymentRecord.objects.create(
            booking=self.booking,
            amount=Decimal("500.00"),
            payment_method="CASH",
        )
        SecurityDepositTransaction.objects.create(
            booking=self.booking,
            transaction_type="COLLECTION",
            amount=Decimal("300.00"),
            payment_method="CASH",
        )
        SecurityDepositTransaction.objects.create(
            booking=self.booking,
            transaction_type="REFUND",
            amount=Decimal("100.00"),
            payment_method="CASH",
        )

        response = self.client.get(reverse("bookings_page"))
        booking = response.context["bookings"][0]
        message = parse_qs(
            urlsplit(booking.whatsapp_message_url).query
        )["text"][0]

        self.assertContains(response, "Send details via WhatsApp")
        self.assertContains(response, "wa.me/919999999999")
        self.assertContains(
            response,
            'class="btn btn-success" href="/payments/add/">+ Room Payment</a>',
        )
        self.assertNotContains(response, "+ Deposit Transaction")
        self.assertIn("Room: 101 (Deluxe)", message)
        self.assertIn("Room bill: ₹1500.00", message)
        self.assertIn("Amount paid: ₹500.00", message)
        self.assertIn("Room balance due: ₹1000.00", message)
        self.assertIn(
            "Security deposit refundable after checkout inspection: ₹200.00",
            message,
        )

    def test_bookings_search_accepts_search_parameter(self):
        response = self.client.get(
            reverse("bookings_page"),
            {"search": "Test Guest"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Guest")
        self.assertNotContains(
            response,
            "Bookings, room payments and refundable deposits",
        )

    def test_booking_cards_have_distinct_checked_in_and_checked_out_classes(self):
        for status, card_class in (
            ("CHECKED_IN", "checked-in"),
            ("CHECKED_OUT", "checked-out"),
        ):
            with self.subTest(status=status):
                self.booking.booking_status = status
                self.booking.save(update_fields=["booking_status"])
                response = self.client.get(reverse("bookings_page"))

                self.assertContains(
                    response,
                    f'class="booking-card {card_class}"',
                )

    def test_deposit_search_accepts_search_parameter(self):
        response = self.client.get(
            reverse("deposit_transactions_page"),
            {"search": "9999999999"},
        )

        self.assertEqual(response.status_code, 200)

    def test_room_payments_page_labels_payment_as_balance_payment(self):
        response = self.client.get(reverse("payments_page"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "+ Record Balance Payment")
        self.assertNotContains(
            response,
            "Payments received against room bills only.",
        )

    def test_guest_records_page_has_no_caption(self):
        response = self.client.get(reverse("guests_page"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(
            response,
            "Guest visit history and total room payments recorded.",
        )

    def test_payment_forms_show_cash_and_upi_icons(self):
        for url_name in ("payment_create", "deposit_transaction_create"):
            with self.subTest(form=url_name):
                response = self.client.get(reverse(url_name))

                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "cash-icon")
                self.assertContains(response, "upi-icon")


class AuthenticationFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="staff",
            password="secure-test-password",
        )

    def test_dashboard_redirects_anonymous_user_to_login(self):
        response = self.client.get(reverse("dashboard"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('dashboard')}",
        )

    def test_login_sends_authenticated_user_to_dashboard(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": "staff",
                "password": "secure-test-password",
            },
        )

        self.assertRedirects(response, reverse("dashboard"))

    def test_invalid_login_stays_on_login_page(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": "staff",
                "password": "incorrect",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "username or password was not recognized")
        self.assertContains(response, 'id="loading-overlay"')

    def test_logout_ends_session_and_returns_to_login(self):
        self.client.force_login(self.user)

        response = self.client.post(reverse("logout"))

        self.assertRedirects(response, reverse("login"))
        dashboard_response = self.client.get(reverse("dashboard"))
        self.assertRedirects(
            dashboard_response,
            f"{reverse('login')}?next={reverse('dashboard')}",
        )

    def test_admin_index_uses_lodge_branding_and_custom_styles(self):
        self.user.is_staff = True
        self.user.is_superuser = True
        self.user.save(update_fields=["is_staff", "is_superuser"])
        self.client.force_login(self.user)

        response = self.client.get(reverse("admin:index"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "CHANDANA SAI RESIDENCY")
        self.assertContains(response, "dashboard/css/admin.css")
        self.assertContains(response, 'id="loading-overlay"')
