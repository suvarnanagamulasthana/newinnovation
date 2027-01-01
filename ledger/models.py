from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Kutumba(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "kutumba"

    def __str__(self):
        return self.name


class Donor(models.Model):
    name = models.CharField(max_length=160)
    phone = models.CharField(max_length=32, blank=True)
    kutumbas = models.ManyToManyField(Kutumba, related_name="donors")
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Donation(models.Model):
    PAYMENT_METHODS = [
        ("cash", "Cash"),
        ("upi", "UPI"),
        ("bank", "Bank transfer"),
        ("card", "Card"),
        ("other", "Other"),
    ]

    donor = models.ForeignKey(Donor, on_delete=models.PROTECT, related_name="donations")
    kutumbas = models.ManyToManyField(Kutumba, related_name="donations")
    date = models.DateField(default=timezone.localdate, db_index=True)
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
    )
    payment_method = models.CharField(max_length=12, choices=PAYMENT_METHODS, default="cash")
    reference = models.CharField(max_length=100, blank=True, help_text="Receipt or payment reference, if any.")
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_donations",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-created_at"]

    def __str__(self):
        return f"Donation from {self.donor} on {self.date}"


class Expense(models.Model):
    PAYMENT_METHODS = Donation.PAYMENT_METHODS

    date = models.DateField(default=timezone.localdate, db_index=True)
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
    )
    category = models.CharField(max_length=100)
    paid_to = models.CharField(max_length=160, blank=True)
    kutumba = models.ForeignKey(
        Kutumba,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="expenses",
        help_text="Optional; leave blank for a general temple expense.",
    )
    payment_method = models.CharField(max_length=12, choices=PAYMENT_METHODS, default="cash")
    reference = models.CharField(max_length=100, blank=True, help_text="Bill or payment reference, if any.")
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_expenses",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-created_at"]

    def __str__(self):
        return f"{self.category} expense on {self.date}"
