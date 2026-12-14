# Docker Architecture

This document explains how the Inventory Management System is containerized and how Docker and Docker Compose are used to build, run, and connect its services.

---

## 1. Containerization vs. Virtual Machines

| | Virtual Machine | Container |
|---|---|---|
| What is virtualized | Hardware: each VM runs a full guest OS on a hypervisor | Operating system: containers share the host kernel |
| Size | Gigabytes (full OS) | Megabytes (app + libraries only) |
| Start-up time | Minutes | Seconds or less |
| Isolation | Strong (separate kernel) | Process-level (namespaces + cgroups) |
| Density | A few VMs per host | Dozens to hundreds of containers per host |
| Portability | VM image tied to the hypervisor format | The same image runs on any machine with a container runtime |

A **container** is an isolated process that packages an application with all its dependencies (Python 3.12, Django, psycopg, and so on). It runs the same way on a developer laptop, a classmate's PC, or a cloud server, which solves the "it works on my machine" problem.

On Windows and macOS, Docker Desktop runs a small Linux VM (WSL 2 on Windows) and the Linux containers run inside it.

## 2. Docker Architecture

```mermaid
flowchart LR
    subgraph Client
      CLI["docker CLI<br/>(docker build / run / compose)"]
    end
    subgraph Host["Docker Host"]
      D["Docker daemon (dockerd)<br/>Docker Engine"]
      I1["Images<br/>inventory-web:latest<br/>postgres:16-alpine"]
      C1["Containers<br/>inventory_web · inventory_db"]
      V1[("Volumes<br/>inventory_pgdata")]
      N1(["Networks<br/>inventory_default"])
    end
    R[("Registry<br/>Docker Hub")]
    CLI -- REST API --> D
    D --> I1 --> C1
    D --> V1
    D --> N1
    D <-- pull / push --> R
```

- **Docker Engine:** the client-server application made up of the daemon, its REST API, and the CLI.
- **Docker daemon (`dockerd`):** the background service that builds images and creates, runs, and stops containers, networks, and volumes.
- **Docker client (`docker`):** the CLI we type commands into. It sends requests to the daemon's API.
- **Images:** read-only, layered templates built from a `Dockerfile`. Each instruction adds a layer, and unchanged layers are cached.
- **Containers:** running (or stopped) instances of an image, each with its own thin writable layer.
- **Registries:** stores for images. `postgres:16-alpine` and `python:3.12-slim` are pulled from **Docker Hub**. Our own image could be pushed there with `docker push`.
- **Volumes:** storage managed by Docker that lives outside a container's lifecycle.
- **Networks:** virtual networks that let containers reach each other by name.

## 3. Our Dockerfile, Line by Line

```dockerfile
FROM python:3.12-slim
```
Base image: official Python 3.12 on a minimal Debian ("slim"), which keeps the image small.

```dockerfile
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
```
- `PYTHONDONTWRITEBYTECODE=1`: don't create `.pyc` files inside the container.
- `PYTHONUNBUFFERED=1`: print logs immediately, so `docker logs` shows them in real time.
- `PIP_NO_CACHE_DIR=1`: don't keep pip's download cache, which gives a smaller image.

```dockerfile
WORKDIR /app
```
All following commands run in `/app`, which is created if missing.

```dockerfile
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt
```
**Layer caching:** dependencies are installed before the source code is copied. If only Python code changes, Docker reuses this cached layer and rebuilds take seconds instead of minutes.

```dockerfile
COPY . .
```
Copies the project source. `.dockerignore` keeps `.env`, `.git`, `.venv`, `__pycache__`, and the docs out of the image.

```dockerfile
RUN sed -i 's/\r$//' /app/entrypoint.sh \
    && chmod +x /app/entrypoint.sh \
    && groupadd --system app \
    && useradd --system --gid app --home-dir /app --shell /usr/sbin/nologin app \
    && mkdir -p /app/staticfiles \
    && chown -R app:app /app
```
- Strips Windows CRLF line endings from the entrypoint (a safety net for Windows checkouts) and makes it executable.
- Creates a **non-root** system user `app` and gives it ownership of `/app`.

```dockerfile
USER app
```
The container runs as `app`, not `root`. That limits the damage if the application is ever compromised.

```dockerfile
EXPOSE 8000
```
Documents that the app listens on port 8000. The actual publishing is done with `-p` or the compose `ports:` setting.

```dockerfile
ENTRYPOINT ["/app/entrypoint.sh"]
```
Always runs first. It waits for PostgreSQL, runs `migrate`, runs `collectstatic`, creates the superuser from environment variables, then runs `exec "$@"`.

```dockerfile
CMD ["gunicorn", "inventory_project.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--access-logfile", "-"]
```
The default command, passed to the entrypoint as `"$@"`. **Gunicorn** is a production WSGI server running 3 worker processes. It binds to `0.0.0.0` so the server is reachable from outside the container. `--access-logfile -` sends request logs to stdout, where `docker logs` can see them. Because the entrypoint uses `exec`, Gunicorn becomes PID 1 and shuts down cleanly on `docker stop`.

### entrypoint.sh (summary)

1. Loop with `psycopg.connect(...)` until PostgreSQL accepts connections (up to 60 tries, 2 s apart).
2. `python manage.py migrate --noinput`
3. `python manage.py collectstatic --noinput` (static files are served by WhiteNoise)
4. `python manage.py createsuperuser --noinput`, which reads `DJANGO_SUPERUSER_*`. It is skipped if the user already exists.
5. `exec "$@"` runs Gunicorn.

