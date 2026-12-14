# Screenshots Checklist

Save each screenshot in **`docs/screenshots/`** with the **exact file name** shown. `docs/IT120_Final_Project_Documentation.html` picks the images up automatically, so after adding them, re-open the HTML in Chrome and print it to PDF again.

Run every command from the project folder (`C:\Projects\InventoryManagement_system`) in PowerShell, with Docker Desktop running. Keep the command **and** its output visible in each terminal screenshot. On Windows, **Win + Shift + S** takes a screenshot of a region.

---

## A. Docker image

- [ ] **`01-docker-version.png`**: Docker and Compose versions
  ```powershell
  docker --version
  docker compose version
  ```

- [ ] **`02-docker-build.png`**: building the web image (layers and "naming to … inventory-web:latest")
  ```powershell
  docker build -t inventory-web:latest .
  ```

- [ ] **`03-docker-images.png`**: images list showing `inventory-web` and `postgres:16-alpine` with sizes
  ```powershell
  docker images
  ```

## B. Docker Compose and containers

- [ ] **`04-compose-up.png`**: starting the stack (network, volume, `inventory_db` Healthy, `inventory_web` Started)
  ```powershell
  docker compose up --build -d
  ```

- [ ] **`05-docker-ps.png`**: running containers (`0.0.0.0:8000->8000/tcp`, db `healthy`)
  ```powershell
  docker ps
  ```

- [ ] **`06-compose-ps.png`**: compose service status
  ```powershell
  docker compose ps
  ```

- [ ] **`07-seed-data.png`**: loading the sample data
  ```powershell
  docker compose exec web python manage.py seed_inventory
  ```

## C. Application in the browser (http://localhost:8000)

- [ ] **`08-login.png`**: login page
  ```text
  Open http://localhost:8000 (redirects to /accounts/login/)
  ```

- [ ] **`09-dashboard.png`**: dashboard with KPI cards, ₱ stock value, charts, low-stock alerts, recent transactions
  ```text
  Log in as admin → Dashboard
  ```

- [ ] **`10-products.png`**: product list with search, category filter, highlighted low-stock rows, pagination
  ```text
  Products → turn on "Low stock only" (or search "SSD") → Filter
  ```

- [ ] **`11-product-detail.png`**: product detail with its transaction history
  ```text
  Products → click any product name
  ```

- [ ] **`12-stock-out-error.png`**: Stock Out larger than the available quantity is rejected
  ```text
  Product page → Stock Out → quantity 999 → Record  (shows "Insufficient stock …")
  ```

- [ ] **`13-category-delete-error.png`**: deleting a category that still has products is blocked
  ```text
  Categories → trash icon on Networking → Delete in the dialog  (error toast "Cannot delete category …")
  ```

- [ ] **`14-admin.png`**: Django admin with all models registered
  ```text
  Open http://localhost:8000/admin/
  ```

## D. Volumes and persistence

- [ ] **`15-volume-ls.png`**: the named volume
  ```powershell
  docker volume ls
  ```

- [ ] **`16-volume-inspect.png`**: volume details (Mountpoint)
  ```powershell
  docker volume inspect inventory_pgdata
  ```

- [ ] **`17-persistence.png`**: data still present after removing and recreating the containers
  ```powershell
  # 1) In the browser add product SKU DEMO-001, then:
  docker compose down
  docker ps -a
  docker compose up -d
  # 2) Refresh http://localhost:8000/products/?q=DEMO-001 and capture terminal + browser
  ```

## E. Container lifecycle and debugging

- [ ] **`18-stop-start.png`**: stopping and starting a container
  ```powershell
  docker stop inventory_web
  docker ps -a
  docker start inventory_web
  docker ps
  ```

- [ ] **`19-logs.png`**: container logs (migrations, collectstatic, gunicorn workers, access log)
  ```powershell
  docker logs inventory_web --tail 40
  ```

- [ ] **`20-inspect.png`**: container details
  ```powershell
  docker inspect inventory_web
  ```

- [ ] **`21-network-inspect.png`**: both containers on the compose network
  ```powershell
  docker network inspect inventory_default
  ```

- [ ] **`22-db-query.png`**: app ↔ database communication (row created in the browser is in PostgreSQL)
  ```powershell
  docker compose exec db psql -U inventory_user -d inventory_db -c "SELECT sku, name, quantity FROM inventory_product ORDER BY id DESC LIMIT 5;"
  # use your own POSTGRES_USER / POSTGRES_DB values from .env if you changed them
  ```

- [ ] **`23-remove-recreate.png`**: removing a container and recreating it from the image
  ```powershell
  docker stop inventory_web
  docker rm inventory_web
  docker ps -a
  docker compose up -d
  ```

- [ ] **`24-tests.png`**: automated test suite inside the container
  ```powershell
  docker compose exec web python manage.py test
  ```

## F. Design pattern code (VS Code)

- [ ] **`25-base-repository.png`**: `BaseRepository` abstract class
  ```text
  Open inventory/repositories/base.py
  ```

- [ ] **`26-product-repository.png`**: `ProductRepository` + `DjangoProductRepository`
  ```text
  Open inventory/repositories/product_repository.py
  ```

- [ ] **`27-service-di.png`**: `InventoryService` constructor (dependency injection) and `_record()`
  ```text
  Open inventory/services/inventory_service.py
  ```

- [ ] **`28-provider.png`**: `get_inventory_service()` wiring the Django repositories
  ```text
  Open inventory/services/__init__.py
  ```

- [ ] **`29-views.png`**: views calling only the service
  ```text
  Open inventory/views.py
  ```

- [ ] **`30-fake-repo-tests.png`**: service tests using in-memory fake repositories
  ```text
  Open inventory/tests/test_services.py
  ```

## G. Configuration files

- [ ] **`31-dockerfile.png`**: the Dockerfile
  ```text
  Open Dockerfile
  ```

- [ ] **`32-compose-file.png`**: docker-compose.yml
  ```text
  Open docker-compose.yml
  ```

- [ ] **`33-env-example.png`**: environment variable template. **Never** screenshot your real `.env`.
  ```text
  Open .env.example
  ```
