# Inventory Management System

IT 120 Final Project: a web-based inventory management system built with **Django 5** and **PostgreSQL 16**, containerized with **Docker** and **Docker Compose**. Its architecture is organized around the **Repository Pattern**.

---

## Features

- **Login / logout** (Django auth). Every inventory page requires login.
- **Dashboard:** greeting, KPI cards (total products, categories, total stock value Σ qty × unit price in ₱, low-stock count), a **doughnut chart** of stock per category and a **bar chart** of Stock In vs Stock Out for the last 7 days (Chart.js), low-stock alerts with progress bars, and the 10 most recent transactions.
- **Modern UI:** "StockWise Inventory" design with a sidebar layout (off-canvas on mobile), **light/dark mode**, toast notifications, delete confirmation dialogs, stock status pills, and custom 404/500 pages. Built with Bootstrap 5 + `inventory/static/inventory/css/app.css`.
- **Categories:** full CRUD. A category that still has products cannot be deleted; you get a friendly error message instead.
- **Suppliers:** full CRUD (name, contact person, phone, email, address).
- **Products:** full CRUD with a unique SKU, category, optional supplier, unit price, and reorder level. Search by name or SKU, filter by category, and toggle **Low stock only**. Low-stock rows are highlighted. 10 products per page.
- **Stock transactions:** Stock In, Stock Out, and Adjustment. Each one updates the quantity **atomically** (`transaction.atomic` + `select_for_update`). Stock Out can never take the quantity below 0; the form shows a validation error. Transaction history can be filtered by product and type, and each product page shows its own history.
- **Feedback messages** on every action, plus the **Django admin** with all models registered.
- **Sample data command:** `seed_inventory` (idempotent).

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.12 |
| Web framework | Django 5.2 (templates) + Bootstrap 5, Bootstrap Icons, Inter, Chart.js (CDN) |
| Database | PostgreSQL 16 (`postgres:16-alpine`) via psycopg 3 |
| App server | Gunicorn (3 workers) |
| Static files | WhiteNoise |
| Containers | Docker, Docker Compose (2 services) |

## Software Design Pattern

The project implements the **Repository Pattern**, together with a service layer and dependency injection.

```
Browser → views.py → InventoryService → Repository interfaces (ABC) → Django repositories → Models → PostgreSQL
```

- `inventory/repositories/` is the **only** place that uses the Django ORM. Each entity has an abstract repository, such as `ProductRepository`, and a Django implementation, such as `DjangoProductRepository`.
- `inventory/services/inventory_service.py` contains all the business rules. It receives its repositories through its **constructor** (dependency injection).
- `inventory/services/__init__.py` → `get_inventory_service()` wires the Django repositories into the service.
- `views.py` calls the service only. Neither the views nor the services contain any `Model.objects` call.
- `inventory/tests/test_services.py` tests the service with **in-memory fake repositories** and no database.

The abstract contract every repository implements ([inventory/repositories/base.py](inventory/repositories/base.py)):

```python
class BaseRepository(ABC, Generic[T]):
    """Abstract, storage-agnostic collection of entities of type ``T``."""

    @abstractmethod
    def get_by_id(self, entity_id: int) -> Optional[T]:
        """Return the entity with this primary key, or ``None`` if missing."""

    @abstractmethod
    def get_all(self) -> Iterable[T]:
        """Return all entities."""

    @abstractmethod
    def add(self, data: dict[str, Any]) -> T:
        """Create, persist and return a new entity built from ``data``."""
    ...
```

The service gets its repositories injected, and views use it through one provider ([inventory/services/\_\_init\_\_.py](inventory/services/__init__.py)):

```python
def get_inventory_service() -> InventoryService:
    """Build an InventoryService backed by the Django ORM repositories."""
    ...
    return InventoryService(
        category_repository=DjangoCategoryRepository(),
        supplier_repository=DjangoSupplierRepository(),
        product_repository=DjangoProductRepository(),
        transaction_repository=DjangoTransactionRepository(),
        atomic=transaction.atomic,
    )
```

Full write-up with code, diagrams, benefits and limitations: **[docs/DESIGN_PATTERN.md](docs/DESIGN_PATTERN.md)**

