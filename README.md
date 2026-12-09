# PharmaFlow — Integrated Pharmacy Management & Prescription System

A production-ready, web-based pharmacy management application for local medical
stores and retail pharmacies. It brings inventory and batch tracking, a
fast point-of-sale (POS), PDF invoicing, supplier procurement, role-based access
control (RBAC), financial reporting, digital prescription storage, an audit
trail, and an operational dashboard into one Django application.

---

## Project Status

**Status:** Complete — production-ready.

### Highlights

1. **Inventory & Batch Tracking**
   - Medicine catalog with generic names, manufacturers, prescription flags,
     categories, and reorder levels.
   - Batch-level expiry, procurement cost, and retail price tracking.
   - Live stock calculations: active valid stock, low-stock, out-of-stock.
   - Alerts hub for expired batches and batches expiring within 90 days.
   - Stock write-off (adjustments) with an audit trail.
   - Soft-delete / archive for medicines (history is preserved).

2. **Point of Sale (POS) & Billing**
   - Live POS with AJAX medicine search and batch selection.
   - Per-item GST rates (0/5/12/18/28%) plus bill-level discounting.
   - Change calculator, keyboard shortcuts (F2 = pay, F9 = clear), barcode
     scanner input, and duplicate-line merging.
   - Concurrency-safe atomic stock deduction with `select_for_update`.
   - Server-side price lock for cashiers (prevents client-side price tampering).
   - Rejects expired batches and archived medicines at sale time.
   - Failed submissions rehydrate the bill instead of losing data.
   - Unique invoice numbering (`INV-YYYYMMDD-XXXX`).

3. **Automated PDF Invoices (ReportLab)**
   - Branded PDF invoices with GSTIN, per-item GST, tax breakdown, and totals.
   - One-click download (`/sales/<id>/pdf/`) and print-ready detail page.

4. **Supplier & Procurement Management**
   - Supplier directory with contact details and GST numbers.
   - Multi-item purchase orders with automatic cost aggregation.
   - Atomic receive workflow that creates/updates batches and stock.
   - Soft-delete (deactivate) for suppliers; history is preserved.

5. **Financial & Operational Reporting**
   - Monthly aggregation of sales, revenue, COGS, gross profit, and tax.
   - Top-dispensed medicines and payment-method breakdowns.
   - Inventory valuation + expiry report with CSV export.
   - CLI: `python manage.py generate_monthly_report [--month YYYY-MM] [--all]`.

6. **Role-Based Access Control (RBAC)**
   - Groups: **Manager**, **Pharmacist**, **Cashier**.
   - View decorators and template filters for role-gated UI.
   - Role-aware dashboard and navigation.
   - Setup command: `python manage.py setup_roles [--create-demo-users]`.

7. **Digital Prescription Archiving**
   - Patient/doctor metadata and prescription date.
   - Protected image uploads, preview, and (in production) private object
     storage with short-lived signed URLs.

8. **Operational Dashboard & Alerts**
   - Role-aware KPI cards, 7-day revenue chart, quick actions.
   - Low-stock, out-of-stock, and expiry alerts.

9. **Audit Trail**
   - `AuditLog` records create/update/delete actions with actor and details.
   - Searchable, filterable audit log (Manager only).

10. **Production Readiness**
    - `manage.py check --deploy` passes with **0 issues**.
    - Environment-driven settings, WhiteNoise static serving, Gunicorn,
      PostgreSQL (Neon) support, and S3-compatible media storage.
    - Custom 403 / 404 / 500 pages, mobile-friendly sidebar, responsive tables.
    - 21 automated tests.

---

## Technology Stack

| Component | Technology |
|---|---|
| **Framework** | Python 3.13 / Django 6.1 |
| **Database** | PostgreSQL (Neon) in production; SQLite for local dev |
| **WSGI server** | Gunicorn |
| **Static files** | WhiteNoise (`CompressedStaticFilesStorage`) |
| **Media storage** | Backblaze B2 (private bucket + signed URLs, no card) via `django-storages` |
| **PDF engine** | ReportLab |
| **Frontend** | HTML5, CSS3, Bootstrap 5.3, Bootstrap Icons, Chart.js |
| **Scripting** | Vanilla JavaScript / AJAX |
| **Image processing** | Pillow |

---

## Architecture

