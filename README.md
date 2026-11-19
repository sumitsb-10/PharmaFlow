# Integrated Pharmacy Management and Prescription System (PharmaFlow)

A web-based pharmacy management application designed to streamline the daily operations of local medical stores and retail pharmacies by integrating inventory management, point-of-sale (POS) billing, PDF invoice generation, supplier purchase records, role-based access control (RBAC), monthly financial reporting, and digital prescription storage.

## Project Status

**Status:** 90%+ Complete — Production-Ready Enterprise Core

### Key Implemented Modules & Capabilities:
1. **Inventory & Batch Tracking**:
   - Medicine cataloging with generic names, manufacturers, prescription flags, categories, and reorder levels.
   - Granular batch management with expiry tracking, procurement costs, and retail prices.
   - Real-time stock status calculations (active valid stock, low-stock threshold detection, out-of-stock).
   - Smart batch expiry notifications (expired batches vs. near-expiry batches within 90 days).
2. **Point-of-Sale (POS) & Billing**:
   - Interactive live POS billing interface with instant AJAX medicine search and batch selection.
   - Dynamic line items, automated subtotal, GST/tax percentage, and customer discounts.
   - Concurrency-safe atomic stock deduction with `select_for_update` (prevents overselling or race conditions).
   - Unique sequential invoice numbering (`INV-YYYYMMDD-XXXX`).
3. **Automated PDF Invoice Generation (ReportLab)**:
   - Built-in PDF invoice generation engine styled to publication standards with ReportLab.
   - Includes pharmacy branding, GSTIN, customer details, itemized table, tax breakdown, and footer disclaimer.
   - Direct one-click download (`/sales/<id>/pdf/`) and in-browser printing.
4. **Supplier & Procurement Management**:
   - Supplier directory with contact details and vendor invoice references.
   - Multi-item Purchase Orders with automatic cost aggregation.
   - Atomic Stock Receipt workflow: receiving a purchase order automatically updates or creates corresponding batches and increments inventory stock.
5. **Financial & Operational Reporting**:
   - Dedicated `reports` app for monthly aggregation of sales, revenue, cost of goods sold (COGS), gross profits, and tax collected.
   - Interactive UI with cumulative KPI cards, monthly comparison tables, top-dispensed medicines, and payment method breakdowns.
   - One-click report generation and live recalculation from sales history.
   - Downloadable CSV audit exports for external accounting and tax reconciliation.
   - CLI command: `python manage.py generate_monthly_report [--month YYYY-MM] [--all]`.
6. **Role-Based Access Control (RBAC)**:
   - Defined user groups: **Manager**, **Pharmacist**, and **Cashier**.
   - Enforced permissions and view-level decorators (`@manager_required`, `@pharmacist_or_manager_required`, `@role_required`).
   - Dynamic sidebar navigation displaying active user role and badge.
   - Management setup command: `python manage.py setup_roles [--create-demo-users]`.
7. **Digital Prescription Archiving**:
   - Metadata storage: Patient details, doctor information, prescription date, and phone numbers.
   - Protected prescription image uploads with viewer modal and full-screen preview.
8. **Operational KPI Dashboard**:
   - Real-time today's revenue, active bill counts, medicine counts, low-stock alerts, near-expiry alerts, and recent sales and purchases feed.