## 4. Docker Compose Services

`docker-compose.yml` defines a multi-container application with **2 services**:

```yaml
name: inventory
services:
  db:
    image: postgres:16-alpine
    container_name: inventory_db
    env_file: .env
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}"]
  web:
    build: .
    image: inventory-web:latest
    container_name: inventory_web
    env_file: .env
    environment:
      POSTGRES_HOST: db
    ports:
      - "8000:8000"
    depends_on:
      db:
        condition: service_healthy
    restart: unless-stopped
volumes:
  pgdata:
```

| Service | Image | Container | Role |
|---|---|---|---|
| `db` | `postgres:16-alpine` (pulled from Docker Hub) | `inventory_db` | Relational database |
| `web` | `inventory-web:latest` (built from our `Dockerfile`) | `inventory_web` | Django + Gunicorn application |

- **`depends_on` + `condition: service_healthy`:** `web` starts only after the `db` healthcheck (`pg_isready`) passes.
- **`restart: unless-stopped`:** containers restart automatically after a crash or a Docker restart, unless you stopped them yourself.

## 5. Port Mapping

`"8000:8000"` means **host port : container port**. Gunicorn listens on port 8000 inside the `inventory_web` container, and Docker forwards `localhost:8000` on your PC to it, so the browser opens **http://localhost:8000**.

The database has **no** `ports:` entry. PostgreSQL is reachable only from inside the compose network, which is more secure. To inspect it from the host, you would add `"5432:5432"`.

## 6. Networking: How the App Talks to the Database

Compose automatically creates a bridge network called `inventory_default` and attaches both containers to it. Docker's built-in DNS resolves each **service name** to the container's IP, so Django connects to:

```
HOST = db      (POSTGRES_HOST=db)
PORT = 5432
```

```mermaid
flowchart LR
    U["Browser<br/>http://localhost:8000"] -->|"host port 8000"| W
    subgraph NET["compose network: inventory_default"]
      W["inventory_web<br/>Django + Gunicorn :8000"] -->|"TCP db:5432<br/>(psycopg)"| D["inventory_db<br/>PostgreSQL 16 :5432"]
    end
    D -->|"/var/lib/postgresql/data"| V[("named volume<br/>inventory_pgdata")]
```

You can verify this with `docker network inspect inventory_default` or `docker compose exec web python manage.py dbshell`.

## 7. Volumes and Persistence

A container's writable layer is deleted when the container is removed. To keep the database, `/var/lib/postgresql/data` is mounted on the named volume **`pgdata`**, which Docker names `inventory_pgdata`.

| Command | Containers | Data in `pgdata` |
|---|---|---|
| `docker compose stop` / `start` | stopped / started | kept |
| `docker compose down` | removed | **kept** |
| `docker compose down -v` | removed | **deleted** |

Persistence test: add a product, run `docker compose down`, run `docker compose up -d`, and the product is still there.

## 8. Environment Variables

Configuration is injected at run time, never baked into the image (12-factor app). `settings.py` reads everything from `os.environ`:

| Variable | Used by | Purpose |
|---|---|---|
| `DJANGO_SECRET_KEY` | web | Cryptographic signing key |
| `DJANGO_DEBUG` | web | `False` in containers |
| `DJANGO_ALLOWED_HOSTS` | web | Hostnames Django will serve |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | db **and** web | The db image creates the database and user; Django connects with them |
| `POSTGRES_HOST`, `POSTGRES_PORT` | web | `db` / `5432` (set in compose) |
| `DJANGO_SUPERUSER_USERNAME`, `_EMAIL`, `_PASSWORD` | web | Admin account created by the entrypoint |

The values live in `.env`, which is git-ignored and docker-ignored. `.env.example` is the committed template.

## 9. Docker in DevOps, CI/CD and Microservices

- **Consistent environments:** dev, test, and production run the same image, so there are no environment-specific bugs.
- **CI/CD:** a pipeline such as GitHub Actions can run `docker build`, then `docker compose run web python manage.py test`, then push the image to a registry, then deploy the same tag to servers. The image is the deployable artifact.
- **Infrastructure as code:** `Dockerfile` and `docker-compose.yml` are versioned in Git together with the code.
- **Microservices:** each service (web, db, and later perhaps cache, worker, or API) runs in its own container. Each can be scaled (`docker compose up --scale web=3` behind a load balancer), updated, and restarted independently, and they communicate over networks.
- **Fast onboarding:** a new developer needs only Docker Desktop and `docker compose up --build`.

## 10. Advantages and Limitations

### Advantages

- Portable and reproducible: same behaviour on every machine.
- Lightweight and fast to start compared with VMs.
- Isolation of dependencies, so there are no conflicts with other projects' Python or Postgres versions.
- Layer caching makes rebuilds fast. Images are versioned and shareable through registries.
- Compose describes a whole multi-service stack in one file.

### Limitations

- Containers share the host kernel, so isolation is weaker than a VM. Running as non-root (as we do) reduces the risk.
- Persistent data needs explicit volumes. `down -v` deletes it.
- On Windows and macOS, Docker Desktop needs a Linux VM (WSL 2), which uses extra memory, and file I/O on bind mounts can be slower.
- Line-ending issues on Windows (CRLF breaks `entrypoint.sh`). Solved here with `.gitattributes` and `sed`.
- Compose is aimed at single-host setups. Large production clusters need an orchestrator such as Kubernetes or Swarm.
- Images must be rebuilt and redeployed to apply OS and library security patches.