## Demo Video

▶️ **[Demo video link: add the YouTube / Google Drive URL here]**

The demo follows [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).

## Group Members

| Name | Role |
|---|---|
| [Member 1: Daniel D. Olofernes] | [Developer] |
| [Member 2: Full Name] | [Role] |
| [Member 3: Full Name] | [Role] |
| [Member 4: Full Name] | [Role] |

**Instructor:** [Instructor's Name]
**Course:** IT 120: Integrative Programming and Technologies 2, 1st Semester A.Y. 2026–2027, Caraga State University – CCIS

## Prerequisites

- **Docker Desktop** (Windows/macOS) or Docker Engine + Compose plugin (Linux). Check with `docker --version` and `docker compose version`.
- Git

## Setup and Run

```bash
# 1. Clone
git clone https://github.com/Danie1224/120_Final-Project.git
cd 120_Final-Project

# 2. Create your environment file, then edit the passwords/secret key
cp .env.example .env            # PowerShell: Copy-Item .env.example .env

# 3. Build the image and start both containers in the background
docker compose up --build -d

# 4. Load sample data (optional, safe to run more than once)
docker compose exec web python manage.py seed_inventory

# 5. Open the app
#    http://localhost:8000
#    Log in with DJANGO_SUPERUSER_USERNAME / DJANGO_SUPERUSER_PASSWORD from .env
```

On first start, the `web` container waits for PostgreSQL, runs migrations, collects static files, and creates the superuser automatically.

## Environment Variables (`.env`)

| Variable | Description |
|---|---|
| `DJANGO_SECRET_KEY` | Long random string (required when `DJANGO_DEBUG=False`) |
| `DJANGO_DEBUG` | `False` for Docker |
| `DJANGO_ALLOWED_HOSTS` | e.g. `localhost,127.0.0.1` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | e.g. `http://localhost:8000,http://127.0.0.1:8000` |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Database name and credentials (used by both containers) |
| `POSTGRES_HOST`, `POSTGRES_PORT` | Set to `db` / `5432` by `docker-compose.yml` |
| `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL`, `DJANGO_SUPERUSER_PASSWORD` | Admin account created on start-up |

`.env` is git-ignored. Never commit real secrets.

## Common Docker Commands

```bash
# Versions
docker --version
docker compose version

# Images
docker build -t inventory-web:latest .        # build the web image manually
docker images                                  # list images

# Run the image manually (attached to the compose network so it can reach "db")
docker run -d --name inventory_web_manual --network inventory_default \
  --env-file .env -e POSTGRES_HOST=db -p 8001:8000 inventory-web:latest

# Containers
docker ps                                      # running containers
docker ps -a                                   # all containers, including stopped
docker logs inventory_web                      # container logs (add -f to follow)
docker inspect inventory_web                   # full container details (JSON)
docker stop inventory_web                      # stop
docker start inventory_web                     # start again
docker rm inventory_web                        # remove (must be stopped, or use -f)

# Compose
docker compose up --build -d                   # build + start all services
docker compose ps                              # status of the services
docker compose logs -f web                     # follow web logs
docker compose exec web sh                     # shell inside the web container
docker compose down                            # stop + remove containers/network (data KEPT)
docker compose down -v                         # ⚠ ALSO deletes the pgdata volume = all data lost

# Volumes / network
docker volume ls
docker volume inspect inventory_pgdata
docker network inspect inventory_default
```

## Running the Tests

```bash
docker compose exec web python manage.py test
```

The suite has these modules:
- `test_services.py`: business rules with fake in-memory repositories, no database.
- `test_repositories.py`: Django repositories against the real database.
- `test_views.py`: login required, pages load, forms work.
- `test_seed.py`: the seed command is idempotent.

Without Docker, the tests can run locally on SQLite: when `POSTGRES_HOST` is not set, the settings fall back to SQLite.

```bash
python -m venv .venv && .venv/Scripts/activate      # Windows (source .venv/bin/activate on Linux/macOS)
pip install Django whitenoise
DJANGO_DEBUG=True python manage.py test              # PowerShell: $env:DJANGO_DEBUG="True"; python manage.py test
```

## Project Structure

```
.
├── Dockerfile                  # web image (python:3.12-slim, non-root, gunicorn)
├── docker-compose.yml          # services: db (postgres:16-alpine) + web
├── entrypoint.sh               # wait for DB → migrate → collectstatic → superuser → exec gunicorn
├── .env.example                # template for .env
├── .dockerignore / .gitignore / .gitattributes
├── requirements.txt
├── manage.py
├── inventory_project/          # Django project (settings read from os.environ)
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py / asgi.py
├── inventory/                  # main app
│   ├── models.py               # Category, Supplier, Product, StockTransaction
│   ├── constants.py            # transaction types (no ORM)
│   ├── repositories/           # Repository Pattern: ALL ORM queries live here
│   │   ├── base.py
│   │   ├── category_repository.py
│   │   ├── supplier_repository.py
│   │   ├── product_repository.py
│   │   └── transaction_repository.py
│   ├── services/
│   │   ├── __init__.py         # get_inventory_service() (dependency injection)
│   │   ├── exceptions.py
│   │   └── inventory_service.py
│   ├── views.py  forms.py  urls.py  admin.py
│   ├── management/commands/seed_inventory.py
│   ├── templatetags/inventory_extras.py   # ₱ currency filter
│   ├── templates/inventory/ … templates/registration/login.html
│   ├── static/inventory/css/style.css
│   └── tests/ (fakes.py, test_services.py, test_repositories.py, test_views.py, test_seed.py)
└── docs/
    ├── IT120_Final_Project_Documentation.html   # print-ready documentation (Save as PDF)
    ├── DESIGN_PATTERN.md
    ├── DOCKER_ARCHITECTURE.md
    ├── DEMO_SCRIPT.md
    ├── SCREENSHOTS_CHECKLIST.md
    └── screenshots/            # 01-docker-version.png … 33-env-example.png
```

## Troubleshooting

**Port 8000 is already in use** (`Bind for 0.0.0.0:8000 failed: port is already allocated`)
Stop whatever is using it, or change the host port in `docker-compose.yml` to `"8080:8000"` and open http://localhost:8080. To find the process on Windows: `netstat -ano | findstr :8000`.

**`exec /app/entrypoint.sh: no such file or directory`** or **`/bin/sh^M: bad interpreter`** (Windows CRLF line endings)
The script must use LF line endings. `.gitattributes` forces LF for `*.sh` and the Dockerfile also strips `\r`. If it still happens, re-normalize and rebuild:
```bash
git add --renormalize . && docker compose build --no-cache web
```
In VS Code you can also click "CRLF" in the status bar and switch it to "LF".

**Web container keeps restarting / "PostgreSQL did not become ready"**
Run `docker compose logs db`. If you changed `POSTGRES_USER`/`POSTGRES_PASSWORD` after the first run, the existing volume still has the old credentials. Reset with `docker compose down -v` (this deletes the data) and start again.

**`DJANGO_SECRET_KEY environment variable is required`**
You started without a `.env`, or `DJANGO_SECRET_KEY` is empty. Copy `.env.example` to `.env` and set it.

**CSRF verification failed when logging in**
Add the exact URL you use (for example `http://localhost:8080`) to `DJANGO_CSRF_TRUSTED_ORIGINS` in `.env`, then run `docker compose up -d`.

## Documentation

- [docs/IT120_Final_Project_Documentation.html](docs/IT120_Final_Project_Documentation.html): full project documentation, print-ready. Open it in Chrome, press Ctrl+P, and choose **Save as PDF** (A4, tick *Background graphics*, untick *Headers and footers*). Put screenshots in `docs/screenshots/` with the file names from the checklist and they appear automatically.
- [docs/DESIGN_PATTERN.md](docs/DESIGN_PATTERN.md): Software Design Pattern Implementation
- [docs/DOCKER_ARCHITECTURE.md](docs/DOCKER_ARCHITECTURE.md): containers vs VMs, Docker architecture, Dockerfile walkthrough, compose, volumes, networking
- [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md): step-by-step script for the demo video
- [docs/SCREENSHOTS_CHECKLIST.md](docs/SCREENSHOTS_CHECKLIST.md): screenshots to capture
