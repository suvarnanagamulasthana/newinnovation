# Suvarna Mulasthana Accounts

A sign-in-protected web app for maintaining temple donations, donor details, kutumba affiliations, and expenses.

## Features

- Record donations against a donor, including amount, date, payment method, and receipt/payment reference.
- Save donor names, optional phone numbers, notes, and one or more kutumba affiliations.
- Record expenses with category, optional payee, optional kutumba, and payment details.
- Review date-filtered transactions and donation/expense summaries.
- Export the kutumba summary, embedded chart, donations, and expenses to Excel.
- Print or save the report as a PDF from the browser; export transaction records as CSV.
- Manage authorized user accounts and the 18 kutumba names through Django admin.

The initial kutumba labels are `Kutumba 01` through `Kutumba 18`; update them to the correct names through **Manage → Kutumba**. Each donation saves a snapshot of the donor's current kutumba affiliations. For donors linked to more than one kutumba, a donation is counted in full under each linked kutumba report, so kutumba totals may exceed overall donation totals.

## Run locally

Requires Python 3.10 or later.

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export DJANGO_DEBUG=true
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open `http://127.0.0.1:8000`. Sign in with the superuser, then use **Manage** to create staff accounts for other authorized users. Keep access limited to trusted account keepers.

## Hosting and data protection

The app uses a central SQLite database by default. For a small single-server deployment, keep `db.sqlite3` on persistent storage and arrange regular encrypted backups. Do not commit the database or real donor/accounting data.

For production, set `DJANGO_DEBUG=false`, `DJANGO_SECRET_KEY` to a long random secret (at least 50 characters), and `DJANGO_ALLOWED_HOSTS` to the app's hostname(s). Serve only over HTTPS. HTTPS redirect, HSTS, and secure-cookie settings activate when debug mode is off. Back up the database before upgrades and test restoring backups. Choose a managed database and deployment platform before production use; the current SQLite configuration is intended for a single application host.
