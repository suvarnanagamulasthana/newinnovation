from django import forms

from .models import Donation, Donor, Expense


class DateInput(forms.DateInput):
    input_type = "date"


class DonorForm(forms.ModelForm):
    class Meta:
        model = Donor
        fields = ["name", "phone", "kutumbas", "notes"]
        widgets = {
            "kutumbas": forms.CheckboxSelectMultiple,
            "notes": forms.Textarea(attrs={"rows": 3}),
        }


class DonationForm(forms.ModelForm):
    class Meta:
        model = Donation
        fields = ["donor", "date", "amount", "payment_method", "reference", "notes"]
        widgets = {
            "date": DateInput(),
            "amount": forms.NumberInput(attrs={"min": "0.01", "step": "0.01"}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }


class ExpenseForm(forms.ModelForm):
    class Meta:
        model = Expense
        fields = ["date", "amount", "category", "paid_to", "kutumba", "payment_method", "reference", "notes"]
        widgets = {
            "date": DateInput(),
            "amount": forms.NumberInput(attrs={"min": "0.01", "step": "0.01"}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }
