#!/bin/sh
set -eu

# Compose waits for PostgreSQL before starting this container.
python manage.py migrate --noinput
python manage.py collectstatic --noinput

exec "$@"
