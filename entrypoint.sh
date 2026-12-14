#!/bin/sh
# Container start-up script. Runs before the CMD (gunicorn).
set -e

# 1. Wait until PostgreSQL accepts connections (the db container may still be starting).
if [ -n "$POSTGRES_HOST" ]; then
  echo "Waiting for PostgreSQL at ${POSTGRES_HOST}:${POSTGRES_PORT:-5432}..."
  python - <<'PYEOF'
import os, sys, time
import psycopg

params = dict(
    host=os.environ["POSTGRES_HOST"],
    port=os.environ.get("POSTGRES_PORT", "5432"),
    dbname=os.environ.get("POSTGRES_DB"),
    user=os.environ.get("POSTGRES_USER"),
    password=os.environ.get("POSTGRES_PASSWORD"),
    connect_timeout=3,
)
for attempt in range(1, 61):
    try:
        psycopg.connect(**params).close()
        print(f"PostgreSQL is ready (attempt {attempt}).")
        sys.exit(0)
    except psycopg.OperationalError as exc:
        print(f"  not ready yet ({attempt}/60): {str(exc).strip().splitlines()[0]}")
        time.sleep(2)
print("PostgreSQL did not become ready in time.", file=sys.stderr)
sys.exit(1)
PYEOF
fi

# 2. Apply database migrations.
echo "Applying migrations..."
python manage.py migrate --noinput

# 3. Collect static files (served by WhiteNoise).
echo "Collecting static files..."
python manage.py collectstatic --noinput

# 4. Create the admin user from DJANGO_SUPERUSER_* env vars if it doesn't exist yet.
if [ -n "$DJANGO_SUPERUSER_USERNAME" ] && [ -n "$DJANGO_SUPERUSER_PASSWORD" ]; then
  if python manage.py createsuperuser --noinput >/dev/null 2>&1; then
    echo "Superuser '$DJANGO_SUPERUSER_USERNAME' created."
  else
    echo "Superuser '$DJANGO_SUPERUSER_USERNAME' already exists, skipping."
  fi
fi

# 5. Replace this shell with the CMD (gunicorn) so it receives stop signals as PID 1.
echo "Starting: $*"
exec "$@"
