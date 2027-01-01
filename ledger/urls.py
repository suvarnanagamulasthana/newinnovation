from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.healthcheck, name="healthcheck"),
    path("", views.dashboard, name="dashboard"),
    path("donors/", views.donors, name="donors"),
    path("donors/new/", views.donor_create, name="donor_create"),
    path("donors/<int:pk>/edit/", views.donor_edit, name="donor_edit"),
    path("donations/new/", views.donation_create, name="donation_create"),
    path("expenses/new/", views.expense_create, name="expense_create"),
    path("transactions/", views.transactions, name="transactions"),
    path("reports/", views.reports, name="reports"),
    path("reports/export.csv", views.export_csv, name="export_csv"),
    path("reports/export.xlsx", views.export_excel, name="export_excel"),
]
