import csv
from datetime import date
from decimal import Decimal
from functools import wraps
from io import BytesIO

import xlsxwriter
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import DonationForm, DonorForm, ExpenseForm
from .models import Donation, Donor, Expense, Kutumba


def _staff_required(view_func):
    @wraps(view_func)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_staff:
            raise PermissionDenied
        return view_func(request, *args, **kwargs)

    return wrapped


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


def _report_data(request):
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
                "name": kutumba.name,
                "donations": kutumba_donation_total,
                "expenses": kutumba_expense_total,
                "net": kutumba_donation_total - kutumba_expense_total,
            }
        )
    general_expenses = _total(_apply_date_range(Expense.objects.filter(kutumba__isnull=True), start, end))
    chart_rows = [
        *kutumba_rows,
        {
            "name": "General (not assigned)",
            "donations": Decimal("0.00"),
            "expenses": general_expenses,
            "net": -general_expenses,
        },
    ]
    max_chart_value = max(
        (max(row["donations"], row["expenses"]) for row in chart_rows),
        default=Decimal("0.00"),
    )
    for row in chart_rows:
        row["donation_width"] = (
            float(row["donations"] * 100 / max_chart_value) if max_chart_value else 0
        )
        row["expense_width"] = (
            float(row["expenses"] * 100 / max_chart_value) if max_chart_value else 0
        )
    return {
        "start": start,
        "end": end,
        "donations": donations,
        "expenses": expenses,
        "donation_total": donation_total,
        "expense_total": expense_total,
        "balance": donation_total - expense_total,
        "kutumba_rows": kutumba_rows,
        "chart_rows": chart_rows,
        "general_expenses": general_expenses,
    }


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
@_staff_required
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
    return render(
        request,
        "ledger/entry_form.html",
        {"form": form, "title": "Record donation", "submit_label": "Record donation"},
    )


@login_required
@_staff_required
def donation_edit(request, pk):
    donation = get_object_or_404(Donation, pk=pk)
    original_donor_id = donation.donor_id
    form = DonationForm(request.POST or None, instance=donation)
    if request.method == "POST" and form.is_valid():
        donation = form.save()
        if donation.donor_id != original_donor_id:
            donation.kutumbas.set(donation.donor.kutumbas.all())
        messages.success(request, "Donation updated.")
        return redirect("transactions")
    return render(
        request,
        "ledger/entry_form.html",
        {"form": form, "title": "Edit donation", "submit_label": "Save changes"},
    )


@login_required
def expense_create(request):
    form = ExpenseForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        expense = form.save(commit=False)
        expense.recorded_by = request.user
        expense.save()
        messages.success(request, "Expense recorded.")
        return redirect("transactions")
    return render(
        request,
        "ledger/entry_form.html",
        {"form": form, "title": "Record expense", "submit_label": "Record expense"},
    )


@login_required
@_staff_required
def expense_edit(request, pk):
    expense = get_object_or_404(Expense, pk=pk)
    form = ExpenseForm(request.POST or None, instance=expense)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Expense updated.")
        return redirect("transactions")
    return render(
        request,
        "ledger/entry_form.html",
        {"form": form, "title": "Edit expense", "submit_label": "Save changes"},
    )


def _delete_transaction(request, transaction, title):
    if request.method == "POST":
        transaction.delete()
        messages.success(request, f"{title} deleted.")
        return redirect("transactions")
    return render(
        request,
        "ledger/delete_confirmation.html",
        {"title": title, "transaction": transaction},
    )


@login_required
@_staff_required
def donation_delete(request, pk):
    donation = get_object_or_404(Donation.objects.select_related("donor"), pk=pk)
    return _delete_transaction(request, donation, f"Donation from {donation.donor.name}")


@login_required
@_staff_required
def expense_delete(request, pk):
    expense = get_object_or_404(Expense, pk=pk)
    return _delete_transaction(request, expense, f"{expense.category} expense")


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
    return render(request, "ledger/reports.html", _report_data(request))