```
PharmaFlow/
├── config/                    # Project configuration
│   ├── settings.py            # Env-driven settings, WhiteNoise, B2, Neon
│   ├── urls.py                # Root routing + /health/
│   ├── views.py               # health probe + 403 handler
│   └── wsgi.py                # WSGI entrypoint (Gunicorn)
├── dashboard/                 # Role-aware dashboard, settings, staff, audit
│   ├── permissions.py         # RBAC decorators/helpers
│   ├── audit.py               # log_action() helper
│   ├── context_processors.py  # Global pharmacy/nav context
│   ├── templatetags/          # has_role template filter
│   └── management/commands/
│       ├── setup_roles.py
│       └── ensure_superuser.py
├── inventory/                 # Medicines, categories, batches, alerts
│   └── management/commands/seed_data.py
├── sales/                     # POS, sales, PDF invoices, APIs
├── suppliers/                 # Suppliers, purchase orders, receiving
├── prescriptions/             # Prescription uploads and metadata
├── reports/                   # Monthly + inventory reports, CSV export
├── static/                    # Custom CSS
├── templates/                 # Bootstrap 5 templates (+ 403/404/500)
├── build.sh                   # Render build script
├── render.yaml                # Render Blueprint
├── manage.py
└── requirements.txt
```

---

## Local Development

### 1. Clone and enter the project
```bash
git clone https://github.com/sumitsb-10/PharmaFlow.git
cd PharmaFlow
```

### 2. Create a virtual environment
**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Migrate and seed
```bash
python manage.py migrate
python manage.py setup_roles --create-demo-users
python manage.py seed_data          # optional demo catalogue + sales
```

### 5. Run the tests
```bash
python manage.py test
```

### 6. Start the dev server
```bash
python manage.py runserver
```
Open `http://127.0.0.1:8000/`.

**Demo accounts** (created by `setup_roles --create-demo-users`):

| Role | Username | Password |
|---|---|---|
| Manager | `manager_demo` | `Manager@123` |
| Pharmacist | `pharmacist_demo` | `Pharmacist@123` |
| Cashier | `cashier_demo` | `Cashier@123` |

> Local development uses SQLite and local disk for media. No environment
> variables are required.

---

## Deployment (free tier: Render + Neon + Backblaze B2)

**No credit card required.** Render's free web service and Neon's free Postgres
need no card, and Backblaze B2 gives 10 GB free with a **private bucket that
needs no payment history**.

```
Browser
  │
  ▼
Render free web service  (Gunicorn + WhiteNoise)
  ├── Neon Postgres        (DATABASE_URL, permanent free tier)
  └── Backblaze B2         (private bucket, signed URLs for media)
```

### 1. Neon (PostgreSQL)
1. Create a project at <https://neon.com>.
2. Copy the **pooled** connection string and append `?sslmode=require`.
3. Use it as `DATABASE_URL`.

### 2. Backblaze B2 (private media bucket, no card)
1. Sign up at <https://www.backblaze.com/cloud-storage> — **no credit card**.
2. Create a bucket (e.g. `pharmaflow-media`) and keep it **private**.
   Private buckets require no payment history.
3. Create an **Application Key** with access to that bucket. Note the
   **key ID** (access key), **application key** (secret), and the bucket's
   **region** (e.g. `us-west-004`).
4. Set `AWS_S3_ENDPOINT_URL=https://s3.<region>.backblazeb2.com`.
5. Prescription images are served through short-lived signed URLs; the bucket
   is never public.

> The same configuration also works with Cloudflare R2 (`AWS_S3_REGION_NAME=auto`)
> or AWS S3 if you later add a card.

### 3. Render
1. Push this repository to GitHub.
2. In Render, choose **New → Blueprint** and connect the repo (uses
   `render.yaml`), or create a Web Service manually with:
   - **Build command:** `bash build.sh`
   - **Start command:**
     `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 120`
   - **Health check path:** `/health/`
3. Add the environment variables below in the Render dashboard.

`build.sh` runs: install dependencies → `collectstatic` → `migrate` →
`setup_roles` → `ensure_superuser` → optional `seed_data`.

### Environment Variables

