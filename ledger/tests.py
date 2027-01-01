from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Donation, Donor, Expense, Kutumba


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
        self.assertContains(response, "₹1250.00", html=False)

    def test_ledger_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_expense_entry_is_saved_with_recording_user(self):
        response = self.client.post(
            reverse("expense_create"),
            {
                "date": "2027-01-01",
                "amount": "325.50",
                "category": "Maintenance",
                "paid_to": "Local supplier",
                "kutumba": str(self.kutumba_one.pk),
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
