from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.healthcheck, name="healthcheck"),
    path("", views.dashboard, name="dashboard"),
    path("donors/", views.donors, name="donors"),
    path("donors/new/", views.donor_create, name="donor_create"),
    path("donors/<int:pk>/edit/", views.donor_edit, name="donor_edit"),
    path("donations/new/", views.donation_create, name="donation_create"),
    path("donations/<int:pk>/edit/", views.donation_edit, name="donation_edit"),
    path("donations/<int:pk>/delete/", views.donation_delete, name="donation_delete"),
    path("expenses/new/", views.expense_create, name="expense_create"),
    path("expenses/<int:pk>/edit/", views.expense_edit, name="expense_edit"),
    path("expenses/<int:pk>/delete/", views.expense_delete, name="expense_delete"),
    path("transactions/", views.transactions, name="transactions"),
    path("reports/", views.reports, name="reports"),
    path("reports/export.csv", views.export_csv, name="export_csv"),
    path("reports/export.xlsx", views.export_excel, name="export_excel"),
]
