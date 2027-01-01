from django.contrib import admin

from .models import Donation, Donor, Expense, Kutumba


@admin.register(Kutumba)
class KutumbaAdmin(admin.ModelAdmin):
    search_fields = ["name"]


@admin.register(Donor)
class DonorAdmin(admin.ModelAdmin):
    list_display = ["name", "phone"]
    list_filter = ["kutumbas"]
    search_fields = ["name", "phone"]
    filter_horizontal = ["kutumbas"]


@admin.register(Donation)
class DonationAdmin(admin.ModelAdmin):
    list_display = ["date", "donor", "amount", "payment_method", "recorded_by"]
    list_filter = ["date", "payment_method"]
    search_fields = ["donor__name", "reference"]
    date_hierarchy = "date"
    filter_horizontal = ["kutumbas"]


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ["date", "category", "amount", "paid_to", "kutumba", "recorded_by"]
    list_filter = ["date", "category", "kutumba", "payment_method"]
    search_fields = ["category", "paid_to", "reference"]
    date_hierarchy = "date"
