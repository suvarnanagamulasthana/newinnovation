import csv
from datetime import date
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import DonationForm, DonorForm, ExpenseForm
from .models import Donation, Donor, Expense, Kutumba


def _date_range(request):
    start_text = request.GET.get("start", "")
    end_text = request.GET.get("end", "")
    try:
        start = date.fromisoformat(start_text) if start_text else None
        end = date.fromisoformat(end_text) if end_text else None
    except ValueError:
        start, end = None, None
        messages.error(request, "Enter valid start and end dates.")
    if start and end and start > end:
        start, end = end, start
    return start, end


def _apply_date_range(queryset, start, end):
    if start:
        queryset = queryset.filter(date__gte=start)
    if end:
        queryset = queryset.filter(date__lte=end)
    return queryset


def _total(queryset):
    return queryset.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")


def _csv_cell(value):
    value = str(value or "")
    if value.lstrip().startswith(("=", "+", "-", "@")):
        return f"'{value}"
    return value


@login_required
def dashboard(request):
    today = timezone.localdate()
    month_start = today.replace(day=1)
    month_donations = Donation.objects.filter(date__gte=month_start, date__lte=today)
    month_expenses = Expense.objects.filter(date__gte=month_start, date__lte=today)
    donation_total = _total(month_donations)
    expense_total = _total(month_expenses)
    recent_donations = list(Donation.objects.select_related("donor").prefetch_related("kutumbas")[:8])
    recent_expenses = list(Expense.objects.select_related("kutumba")[:8])
    recent = sorted(
        [*recent_donations, *recent_expenses],
        key=lambda item: (item.date, item.created_at),
        reverse=True,
    )[:8]
    return render(
        request,
        "ledger/dashboard.html",
        {
            "month_donations": donation_total,
            "month_expenses": expense_total,
            "month_balance": donation_total - expense_total,
            "donor_count": Donor.objects.count(),
            "recent": recent,
        },
    )


@login_required
def donors(request):
    search = request.GET.get("q", "").strip()
    donor_list = Donor.objects.prefetch_related("kutumbas").order_by("name")
    if search:
        donor_list = donor_list.filter(name__icontains=search)
    return render(request, "ledger/donors.html", {"donors": donor_list, "search": search})


@login_required
def donor_create(request):
    form = DonorForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        donor = form.save()
        messages.success(request, f"Donor {donor.name} was added.")
        return redirect("donors")
    return render(request, "ledger/donor_form.html", {"form": form, "title": "Add donor"})


@login_required
def donor_edit(request, pk):
    donor = get_object_or_404(Donor, pk=pk)
    form = DonorForm(request.POST or None, instance=donor)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Donor {donor.name} was updated.")
        return redirect("donors")
    return render(request, "ledger/donor_form.html", {"form": form, "title": "Edit donor"})


@login_required
def donation_create(request):
    form = DonationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        donation = form.save(commit=False)
        donation.recorded_by = request.user
        donation.save()
        donation.kutumbas.set(donation.donor.kutumbas.all())
        messages.success(request, "Donation recorded.")
        return redirect("transactions")
    return render(request, "ledger/entry_form.html", {"form": form, "title": "Record donation"})


@login_required
def expense_create(request):
    form = ExpenseForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        expense = form.save(commit=False)
        expense.recorded_by = request.user
        expense.save()
        messages.success(request, "Expense recorded.")
        return redirect("transactions")
    return render(request, "ledger/entry_form.html", {"form": form, "title": "Record expense"})


@login_required
def transactions(request):
    start, end = _date_range(request)
    donations = _apply_date_range(
        Donation.objects.select_related("donor", "recorded_by").prefetch_related("kutumbas"),
        start,
        end,
    )
    expenses = _apply_date_range(
        Expense.objects.select_related("kutumba", "recorded_by"),
        start,
        end,
    )
    kind = request.GET.get("type", "")
    records = []
    if kind != "expense":
        records.extend(donations)
    if kind != "donation":
        records.extend(expenses)
    records.sort(key=lambda item: (item.date, item.created_at), reverse=True)
    return render(
        request,
        "ledger/transactions.html",
        {"records": records, "start": start, "end": end, "kind": kind},
    )


@login_required
def reports(request):
    start, end = _date_range(request)
    donations = _apply_date_range(Donation.objects.select_related("donor"), start, end)
    expenses = _apply_date_range(Expense.objects.select_related("kutumba"), start, end)
    donation_total = _total(donations)
    expense_total = _total(expenses)
    kutumba_rows = []
    for kutumba in Kutumba.objects.all():
        kutumba_donations = _apply_date_range(
            Donation.objects.filter(kutumbas=kutumba),
            start,
            end,
        )
        kutumba_expenses = _apply_date_range(Expense.objects.filter(kutumba=kutumba), start, end)
        kutumba_donation_total = _total(kutumba_donations)
        kutumba_expense_total = _total(kutumba_expenses)
        kutumba_rows.append(
            {
                "kutumba": kutumba,
                "donations": kutumba_donation_total,
                "expenses": kutumba_expense_total,
                "net": kutumba_donation_total - kutumba_expense_total,
            }
        )
    return render(
        request,
        "ledger/reports.html",
        {
            "start": start,
            "end": end,
            "donation_total": donation_total,
            "expense_total": expense_total,
            "balance": donation_total - expense_total,
            "kutumba_rows": kutumba_rows,
            "general_expenses": _total(_apply_date_range(Expense.objects.filter(kutumba__isnull=True), start, end)),
        },
    )


@login_required
def export_csv(request):
    start, end = _date_range(request)
    donations = _apply_date_range(
        Donation.objects.select_related("donor", "recorded_by").prefetch_related("kutumbas"),
        start,
        end,
    )
    expenses = _apply_date_range(
        Expense.objects.select_related("kutumba", "recorded_by"),
        start,
        end,
    )

    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="suvarna-account-transactions.csv"'
    writer = csv.writer(response)
    writer.writerow(["Type", "Date", "Amount (INR)", "Donor / Category", "Kutumba", "Paid to", "Method", "Reference", "Notes", "Recorded by"])
    for donation in donations:
        writer.writerow(
            [
                _csv_cell(value)
                for value in [
                    "Donation",
                    donation.date,
                    donation.amount,
                    donation.donor.name,
                    ", ".join(kutumba.name for kutumba in donation.kutumbas.all()),
                    "",
                    donation.get_payment_method_display(),
                    donation.reference,
                    donation.notes,
                    donation.recorded_by or "",
                ]
            ]
        )
    for expense in expenses:
        writer.writerow(
            [
                _csv_cell(value)
                for value in [
                    "Expense",
                    expense.date,
                    expense.amount,
                    expense.category,
                    expense.kutumba.name if expense.kutumba else "",
                    expense.paid_to,
                    expense.get_payment_method_display(),
                    expense.reference,
                    expense.notes,
                    expense.recorded_by or "",
                ]
            ]
        )
    return response