| Variable | Required | Description |
|---|---|---|
| `DJANGO_DEBUG` | yes | `False` in production |
| `DJANGO_SECRET_KEY` | yes | Long random secret (`render.yaml` can generate it) |
| `DJANGO_ALLOWED_HOSTS` | recommended | Comma-separated hosts; `.onrender.com` is auto-allowed |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | recommended | e.g. `https://your-app.onrender.com` |
| `DATABASE_URL` | yes | Neon connection string (include `?sslmode=require`) |
| `DB_CONN_MAX_AGE` | no | Persistent DB connection age in seconds (default `0`) |
| `AWS_STORAGE_BUCKET_NAME` | yes | B2 bucket name (enables object storage) |
| `AWS_S3_ENDPOINT_URL` | yes | `https://s3.<region>.backblazeb2.com` |
| `AWS_ACCESS_KEY_ID` | yes | B2 application key ID |
| `AWS_SECRET_ACCESS_KEY` | yes | B2 application key |
| `AWS_S3_REGION_NAME` | yes | B2 bucket region, e.g. `us-west-004` (`auto` for R2) |
| `AWS_QUERYSTRING_EXPIRE` | no | Signed-URL lifetime in seconds (default `3600`) |
| `DJANGO_SUPERUSER_USERNAME` | yes | Superuser to create on deploy |
| `DJANGO_SUPERUSER_EMAIL` | no | Superuser email |
| `DJANGO_SUPERUSER_PASSWORD` | yes | Superuser password |
| `SEED_DEMO_DATA` | no | `true` to load demo catalogue/users on deploy |
| `DJANGO_SECURE_SSL_REDIRECT` | no | Defaults to `True` in production |
| `DJANGO_SESSION_COOKIE_SECURE` | no | Defaults to `True` in production |
| `DJANGO_CSRF_COOKIE_SECURE` | no | Defaults to `True` in production |
| `DJANGO_HSTS_SECONDS` | no | Defaults to `31536000` (1 year) |
| `DJANGO_LOG_LEVEL` | no | Defaults to `INFO` |

### 4. Verify
- `https://<your-app>.onrender.com/health/` → `{"status": "ok"}`
- Log in, create a sale, download a PDF, upload a prescription, and confirm the
  image opens through a signed B2 URL.

### 5. Troubleshooting media uploads
Log in as a Manager (or any staff user) and open
`https://<your-app>.onrender.com/health/storage/`. It round-trips a tiny probe
object through the configured storage and returns JSON:

```json
{"ok": true, "configured_s3": true, "backend": "DefaultStorage",
 "bucket": "pharmaflow-media", "endpoint_host": "s3.us-west-004.backblazeb2.com",
 "region": "us-west-004", "stage": "done", "signed_url": true}
```

On failure it reports `stage`, `error_type`, `error_code` and the provider
message — e.g. `SignatureDoesNotMatch`, `AccessDenied`, `NoSuchBucket`, or
`EndpointConnectionError`. Secrets are never returned. Common fixes:

| Error | Fix |
|---|---|
| `AccessDenied` | Application key needs `readFiles`, `writeFiles`, `listFiles` |
| `SignatureDoesNotMatch` | Key secret wrong, or `AWS_S3_REGION_NAME` ≠ endpoint region |
| `NoSuchBucket` | Bucket name typo, or key scoped to another bucket |
| `EndpointConnectionError` | `AWS_S3_ENDPOINT_URL` wrong (no trailing slash) |

Storage environment values are trimmed of surrounding whitespace and quotes at
startup, so a stray newline pasted into `AWS_ACCESS_KEY_ID` cannot break SigV4
signing.

> **Free-tier notes:** Render free services sleep after 15 minutes of
> inactivity (~1 minute cold start) and have 512 MB RAM. Neon free databases
> scale to zero after 5 minutes and resume in under a second.

---

## Management Commands

```bash
# Create/refresh RBAC groups (add --create-demo-users for demo accounts)
python manage.py setup_roles [--create-demo-users]

# Create the production superuser from DJANGO_SUPERUSER_* env vars
python manage.py ensure_superuser

# Seed realistic demo data
python manage.py seed_data

# Generate monthly financial reports
python manage.py generate_monthly_report [--month YYYY-MM] [--all]

# Production security audit
python manage.py check --deploy

# Test suite
python manage.py test
```

---

## Security Notes

- All secrets come from environment variables; nothing sensitive is committed.
- `db.sqlite3`, `media/`, `staticfiles/`, and `__pycache__/` are git-ignored.
- Production enables secure cookies, HTTPS redirect (health probe exempt),
  HSTS, and CSRF trusted origins.
- Prescription images live in a private bucket and are only reachable through
  expiring signed URLs.
- `SEED_DEMO_DATA` creates well-known demo passwords — leave it `false` for any
  public deployment, or change the passwords immediately.

---

## License

Proprietary — PharmaFlow Integrated Pharmacy System. All rights reserved.
