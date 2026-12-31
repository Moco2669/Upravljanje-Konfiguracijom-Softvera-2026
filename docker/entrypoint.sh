#!/bin/sh
set -eu

# Compose waits for PostgreSQL before starting this container.
python manage.py migrate --noinput
python manage.py ensure_superadmin
python manage.py collectstatic --noinput

exec "$@"