@login_required
def export_excel(request):
    data = _report_data(request)
    output = BytesIO()
    workbook = xlsxwriter.Workbook(
        output,
        {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False},
    )
    header_format = workbook.add_format(
        {"bold": True, "font_color": "#FFFFFF", "bg_color": "#245C3B", "border": 0}
    )
    money_format = workbook.add_format({"num_format": '₹#,##,##0.00'})
    date_format = workbook.add_format({"num_format": "dd mmm yyyy"})
    total_format = workbook.add_format({"bold": True, "top": 1, "num_format": '₹#,##,##0.00'})
    note_format = workbook.add_format({"text_wrap": True, "font_color": "#68766D"})

    summary = workbook.add_worksheet("Kutumba Summary")
    summary_headers = ["Kutumba", "Donations (INR)", "Expenses (INR)", "Net (INR)"]
    summary.write_row(0, 0, summary_headers, header_format)
    summary_rows = data["chart_rows"]
    for row_number, row in enumerate(summary_rows, start=1):
        summary.write_string(row_number, 0, row["name"])
        summary.write_number(row_number, 1, float(row["donations"]), money_format)
        summary.write_number(row_number, 2, float(row["expenses"]), money_format)
        summary.write_number(row_number, 3, float(row["net"]), money_format)
    totals_row = len(summary_rows) + 2
    summary.write_string(totals_row, 0, "Overall totals", total_format)
    summary.write_number(totals_row, 1, float(data["donation_total"]), total_format)
    summary.write_number(totals_row, 2, float(data["expense_total"]), total_format)
    summary.write_number(totals_row, 3, float(data["balance"]), total_format)
    period = "All dates"
    if data["start"] or data["end"]:
        period = f"{data['start'] or 'Beginning'} to {data['end'] or 'Today'}"
    summary.merge_range(totals_row + 2, 0, totals_row + 2, 3, f"Report period: {period}", note_format)
    summary.merge_range(
        totals_row + 3,
        0,
        totals_row + 3,
        3,
        "A donation is counted in full for each kutumba linked to its donor; kutumba totals may exceed overall donations.",
        note_format,
    )
    summary.set_column("A:A", 27)
    summary.set_column("B:D", 19)
    summary.freeze_panes(1, 0)
    summary.autofilter(0, 0, len(summary_rows), len(summary_headers) - 1)

    chart = workbook.add_chart({"type": "column"})
    last_summary_row = len(summary_rows)
    for column, color in ((1, "#3D8051"), (2, "#C47A57")):
        chart.add_series(
            {
                "name": ["Kutumba Summary", 0, column],
                "categories": ["Kutumba Summary", 1, 0, last_summary_row, 0],
                "values": ["Kutumba Summary", 1, column, last_summary_row, column],
                "fill": {"color": color},
                "border": {"none": True},
            }
        )
    chart.set_title({"name": "Donations and expenses by kutumba"})
    chart.set_y_axis({"num_format": '₹#,##,##0'})
    chart.set_legend({"position": "bottom"})
    chart.set_size({"width": 720, "height": 400})
    summary.insert_chart("F2", chart)

    donor_sheet = workbook.add_worksheet("Donors")
    donor_headers = ["Name", "Phone", "Kutumba", "Notes"]
    donor_sheet.write_row(0, 0, donor_headers, header_format)
    for row_number, donor in enumerate(
        Donor.objects.prefetch_related("kutumbas").order_by("name"),
        start=1,
    ):
        donor_sheet.write_string(row_number, 0, donor.name)
        donor_sheet.write_string(row_number, 1, donor.phone or "")
        donor_sheet.write_string(
            row_number,
            2,
            ", ".join(kutumba.name for kutumba in donor.kutumbas.all()),
        )
        donor_sheet.write_string(row_number, 3, donor.notes or "")
    donor_sheet.set_column("A:A", 28)
    donor_sheet.set_column("B:B", 18)
    donor_sheet.set_column("C:C", 30)
    donor_sheet.set_column("D:D", 45)
    donor_sheet.freeze_panes(1, 0)
    if donor_sheet.dim_rowmax:
        donor_sheet.autofilter(0, 0, donor_sheet.dim_rowmax, len(donor_headers) - 1)

    donation_sheet = workbook.add_worksheet("Donations")
    donation_headers = ["Date", "Donor", "Kutumba", "Amount (INR)", "Payment method", "Reference", "Notes"]
    donation_sheet.write_row(0, 0, donation_headers, header_format)
    for row_number, donation in enumerate(data["donations"], start=1):
        donation_sheet.write_datetime(row_number, 0, donation.date, date_format)
        donation_sheet.write_string(row_number, 1, donation.donor.name)
        donation_sheet.write_string(
            row_number,
            2,
            ", ".join(kutumba.name for kutumba in donation.kutumbas.all()),
        )
        donation_sheet.write_number(row_number, 3, float(donation.amount), money_format)
        donation_sheet.write_string(row_number, 4, donation.get_payment_method_display())
        donation_sheet.write_string(row_number, 5, donation.reference or "")
        donation_sheet.write_string(row_number, 6, donation.notes or "")
    donation_sheet.set_column("A:A", 16)
    donation_sheet.set_column("B:C", 26)
    donation_sheet.set_column("D:D", 18)
    donation_sheet.set_column("E:F", 19)
    donation_sheet.set_column("G:G", 40)
    donation_sheet.freeze_panes(1, 0)
    if data["donations"].count():
        donation_sheet.autofilter(0, 0, data["donations"].count(), len(donation_headers) - 1)

    expense_sheet = workbook.add_worksheet("Expenses")
    expense_headers = ["Date", "Category", "Kutumba", "Paid to", "Amount (INR)", "Payment method", "Reference", "Notes"]
    expense_sheet.write_row(0, 0, expense_headers, header_format)
    for row_number, expense in enumerate(data["expenses"], start=1):
        expense_sheet.write_datetime(row_number, 0, expense.date, date_format)
        expense_sheet.write_string(row_number, 1, expense.category)
        expense_sheet.write_string(row_number, 2, expense.kutumba.name if expense.kutumba else "General")
        expense_sheet.write_string(row_number, 3, expense.paid_to or "")
        expense_sheet.write_number(row_number, 4, float(expense.amount), money_format)
        expense_sheet.write_string(row_number, 5, expense.get_payment_method_display())
        expense_sheet.write_string(row_number, 6, expense.reference or "")
        expense_sheet.write_string(row_number, 7, expense.notes or "")
    expense_sheet.set_column("A:A", 16)
    expense_sheet.set_column("B:D", 24)
    expense_sheet.set_column("E:E", 18)
    expense_sheet.set_column("F:G", 19)
    expense_sheet.set_column("H:H", 40)
    expense_sheet.freeze_panes(1, 0)
    if data["expenses"].count():
        expense_sheet.autofilter(0, 0, data["expenses"].count(), len(expense_headers) - 1)

    workbook.close()
    response = HttpResponse(
        output.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = 'attachment; filename="suvarna-kutumba-report.xlsx"'
    return response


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


def healthcheck(request):
    return HttpResponse("ok", content_type="text/plain")
