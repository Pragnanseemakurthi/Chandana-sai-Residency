from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from bookings.models import Booking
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

    def test_bookings_search_accepts_search_parameter(self):
        response = self.client.get(
            reverse("bookings_page"),
            {"search": "Test Guest"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Guest")

    def test_deposit_search_accepts_search_parameter(self):
        response = self.client.get(
            reverse("deposit_transactions_page"),
            {"search": "9999999999"},
        )

        self.assertEqual(response.status_code, 200)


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
