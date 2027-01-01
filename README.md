# Suvarna Mulasthana Accounts

A sign-in-protected web app for maintaining temple donations, donor details, kutumba affiliations, and expenses.

## Features

- Record donations against a donor, including amount, date, payment method, and receipt/payment reference.
- Save donor names, optional phone numbers, notes, and one or more kutumba affiliations.
- Record expenses with category, optional payee, and payment details against the Suvarna Mulasthana account.
- Review date-filtered transactions and donation/expense summaries.
- Let authorized staff correct or remove entries, with confirmation before a deletion.
- Export the kutumba summary, embedded chart, donations, and expenses to Excel.
- Print or save the report as a PDF from the browser; export transaction records as CSV.
- Manage authorized user accounts and the 18 kutumba names through Django admin.
- Install the secure web app on Android or iPhone from its browser.

The initial kutumba labels are `Kutumba 01` through `Kutumba 18`; update them to the correct names through **Manage → Kutumba**. Kutumba affiliations are used for donors and donation receipts only. All expenses are temple-account payments and are not assigned to a kutumba. Each donation saves a snapshot of the donor's current kutumba affiliations. For donors linked to more than one kutumba, a donation is counted in full under each linked kutumba report, so kutumba totals may exceed overall donation totals.

All signed-in users can record donations and expenses. Staff accounts can edit or delete financial entries and edit donor records; restrict staff access to trusted account administrators.

### Install on a phone

Open the deployed HTTPS site on your phone and sign in. On Android, use the app's **Install app** button or Chrome's menu and choose **Install app** / **Add to Home screen**. On iPhone, open the site in Safari, tap **Share**, then **Add to Home Screen**. This installs a home-screen version of the website; internet is required to access account data, which is not stored for offline use. It is not a Play Store listing or downloadable APK.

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

## Free online hosting

The repository includes a Render Blueprint for the app. It expects a separate PostgreSQL database URL, for example from a free Neon project. The app can cost zero while both providers' free plans are available and within their limits; plans and retention rules change, so confirm them before entering real donor or account records. Free web services may pause when idle. Keep a regular Excel export and a separate database backup; an Excel export is useful for records but is not a full database restore.

1. Create your own accounts at [Neon](https://neon.tech) and [Render](https://render.com). In Neon, create a free PostgreSQL project and copy its connection URL. Do not post or send this URL or your passwords.
2. In Render, choose **New → Blueprint**, connect this GitHub repository, and select `main`.
3. When asked for environment values, enter the database URL, an administrator username, and a strong temporary administrator password. Render generates the Django secret automatically.
4. Before confirming, check that Render and Neon both show a free plan. If either asks you to choose a paid plan, stop; no paid service is required by this repository.
5. After the deployment succeeds, open the `.onrender.com` address shown by Render and sign in with that administrator account. Use **Manage** to create accounts for trusted account keepers.
6. Remove `DJANGO_SUPERUSER_PASSWORD` from the Render environment settings after the first successful startup. The administrator account remains in the database.
7. Download the Excel report regularly using **Reports → Export Excel**. For restoring the app after a problem, also use the database provider's backup/export feature and test that it can be restored.

The app switches from local SQLite to PostgreSQL when `DATABASE_URL` is set. HTTPS and secure cookies are enabled when debug mode is off. Free plans may sleep, have usage limits, or change their terms; this setup is intended to keep costs at zero, not to provide a service-level guarantee.

### Reset a forgotten administrator password on Render

If the Render plan does not provide Shell access, open the web service's **Environment** settings and add `DJANGO_SUPERUSER_RESET_PASSWORD` with the new password. Keep the existing `DJANGO_SUPERUSER_USERNAME` value, save the change, and wait for the redeploy to finish. Then remove `DJANGO_SUPERUSER_RESET_PASSWORD` and save again. The reset setting changes the password whenever the service starts, so remove it as soon as the redeploy succeeds. The password must pass Django's password-strength checks.
