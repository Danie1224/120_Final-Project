# Screenshots Checklist

Take each screenshot with the command **and** its output visible. Save them in a `screenshots/` folder with the suggested file names.

## Docker image

- [ ] `01-docker-version.png`: `docker --version` and `docker compose version`
- [ ] `02-docker-build.png`: `docker build -t inventory-web:latest .` (build steps / layers and "naming to inventory-web:latest")
- [ ] `03-docker-images.png`: `docker images` showing `inventory-web` and `postgres:16-alpine` with sizes

## Docker Compose / containers

- [ ] `04-compose-up.png`: `docker compose up --build -d` (network, volume, and containers created)
- [ ] `05-docker-ps.png`: `docker ps` showing `inventory_web` (`0.0.0.0:8000->8000/tcp`) and `inventory_db` (healthy)
- [ ] `06-compose-ps.png`: `docker compose ps`
- [ ] `07-docker-ps-a.png`: `docker ps -a` after `docker stop inventory_web` (status Exited)

## Application in the browser

- [ ] `08-login.png`: http://localhost:8000/accounts/login/
- [ ] `09-dashboard.png`: dashboard with totals, ₱ stock value, low-stock list, recent transactions
- [ ] `10-products.png`: product list with search, filter, and highlighted low-stock rows
- [ ] `11-product-detail.png`: product detail with transaction history
- [ ] `12-stock-out-error.png`: Stock Out validation error ("Insufficient stock…")
- [ ] `13-category-delete-error.png`: "Cannot delete category…" message
- [ ] `14-admin.png`: Django admin with all models

## Volumes / persistence

- [ ] `15-volume-ls.png`: `docker volume ls` showing `inventory_pgdata`
- [ ] `16-volume-inspect.png`: `docker volume inspect inventory_pgdata` (Mountpoint)
- [ ] `17-persistence.png`: product `DEMO-001` still present after `docker compose down` → `up -d`

## Lifecycle / debugging

- [ ] `18-logs.png`: `docker logs inventory_web --tail 40` (entrypoint: migrations, collectstatic, gunicorn workers, access logs)
- [ ] `19-inspect.png`: `docker inspect inventory_web` (State, Mounts / NetworkSettings, Env)
- [ ] `20-network-inspect.png`: `docker network inspect inventory_default` showing both containers
- [ ] `21-db-query.png`: `docker compose exec db psql ... -c "SELECT ..."` proving app ↔ db communication
- [ ] `22-tests.png`: `docker compose exec web python manage.py test` with all tests OK

## Design pattern code

- [ ] `23-base-repository.png`: `inventory/repositories/base.py` (`BaseRepository` ABC)
- [ ] `24-product-repository.png`: `inventory/repositories/product_repository.py`
- [ ] `25-service-di.png`: `inventory/services/inventory_service.py` constructor + `_record()`
- [ ] `26-provider.png`: `inventory/services/__init__.py` `get_inventory_service()`
- [ ] `27-views.png`: `inventory/views.py` calling only the service
- [ ] `28-fake-repo-tests.png`: `inventory/tests/test_services.py` with fake repositories
- [ ] `29-architecture-diagram.png`: rendered Mermaid diagram from `docs/DESIGN_PATTERN.md` (GitHub renders it)

## Configuration files

- [ ] `30-dockerfile.png`: `Dockerfile`
- [ ] `31-compose-file.png`: `docker-compose.yml`
- [ ] `32-env-example.png`: `.env.example` (never screenshot your real `.env` with real passwords)
