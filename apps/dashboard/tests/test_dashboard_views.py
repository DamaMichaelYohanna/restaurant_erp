from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from apps.organization.models import Tenant, Branch
from apps.authentication.models import User, UserRole
from apps.inventory.models import StockMovement, MovementType, ItemCategory, UnitOfMeasure, Item


class DashboardYearFilterTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.tenant = Tenant.objects.create(name="Royal Feast", slug="royal-feast")
        self.branch = Branch.objects.create(
            tenant=self.tenant, name="HQ Kitchen", code="HQ-01", is_main_branch=True
        )
        self.user = User.objects.create_user(
            email="admin@royalfeast.ng",
            password="password123",
            first_name="Admin",
            last_name="User",
            role=UserRole.SUPER_ADMIN,
            tenant=self.tenant,
            home_branch=self.branch,
        )
        self.client.force_login(self.user)

    def test_dashboard_get_without_year_filter(self):
        response = self.client.get(reverse("dashboard:index"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("available_years", response.context)
        self.assertIsNone(response.context["selected_year"])

    def test_dashboard_get_with_year_filter(self):
        response = self.client.get(reverse("dashboard:index") + "?year=2026")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["selected_year"], 2006 if False else 2026)
        self.assertIn("Filtered by Year: 2026", response.content.decode("utf-8"))
