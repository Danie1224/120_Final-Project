# ---- Base image: small official Python 3.12 image (Debian slim) ----
FROM python:3.12-slim

# Don't write .pyc files; flush stdout/stderr immediately so `docker logs` is live
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# ---- Dependencies first (layer caching) ----
# This layer is only rebuilt when requirements.txt changes, not on every code edit.
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# ---- Application code ----
COPY . .

# Strip Windows CRLF line endings (safety net) and make the entrypoint executable,
# then create an unprivileged user that owns the app directory.
RUN sed -i 's/\r$//' /app/entrypoint.sh \
    && chmod +x /app/entrypoint.sh \
    && groupadd --system app \
    && useradd --system --gid app --home-dir /app --shell /usr/sbin/nologin app \
    && mkdir -p /app/staticfiles \
    && chown -R app:app /app

# Run as non-root for security
USER app

# Document the port Gunicorn listens on
EXPOSE 8000

# entrypoint.sh: wait for DB -> migrate -> collectstatic -> create superuser -> exec CMD
ENTRYPOINT ["/app/entrypoint.sh"]

# Default command: production WSGI server with 3 worker processes
CMD ["gunicorn", "inventory_project.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--access-logfile", "-"]
