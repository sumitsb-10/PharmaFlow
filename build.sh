#!/usr/bin/env bash
# Render build script for PharmaFlow.
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt

python manage.py collectstatic --noinput
python manage.py migrate --noinput

# Create/refresh RBAC groups (safe to run on every deploy).
python manage.py setup_roles

# Create the production superuser from DJANGO_SUPERUSER_* env vars if missing.
python manage.py ensure_superuser

# Optional demo data. Set SEED_DEMO_DATA=true in the Render dashboard.
if [ "${SEED_DEMO_DATA:-false}" = "true" ]; then
  python manage.py seed_data
fi
