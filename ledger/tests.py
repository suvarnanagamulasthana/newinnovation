import json
import os
from io import BytesIO
from zipfile import ZipFile
from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.urls import reverse

from .models import Donation, Donor, Expense, Kutumba
from .templatetags.money import inr


class LedgerTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="accountant", password="test-password-123")
        self.client.force_login(self.user)
        self.kutumba_one = Kutumba.objects.create(name="Family A")
        self.kutumba_two = Kutumba.objects.create(name="Family B")
        self.donor = Donor.objects.create(name="Test Donor")
        self.donor.kutumbas.add(self.kutumba_one, self.kutumba_two)

    def test_seed_migration_creates_eighteen_kutumba(self):
        self.assertEqual(Kutumba.objects.filter(name__startswith="Kutumba ").count(), 18)

    def test_dashboard_has_temple_focused_welcome_and_quick_actions(self):
        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Every offering matters.")
        self.assertContains(response, "DONOR COMMUNITY")
        self.assertContains(response, "Record a donation")

    def test_mobile_navigation_has_consistent_icon_labels_and_staff_manage_access(self):
        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'class="mobile-nav"')
        self.assertContains(response, "Home")
        self.assertContains(response, "Donors")
        self.assertContains(response, "Ledger")
        self.assertContains(response, "Reports")
        self.assertNotContains(response, ">Manage</span>")

        admin = get_user_model().objects.create_user(
            username="mobile-admin",
            password="test-password-123",
            is_staff=True,
        )
        self.client.force_login(admin)
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, ">Manage</span>")
        self.assertContains(response, f'href="{reverse("admin:index")}"')

    def test_dashboard_includes_installable_app_manifest_and_instructions(self):
        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'rel="manifest"')
        self.assertContains(response, "manifest.webmanifest")
        self.assertContains(response, "Install app")
        self.assertContains(response, "Add to Home Screen")

        manifest_path = settings.BASE_DIR / "static" / "ledger" / "manifest.webmanifest"
        manifest = json.loads(manifest_path.read_text())
        self.assertEqual(manifest["display"], "standalone")
        self.assertEqual(manifest["start_url"], "/")
        for icon in manifest["icons"]:
            self.assertTrue((settings.BASE_DIR / "static" / icon["src"].removeprefix("/static/")).is_file())

    def test_service_worker_is_public_scoped_to_app_and_does_not_cache_account_pages(self):
        self.client.logout()

        response = self.client.get(reverse("service_worker"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Service-Worker-Allowed"], "/")
        self.assertEqual(response["Cache-Control"], "no-cache")
        self.assertContains(response, 'event.request.mode !== "navigate"')
        self.assertContains(response, 'caches.match(OFFLINE_URL)')

    def test_donation_is_attributed_to_each_donor_kutumba_in_report(self):
        donation = Donation.objects.create(
            donor=self.donor,
            amount=Decimal("1250.00"),
            date=date(2027, 1, 1),
        )
        donation.kutumbas.add(self.kutumba_one, self.kutumba_two)
        response = self.client.get(reverse("reports"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Family A")
        self.assertContains(response, "Family B")
        self.assertContains(response, "₹1,250.00", html=False)

    def test_ledger_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_expense_entry_is_saved_with_recording_user(self):
        form_response = self.client.get(reverse("expense_create"))
        self.assertNotContains(form_response, "Kutumba")

        response = self.client.post(
            reverse("expense_create"),
            {
                "date": "2027-01-01",
                "amount": "325.50",
                "category": "Maintenance",
                "paid_to": "Local supplier",
                "payment_method": "upi",
                "reference": "UPI-123",
                "notes": "",
            },
        )
        self.assertRedirects(response, reverse("transactions"))
        expense = Expense.objects.get()
        self.assertEqual(expense.amount, Decimal("325.50"))
        self.assertEqual(expense.recorded_by, self.user)

    def test_donation_entry_captures_donors_kutumba_affiliations(self):
        response = self.client.post(
            reverse("donation_create"),
            {
                "donor": str(self.donor.pk),
                "date": "2027-01-01",
                "amount": "500",
                "payment_method": "cash",
                "reference": "",
                "notes": "",
            },
        )
        self.assertRedirects(response, reverse("transactions"))
        donation = Donation.objects.get()
        self.assertSetEqual(set(donation.kutumbas.all()), {self.kutumba_one, self.kutumba_two})

    def test_csv_export_contains_donor_and_kutumba_details(self):
        self.donor.name = "=Example Donor"
        self.donor.save()
        donation = Donation.objects.create(donor=self.donor, amount=Decimal("1250.00"), date=date(2027, 1, 1))
        donation.kutumbas.add(self.kutumba_one, self.kutumba_two)
        response = self.client.get(reverse("export_csv"))
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        self.assertContains(response, "'=Example Donor", html=False)
        self.assertContains(response, "Family A, Family B", html=False)

    def test_transactions_show_donor_and_kutumba_in_separate_columns(self):
        self.donor.name = "Nikhil"
        self.donor.save()
        donation = Donation.objects.create(donor=self.donor, amount=Decimal("200000.00"), date=date(2027, 1, 1))
        donation.kutumbas.add(self.kutumba_one, self.kutumba_two)
        Expense.objects.create(amount=Decimal("25.00"), category="Flowers", date=date(2027, 1, 1))

        response = self.client.get(reverse("transactions"))

        self.assertContains(response, "<th>Details</th>", html=False)
        self.assertContains(response, "<th>Kutumba / Paid from</th>", html=False)
        self.assertContains(response, "Nikhil")
        self.assertContains(response, "Family A, Family B")
        self.assertContains(response, "Suvarna Mulasthana")
        self.assertContains(response, "₹2,00,000.00")

    def test_expenses_are_reported_at_temple_account_level(self):
        Expense.objects.create(amount=Decimal("325.50"), category="Maintenance", date=date(2027, 1, 1))

        report = self.client.get(reverse("reports"))
        self.assertContains(report, "Temple account expenses")
        self.assertContains(report, "₹325.50")
        self.assertContains(report, "Donations by kutumba")
        self.assertNotContains(report, "Expenses by kutumba")

        export = self.client.get(reverse("export_csv"))
        self.assertContains(export, "Kutumba / Paid from", html=False)
        self.assertContains(export, "Suvarna Mulasthana", html=False)

    def test_only_staff_can_edit_or_delete_financial_records_or_edit_donors(self):
        donation = Donation.objects.create(donor=self.donor, amount=Decimal("125.00"), date=date(2027, 1, 1))
        expense = Expense.objects.create(amount=Decimal("25.00"), category="Flowers", date=date(2027, 1, 1))

        for url in (
            reverse("donor_edit", args=[self.donor.pk]),
            reverse("donation_edit", args=[donation.pk]),
            reverse("donation_delete", args=[donation.pk]),
            reverse("expense_edit", args=[expense.pk]),
            reverse("expense_delete", args=[expense.pk]),
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

        self.assertTrue(Donation.objects.filter(pk=donation.pk).exists())
        self.assertTrue(Expense.objects.filter(pk=expense.pk).exists())

    def test_staff_can_edit_donations_without_changing_kutumba_snapshot(self):
        admin = get_user_model().objects.create_user(
            username="accounts-admin",
            password="test-password-123",
            is_staff=True,
        )
        donation = Donation.objects.create(donor=self.donor, amount=Decimal("125.00"), date=date(2027, 1, 1))
        donation.kutumbas.add(self.kutumba_one, self.kutumba_two)
        self.donor.kutumbas.remove(self.kutumba_two)
        self.client.force_login(admin)

        response = self.client.post(
            reverse("donation_edit", args=[donation.pk]),
            {
                "donor": str(self.donor.pk),
                "date": "2027-01-02",
                "amount": "250.00",
                "payment_method": "upi",
                "reference": "UPI-456",
                "notes": "Corrected amount",
            },
        )

        self.assertRedirects(response, reverse("transactions"))
        donation.refresh_from_db()
        self.assertEqual(donation.amount, Decimal("250.00"))
        self.assertEqual(donation.date, date(2027, 1, 2))
        self.assertSetEqual(set(donation.kutumbas.all()), {self.kutumba_one, self.kutumba_two})

    def test_staff_can_edit_expenses(self):
        admin = get_user_model().objects.create_user(
            username="accounts-admin",
            password="test-password-123",
            is_staff=True,
        )
        expense = Expense.objects.create(amount=Decimal("25.00"), category="Flowers", date=date(2027, 1, 1))
        self.client.force_login(admin)

        response = self.client.post(
            reverse("expense_edit", args=[expense.pk]),
            {
                "date": "2027-01-02",
                "amount": "35.00",
                "category": "Maintenance",
                "paid_to": "Local supplier",
                "payment_method": "upi",
                "reference": "UPI-789",
                "notes": "",
            },
        )

        self.assertRedirects(response, reverse("transactions"))
        expense.refresh_from_db()
        self.assertEqual(expense.amount, Decimal("35.00"))
        self.assertEqual(expense.category, "Maintenance")

    def test_staff_only_actions_are_hidden_from_regular_users(self):
        donation = Donation.objects.create(donor=self.donor, amount=Decimal("125.00"), date=date(2027, 1, 1))
        response = self.client.get(reverse("transactions"))

        self.assertNotContains(response, reverse("donation_edit", args=[donation.pk]))
        self.assertNotContains(response, reverse("admin:index"))

        admin = get_user_model().objects.create_user(
            username="accounts-admin",
            password="test-password-123",
            is_staff=True,
        )
        self.client.force_login(admin)
        response = self.client.get(reverse("transactions"))
        self.assertContains(response, reverse("donation_edit", args=[donation.pk]))

    def test_staff_deletion_requires_confirmation_post(self):
        admin = get_user_model().objects.create_user(
            username="accounts-admin",
            password="test-password-123",
            is_staff=True,
        )
        expense = Expense.objects.create(amount=Decimal("25.00"), category="Flowers", date=date(2027, 1, 1))
        self.client.force_login(admin)

        confirm = self.client.get(reverse("expense_delete", args=[expense.pk]))
        self.assertEqual(confirm.status_code, 200)
        self.assertTrue(Expense.objects.filter(pk=expense.pk).exists())

        response = self.client.post(reverse("expense_delete", args=[expense.pk]))
        self.assertRedirects(response, reverse("transactions"))
        self.assertFalse(Expense.objects.filter(pk=expense.pk).exists())

    def test_excel_export_includes_chart_and_kutumba_details(self):
        donation = Donation.objects.create(donor=self.donor, amount=Decimal("200000.00"), date=date(2027, 1, 1))
        donation.kutumbas.add(self.kutumba_one, self.kutumba_two)
        Expense.objects.create(amount=Decimal("325.50"), category="Maintenance", date=date(2027, 1, 1))

        response = self.client.get(reverse("export_excel"))

        self.assertEqual(
            response["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        with ZipFile(BytesIO(response.content)) as workbook:
            self.assertIn("xl/charts/chart1.xml", workbook.namelist())
            workbook_xml = workbook.read("xl/workbook.xml").decode()
            shared_strings = workbook.read("xl/sharedStrings.xml").decode()
            self.assertIn("Kutumba Summary", workbook_xml)
            self.assertIn("Donors", workbook_xml)
            self.assertIn("Family A", shared_strings)
            self.assertIn("Test Donor", shared_strings)
            self.assertIn("Suvarna Mulasthana", shared_strings)
            self.assertIn("Paid from", shared_strings)

    def test_report_contains_printable_chart_and_pdf_action(self):
        donation = Donation.objects.create(donor=self.donor, amount=Decimal("200000.00"), date=date(2027, 1, 1))
        donation.kutumbas.add(self.kutumba_one, self.kutumba_two)

        response = self.client.get(reverse("reports"))

        self.assertContains(response, "Save as PDF")
        self.assertContains(response, "window.print()")
        self.assertContains(response, "Donation totals by kutumba")
        self.assertContains(response, "₹2,00,000.00")

    def test_inr_filter_uses_indian_digit_grouping(self):
        self.assertEqual(inr(Decimal("200000.00")), "₹2,00,000.00")

    def test_healthcheck_is_public(self):
        self.client.logout()
        response = self.client.get(reverse("healthcheck"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"ok")

    def test_bootstrap_admin_creates_a_superuser_and_is_idempotent(self):
        with patch.dict(
            os.environ,
            {
                "DJANGO_SUPERUSER_USERNAME": "first-admin",
                "DJANGO_SUPERUSER_PASSWORD": "a-strong-initial-password-123",
            },
        ):
            call_command("bootstrap_admin", verbosity=0)
            call_command("bootstrap_admin", verbosity=0)

        admin = get_user_model().objects.get(username="first-admin")
        self.assertTrue(admin.is_superuser)
        self.assertTrue(admin.check_password("a-strong-initial-password-123"))

    def test_bootstrap_admin_can_reset_an_existing_superuser_password(self):
        admin = get_user_model().objects.create_superuser(
            username="first-admin",
            email="",
            password="old-password-456",
        )
        with patch.dict(
            os.environ,
            {
                "DJANGO_SUPERUSER_USERNAME": "first-admin",
                "DJANGO_SUPERUSER_RESET_PASSWORD": "Brand-new-secure-phrase-492!",
            },
            clear=True,
        ):
            call_command("bootstrap_admin", verbosity=0)

        admin.refresh_from_db()
        self.assertTrue(admin.check_password("Brand-new-secure-phrase-492!"))

    def test_bootstrap_admin_refuses_password_reset_for_non_superuser(self):
        with patch.dict(
            os.environ,
            {
                "DJANGO_SUPERUSER_USERNAME": self.user.username,
                "DJANGO_SUPERUSER_RESET_PASSWORD": "Brand-new-secure-phrase-492!",
            },
            clear=True,
        ):
            with self.assertRaises(CommandError):
                call_command("bootstrap_admin", verbosity=0)

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("test-password-123"))