9. **Production Readiness & Security Compliance**:
   - Passes Django's deployment audit (`manage.py check --deploy`) with 0 warnings.
   - Configurable environment variables for `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `DATABASE_URL`, and SSL/cookie security flags.
   - PostgreSQL support via `psycopg` alongside local SQLite development fallback.
   - Static asset packaging support via `collectstatic`.
   - Custom styled 404 and 500 error pages.
10. **Comprehensive Automated Test Suite**:
    - 21 automated unit and integration tests covering models, inventory calculations, PDF generation, reports aggregation, RBAC permissions, and views.

---

## Technology Stack

| Component | Technology | Description |
|---|---|---|
| **Backend Framework** | Python 3.11+ / Django 6.1+ | Core MVC logic, ORM, migrations, and authentication |
| **Database** | PostgreSQL / SQLite3 | PostgreSQL for production via `psycopg`; SQLite for zero-config local dev |
| **PDF Engine** | ReportLab 5.0+ | Server-side invoice generation directly into streaming PDF buffers |
| **Frontend UI** | HTML5, CSS3, Bootstrap 5.3, Bootstrap Icons | Responsive responsive user interface with mobile sidebar toggle |
| **Scripting / Dynamic UI** | Vanilla JavaScript / AJAX | Dynamic line items in POS, batch filtering, live search |
| **Image Processing** | Pillow (PIL) | Secure validation and storage of prescription images |

---

## Architecture & App Structure

```
PharmaFlow/
├── config/                  # Django project configuration
│   ├── settings.py          # Production-ready settings with env vars
│   ├── urls.py              # Root routing connecting all apps
│   └── wsgi.py              # WSGI server entrypoint
├── dashboard/               # Operational overview & RBAC decorators
│   ├── permissions.py       # RBAC role checkers (@role_required)
│   ├── management/commands/
│   │   └── setup_roles.py   # RBAC group & permission setup
│   └── tests.py             # Dashboard and RBAC automated tests
├── inventory/               # Medicine catalog, categories & batch tracking
│   ├── models.py            # Medicine, Batch, Category models
│   ├── views.py             # Inventory CRUD and stock filter views
│   └── tests.py             # Expiry & stock calculation tests
├── sales/                   # POS Billing & PDF Invoices
│   ├── models.py            # Sale, SaleItem models
│   ├── views.py             # POS create, sale detail, ReportLab PDF view
│   └── tests.py             # Sales totals, stock deduction, and PDF tests
├── suppliers/               # Vendors & Purchase Orders
│   ├── models.py            # Supplier, PurchaseOrder, PurchaseItem
│   ├── views.py             # PO creation and atomic receipt workflow
│   └── tests.py             # Purchase order & inventory update tests
├── prescriptions/           # Digital Prescription Uploads
│   ├── models.py            # Prescription image & metadata model
│   └── views.py             # Upload and search views
├── reports/                 # Financial aggregation & CSV export
│   ├── models.py            # MonthlyReport financial model
│   ├── views.py             # Performance dashboard, generate, CSV export
│   ├── management/commands/
│   │   └── generate_monthly_report.py # Batch CLI report generator
│   └── tests.py             # Financial math, views, and CLI tests
├── static/                  # Custom CSS stylesheets and brand assets
├── templates/               # Responsive Bootstrap 5 HTML templates
│   ├── 404.html             # Custom 404 page
│   ├── 500.html             # Custom 500 page
│   ├── base.html            # Sidebar navigation layout with role badges
│   └── [app_templates]/     # Modals, forms, lists, and detail views
├── manage.py                # Django CLI management script
└── requirements.txt         # Pinned production dependencies
```

---

## Role-Based Access Control (RBAC)

PharmaFlow includes three pre-configured role tiers:

| Role | Scope & Permissions |
|---|---|
| **Manager** | Full administrative privileges: Manage inventory, suppliers, purchase orders, sales, prescriptions, trigger/export financial reports, and configure user permissions. |
| **Pharmacist** | Clinical and dispensing control: Manage medicines, add/update batches, review low-stock/expiry alerts, manage prescriptions, record sales, and view supplier purchases. |
| **Cashier** | Point-of-Sale operations: Search medicines and batches, create customer sales orders, view invoices, and download PDF receipts. Restricted from modifying inventory or viewing business profit reports. |

### Initialize Roles & Permissions:
Run the built-in setup command to create groups and link Django model permissions:
```bash
python manage.py setup_roles
```
To also create test demo accounts for each role (`manager_demo`, `pharmacist_demo`, `cashier_demo`):
```bash
python manage.py setup_roles --create-demo-users
```

---

## Installation & Setup

### 1. Clone the repository and enter directory
```bash
git clone <repository-url>
cd PharmaFlow/Integrated-Pharmacy-Management-and-Prescription-System
```

### 2. Create and activate a virtual environment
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

### 4. Database Setup & Migrations
```bash
python manage.py makemigrations
python manage.py migrate
```

### 5. Setup Roles & Create Admin User
```bash
python manage.py setup_roles --create-demo-users
python manage.py createsuperuser
```

### 6. Run the Test Suite
Verify that all 21 automated tests pass:
```bash
python manage.py test --verbosity=2
```

### 7. Run Local Development Server
```bash
python manage.py runserver
```
Visit `http://127.0.0.1:8000/` in your browser.

---

## Production Deployment Guide

### Environment Variables
PharmaFlow reads configuration from environment variables for secure production hosting:

| Variable | Description | Recommended Production Value |
|---|---|---|
| `DJANGO_DEBUG` | Enable/Disable debug mode | `False` |
| `DJANGO_SECRET_KEY` | Strong random secret key | Long random string (>= 50 chars) |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hostnames/IPs | `yourpharmacy.com,www.yourpharmacy.com` |
| `DATABASE_URL` | PostgreSQL connection string | `postgresql://user:pass@host:5432/pharmaflow_db` |
| `DJANGO_SECURE_SSL_REDIRECT` | Force HTTPS redirect | `True` |
| `DJANGO_SESSION_COOKIE_SECURE` | Transmit session cookie over HTTPS only | `True` |
| `DJANGO_CSRF_COOKIE_SECURE` | Transmit CSRF cookie over HTTPS only | `True` |
| `DJANGO_HSTS_SECONDS` | HTTP Strict Transport Security duration | `31536000` (1 year) |

### 1. Static Asset Packaging
Collect all static files into `staticfiles/`:
```bash
python manage.py collectstatic --noinput
```

### 2. Production Security Audit
Run Django's production security verification check:
```bash
python manage.py check --deploy
```

### 3. Running with a WSGI Server

**Linux (Gunicorn):**
```bash
pip install gunicorn
gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 4
```

**Windows (Waitress):**
```bash
pip install waitress
waitress-serve --port=8000 config.wsgi:application
```

**Nginx Configuration Example (Reverse Proxy):**
```nginx
server {
    listen 80;
    server_name yourpharmacy.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name yourpharmacy.com;

    ssl_certificate /etc/letsencrypt/live/yourpharmacy.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourpharmacy.com/privkey.pem;

    location /static/ {
        alias /path/to/PharmaFlow/Integrated-Pharmacy-Management-and-Prescription-System/staticfiles/;
    }

    location /media/ {
        alias /path/to/PharmaFlow/Integrated-Pharmacy-Management-and-Prescription-System/media/;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

---

## Automated Management Commands

- **Initialize RBAC Roles & Demo Accounts:**
  ```bash
  python manage.py setup_roles [--create-demo-users]
  ```
- **Aggregate Monthly Financial Reports:**
  ```bash
  # Generate current month:
  python manage.py generate_monthly_report

  # Generate specific month:
  python manage.py generate_monthly_report --month 2026-11

  # Generate for all historical months:
  python manage.py generate_monthly_report --all
  ```
- **Run Deployment Readiness Check:**
  ```bash
  python manage.py check --deploy
  ```
- **Execute Automated Tests:**
  ```bash
  python manage.py test
  ```

---

## License

Proprietary — PharmaFlow Integrated Pharmacy System. All rights reserved.
