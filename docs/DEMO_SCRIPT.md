# Demo Video Script

Step-by-step script for the IT 120 final project demo video. Run every command from the project folder in **PowerShell** or **Git Bash**, with Docker Desktop running.

> **Before recording:** start Docker Desktop. Create `.env` from `.env.example`. To start from a clean state, run `docker compose down -v` (this **deletes** the database volume).
>
> The steps follow the 17 demonstration requirements in order. If your official list numbers them differently, keep the content and renumber.

---

### 1. System Introduction (≈1 min)

**Say:** "This is an Inventory Management System built with Django 5, PostgreSQL 16, and Docker. It manages categories, suppliers, and products, and records stock in, stock out, and adjustments. It also shows a dashboard with stock value and low-stock alerts."

**Show:** the project folder in VS Code and the `README.md` features list.

### 2. Software Design Pattern: Repository Pattern (≈2 min)

**Show and explain, in this order:**

1. `inventory/repositories/base.py`: `BaseRepository` (abstract interface) and `DjangoRepository`.
2. `inventory/repositories/product_repository.py`: `ProductRepository` (abstract) and `DjangoProductRepository` (`get_low_stock`, `total_stock_value`, `get_for_update`).
3. `inventory/services/inventory_service.py`: constructor injection plus `_record()` (stock can't go below 0) and `delete_category()`.
4. `inventory/services/__init__.py`: `get_inventory_service()` wires the Django repositories.
5. `inventory/views.py`: views call only the service, with no `Model.objects`.
6. `inventory/tests/test_services.py`: the service tested with fake in-memory repositories.
7. `docs/DESIGN_PATTERN.md`: the architecture diagram.

**Say:** "All ORM queries live only in the repositories folder. The service depends on abstract interfaces, so we can test it without a database."

### 3. Dockerfile Explanation (≈1.5 min)

Open the `Dockerfile` and explain: `FROM python:3.12-slim`, the `ENV` variables, installing `requirements.txt` before copying the code (layer caching), the non-root `app` user, `EXPOSE 8000`, `ENTRYPOINT entrypoint.sh` (wait for DB → migrate → collectstatic → superuser), and `CMD gunicorn ... --workers 3`.

### 4. Docker Version / Environment Check

```bash
docker --version
docker compose version
```

### 5. Build the Docker Image

```bash
docker build -t inventory-web:latest .
docker images
```
**Point out:** the layers being built and the final image size in `docker images`.

### 6. Docker Compose Explanation

Open `docker-compose.yml`: 2 services (`db`, `web`), `ports "8000:8000"`, the named volume `pgdata`, `env_file: .env`, `POSTGRES_HOST=db`, the healthcheck, and `depends_on: service_healthy`.

### 7. Start the Application with Docker Compose

```bash
docker compose up --build -d
```
**Point out:** the network, volume, and both containers being created, and `web` waiting for `db` to be healthy.

### 8. Running Containers

```bash
docker ps
docker compose ps
```
**Point out:** `inventory_web` (port `0.0.0.0:8000->8000/tcp`) and `inventory_db` (status `healthy`).

### 9. Load Sample Data

```bash
docker compose exec web python manage.py seed_inventory
```

### 10. Access the App in the Browser via the Mapped Port

Open **http://localhost:8000** and log in with `DJANGO_SUPERUSER_USERNAME` / `DJANGO_SUPERUSER_PASSWORD` from `.env`.

### 11. System Functionality Walkthrough (≈3 min)

1. **Dashboard:** totals, stock value in ₱, the low-stock list, and recent transactions.
2. **Products:** search "SSD", filter by category, switch on **Low stock only**, and show the highlighted rows and pagination.
3. **Add a product:** SKU `DEMO-001`, name "Demo Persistence Product", opening stock 25. *(This product is reused in the volume test.)*
4. **Stock In** 10, then **Stock Out** 5. Show the quantity updating and the history on the product detail page.
5. **Stock Out too much** (for example 999). Show the validation error "Insufficient stock…".
6. **Categories:** try to delete "Networking" and show the friendly error message.
7. **Suppliers:** add or edit a supplier.
8. **Transactions:** filter by product and type.
9. **Admin:** open http://localhost:8000/admin/ and show all four models registered.

### 12. Application ↔ Database Communication

```bash
docker compose logs web --tail 30
docker compose exec web python manage.py showmigrations inventory
docker compose exec db psql -U inventory_user -d inventory_db -c "SELECT sku, name, quantity FROM inventory_product WHERE sku='DEMO-001';"
docker network inspect inventory_default
```
*(Use your own `POSTGRES_USER` / `POSTGRES_DB` values if you changed them.)*

**Say:** "The web container connects to the host name `db`, the compose service name, on port 5432 over the `inventory_default` network. The row I just created in the browser is in PostgreSQL."

### 13. Volume Persistence Test

```bash
docker volume ls
docker volume inspect inventory_pgdata
docker compose down          # removes the containers and network, KEEPS the volume
docker ps -a                 # inventory containers are gone
docker compose up -d
```
Refresh http://localhost:8000/products/?q=DEMO-001. **The product is still there**, because the data lives in the `inventory_pgdata` volume, not in the container.

### 14. Container Lifecycle: stop / start

```bash
docker stop inventory_web
docker ps -a                 # STATUS: Exited
# browser: http://localhost:8000 no longer loads
docker start inventory_web
docker ps                    # STATUS: Up
```

### 15. Container Lifecycle: inspect / logs

```bash
docker inspect inventory_web
docker inspect -f "{{.State.Status}} {{.NetworkSettings.Networks}}" inventory_web
docker logs inventory_web --tail 40
docker logs -f inventory_web      # refresh the browser to see live access logs, Ctrl+C to quit
```

### 16. Container Lifecycle: remove and recreate

```bash
docker stop inventory_web
docker rm inventory_web
docker ps -a                  # inventory_web is gone, inventory_db still running
docker compose up -d          # recreates inventory_web from the image
docker ps
```
Data is still intact, which shows the container is disposable and the volume is persistent.

### 17. Advantages, Limitations, and Conclusion (≈1 min)

Summarize from `docs/DOCKER_ARCHITECTURE.md` §10 and `docs/DESIGN_PATTERN.md` §7:

- **Docker:** portable, reproducible, lightweight, fast and isolated, with easy multi-service setup and CI/CD readiness. On the downside: shared-kernel isolation, explicit volumes needed, and WSL 2 overhead on Windows.
- **Repository Pattern:** testable, separated concerns, swappable storage. On the downside: more boilerplate and an extra layer.

**Optional finish:** run the automated tests inside the container:

```bash
docker compose exec web python manage.py test
```

---

### Clean-up after recording

```bash
docker compose down        # keep data
docker compose down -v     # ⚠ also deletes the database volume
```
