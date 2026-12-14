# Software Design Pattern Implementation

**Project:** Inventory Management System (IT 120 Final Project)
**Stack:** Python 3.12 · Django 5 · PostgreSQL 16 · Docker

---

## 1. Selected Design Pattern

**Repository Pattern** combined with a **Service Layer** and **Dependency Injection**.

The Repository Pattern places an abstraction between the business logic and the data-access code. A repository behaves like an in-memory collection of domain objects (`get_by_id`, `get_all`, `add`, `update`, `delete`, plus domain-specific queries). It hides how and where the data is actually stored.

## 2. Purpose

- **Separate concerns:** views handle HTTP, the service handles business rules, and repositories handle data access.
- **Centralize data access:** every Django ORM query in the app lives in one package, `inventory/repositories/`. Nothing else in the app calls `Model.objects`.
- **Decouple business logic from the database:** `InventoryService` depends on abstract repository interfaces, not on Django models or PostgreSQL.
- **Testability:** the business rules can be unit-tested with in-memory fake repositories, with no database.

## 3. Reason for Selection

An inventory system is mostly business rules applied to stored data:

| Rule | Where it lives |
|---|---|
| Stock can never go below zero | `InventoryService._record()` |
| Stock changes must be atomic and safe under concurrent requests | `InventoryService._record()` + `ProductRepository.get_for_update()` |
| A category that still has products cannot be deleted | `InventoryService.delete_category()` |
| Low stock means quantity ≤ reorder level | `InventoryService.is_low_stock()` / `ProductRepository.get_low_stock()` |
| Product quantity can only change through transactions | `InventoryService.update_product()` strips `quantity` |

If these rules were scattered through views using `Product.objects...`, they would be duplicated, hard to test, and tightly bound to Django. The Repository Pattern gives a clear home to each concern. It also suits Django well: the ORM already provides the model layer, and repositories wrap it behind an interface.

## 4. Implementation

```
inventory/
├── models.py                    # Data model only (Category, Supplier, Product, StockTransaction)
├── constants.py                 # Plain-Python transaction types (no ORM import)
├── repositories/                # ← the ONLY place that uses the Django ORM
│   ├── base.py                  # BaseRepository (ABC) + DjangoRepository (generic ORM impl)
│   ├── category_repository.py   # CategoryRepository (abstract) + DjangoCategoryRepository
│   ├── supplier_repository.py   # SupplierRepository (abstract) + DjangoSupplierRepository
│   ├── product_repository.py    # ProductRepository (abstract) + DjangoProductRepository
│   └── transaction_repository.py# TransactionRepository (abstract) + DjangoTransactionRepository
├── services/
│   ├── __init__.py              # get_inventory_service(): composition root (wires Django repos)
│   ├── exceptions.py            # InsufficientStockError, CategoryInUseError, ...
│   └── inventory_service.py     # InventoryService: business logic, repositories injected
├── views.py                     # HTTP only → calls the service
└── tests/
    ├── fakes.py                 # In-memory fake repositories
    ├── test_services.py         # Service + fakes (no DB at all: SimpleTestCase)
    ├── test_repositories.py     # Django repositories against the DB
    └── test_views.py            # Login required, pages load, forms work
```

**Request flow (e.g. a Stock Out):**

1. `views.transaction_create` validates `StockTransactionForm`.
2. The view calls `get_inventory_service().record_transaction("OUT", product_id, qty, user=...)`.
3. `InventoryService` opens an atomic unit of work, asks `ProductRepository.get_for_update()` for a row-locked product, and checks that stock won't go negative.
4. The service calls `products.update(...)` and `transactions.add(...)`.
5. The Django repositories translate those calls into ORM queries against PostgreSQL.
6. If the rule fails, `InsufficientStockError` is raised, nothing is saved, and the view shows the message on the form.

## 5. Code Implementation

### 5.1 The abstract interface (`inventory/repositories/base.py`)

```python
class BaseRepository(ABC, Generic[T]):
    """Abstract, storage-agnostic collection of entities of type ``T``."""

    @abstractmethod
    def get_by_id(self, entity_id: int) -> Optional[T]: ...
    @abstractmethod
    def get_all(self) -> Iterable[T]: ...
    @abstractmethod
    def add(self, data: dict[str, Any]) -> T: ...
    @abstractmethod
    def update(self, entity: T, data: dict[str, Any]) -> T: ...
    @abstractmethod
    def delete(self, entity: T) -> None: ...
```

`BaseRepository` is a pure Python abstract base class with no Django import. It is the contract that every repository, real or fake, must satisfy.

### 5.2 A generic Django implementation (`base.py`)

```python
class DjangoRepository(BaseRepository[T]):
    model: Any = None

    def get_queryset(self):
        return self.model.objects.all()

    def get_by_id(self, entity_id):
        return self.get_queryset().filter(pk=entity_id).first()

    def add(self, data):
        return self.model.objects.create(**data)

    def update(self, entity, data):
        for field, value in data.items():
            setattr(entity, field, value)
        entity.save()
        return entity
```

The generic CRUD code is written once and reused by every concrete repository.

### 5.3 Entity-specific interface + implementation (`product_repository.py`)

```python
class ProductRepository(BaseRepository[Any]):
    @abstractmethod
    def search(self, query="", category_id=None, low_stock_only=False): ...
    @abstractmethod
    def get_low_stock(self): ...
    @abstractmethod
    def total_stock_value(self) -> Decimal: ...
    @abstractmethod
    def get_for_update(self, product_id): ...


class DjangoProductRepository(DjangoRepository[Product], ProductRepository):
    model = Product

    def get_low_stock(self):
        return self.get_queryset().filter(quantity__lte=F("reorder_level"))

    def total_stock_value(self) -> Decimal:
        value_expr = ExpressionWrapper(F("quantity") * F("unit_price"),
                                       output_field=DecimalField(max_digits=16, decimal_places=2))
        total = Product.objects.aggregate(total=Sum(value_expr))["total"]
        return Decimal(total or 0).quantize(Decimal("0.01"))

    def get_for_update(self, product_id):
        # SELECT ... FOR UPDATE: locks the row until the transaction ends
        return Product.objects.select_for_update().filter(pk=product_id).first()
```

The ORM details (`F()` expressions, `aggregate`, `select_for_update`) stay inside the repository. The service only sees `total_stock_value()` and `get_for_update()`.

### 5.4 The service receives repositories by constructor injection (`services/inventory_service.py`)

```python
class InventoryService:
    def __init__(self, category_repository: CategoryRepository,
                 supplier_repository: SupplierRepository,
                 product_repository: ProductRepository,
                 transaction_repository: TransactionRepository,
                 atomic=nullcontext):
        self.categories = category_repository
        self.suppliers = supplier_repository
        self.products = product_repository
        self.transactions = transaction_repository
        self._atomic = atomic
```

The type hints are the abstract interfaces. The service never knows which concrete implementation it received.

### 5.5 A business rule in the service

```python
def _record(self, product_id, transaction_type, quantity, delta, user, remarks):
    with self._atomic():
        product = self._require(self.products.get_for_update(product_id), "Product", product_id)
        new_quantity = product.quantity + delta
        if new_quantity < 0:
            raise InsufficientStockError(
                f"Insufficient stock for {product.name}: only {product.quantity} available, ...")
        self.products.update(product, {"quantity": new_quantity})
        return self.transactions.add({
            "product": product, "transaction_type": transaction_type,
            "quantity": quantity, "balance_after": new_quantity, ...
        })
```

```python
def delete_category(self, category_id):
    category = self.get_category(category_id)
    product_count = self.products.count_by_category(category_id)
    if product_count > 0:
        raise CategoryInUseError(f'Cannot delete category "{category.name}": ...')
    self.categories.delete(category)
```

### 5.6 Composition root (`services/__init__.py`)

```python
def get_inventory_service() -> InventoryService:
    from django.db import transaction
    from ..repositories import (DjangoCategoryRepository, DjangoProductRepository,
                                DjangoSupplierRepository, DjangoTransactionRepository)
    return InventoryService(
        category_repository=DjangoCategoryRepository(),
        supplier_repository=DjangoSupplierRepository(),
        product_repository=DjangoProductRepository(),
        transaction_repository=DjangoTransactionRepository(),
        atomic=transaction.atomic,
    )
```

This is the only place where the concrete Django repositories are chosen. To switch to a different store, such as a REST API or MongoDB, you would write new repository classes and change only this function.

### 5.7 Views talk to the service only (`views.py`)

```python
@login_required
def dashboard(request):
    stats = get_inventory_service().get_dashboard_stats()
    return render(request, "inventory/dashboard.html", {"stats": stats})

@login_required
def category_delete(request, pk):
    service = get_inventory_service()
    ...
    try:
        service.delete_category(pk)
    except CategoryInUseError as exc:
        messages.error(request, str(exc))
```

### 5.8 Proof of decoupling: tests with fake repositories (`tests/fakes.py`, `tests/test_services.py`)

```python
class FakeProductRepository(InMemoryRepository, ProductRepository):
    def get_low_stock(self):
        return [p for p in self.get_all() if p.quantity <= p.reorder_level]
    ...

class InventoryServiceTests(SimpleTestCase):          # SimpleTestCase = DB access forbidden
    def setUp(self):
        self.service = InventoryService(
            category_repository=FakeCategoryRepository(),
            supplier_repository=FakeSupplierRepository(),
            product_repository=FakeProductRepository(),
            transaction_repository=FakeTransactionRepository(),
        )

    def test_stock_out_below_zero_raises_error_and_changes_nothing(self):
        self.service.record_stock_in(self.product.id, 3)
        with self.assertRaises(InsufficientStockError):
            self.service.record_stock_out(self.product.id, 4)
        self.assertEqual(self.product.quantity, 3)
```

Django's `SimpleTestCase` raises an error on any database query. Because these tests pass, the service demonstrably contains no ORM calls.

### 5.9 Dashboard charts through the repositories

The dashboard's two Chart.js charts (stock per category and Stock In vs Stock Out for the last 7 days) follow the same rule: the aggregation queries are **new repository methods**, the service shapes the data for the charts, and the view only passes `stats` to the template.

**Interfaces** (`product_repository.py`, `transaction_repository.py`):

```python
class ProductRepository(BaseRepository[Any]):
    ...
    @abstractmethod
    def stock_by_category(self) -> list[dict]:
        """Total quantity on hand per category, largest first:
        ``[{"category": "Storage", "quantity": 120}, ...]``."""


class TransactionRepository(BaseRepository[Any]):
    ...
    @abstractmethod
    def daily_totals(self, days: int = 7) -> list[dict]:
        """Stock In / Stock Out quantities for each of the last ``days`` days
        (oldest first, today last, days without movement included as 0):
        ``[{"date": date, "stock_in": 10, "stock_out": 4}, ...]``."""
```

**Django implementations:** `values()` + `annotate(Sum())` for the group-by, and `TruncDate(..., tzinfo=Asia/Manila)` so that days follow local time:

```python
# DjangoProductRepository
def stock_by_category(self) -> list[dict]:
    rows = (
        Product.objects.values("category__name")
        .annotate(total=Sum("quantity"))
        .order_by("-total", "category__name")
    )
    return [{"category": r["category__name"], "quantity": r["total"] or 0} for r in rows]
```

```python
# DjangoTransactionRepository
def daily_totals(self, days: int = 7) -> list[dict]:
    tz = timezone.get_current_timezone()  # Asia/Manila
    today = timezone.localdate()
    start = today - timedelta(days=days - 1)
    rows = (
        StockTransaction.objects.filter(
            created_at__gte=datetime.combine(start, time.min, tzinfo=tz),
            transaction_type__in=[STOCK_IN, STOCK_OUT],
        )
        .annotate(day=TruncDate("created_at", tzinfo=tz))
        .values("day", "transaction_type")
        .annotate(total=Sum("quantity"))
        .order_by()
    )
    totals = {(r["day"], r["transaction_type"]): r["total"] for r in rows}
    result = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        result.append({
            "date": day,
            "stock_in": totals.get((day, STOCK_IN), 0),
            "stock_out": totals.get((day, STOCK_OUT), 0),
        })
    return result
```

**Service** (`inventory_service.py`). It turns repository rows into chart-ready lists and is used by `get_dashboard_stats()`:

```python
def get_stock_by_category(self) -> list[dict]:
    """Doughnut-chart data: quantity on hand per category (empty categories skipped)."""
    return [row for row in self.products.stock_by_category() if row["quantity"] > 0]

def get_stock_movement(self, days: int = 7) -> dict:
    """Bar-chart data: Stock In vs Stock Out per day for the last ``days`` days."""
    rows = self.transactions.daily_totals(days=days)
    return {
        "labels": [row["date"].strftime("%b %d") for row in rows],
        "stock_in": [row["stock_in"] for row in rows],
        "stock_out": [row["stock_out"] for row in rows],
    }
```

**Fakes and tests.** The in-memory fakes implement the same two methods, so the chart logic is unit-tested without a database:

```python
# FakeProductRepository
def stock_by_category(self):
    totals = defaultdict(int)
    for p in self.get_all():
        totals[p.category.name] += p.quantity
    rows = [{"category": name, "quantity": qty} for name, qty in totals.items()]
    return sorted(rows, key=lambda r: (-r["quantity"], r["category"]))

# FakeTransactionRepository
def daily_totals(self, days=7):
    start = date.today() - timedelta(days=days - 1)
    result = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        moves = [t for t in self.get_all() if t.created_at.date() == day]
        result.append({
            "date": day,
            "stock_in": sum(t.quantity for t in moves if t.transaction_type == "IN"),
            "stock_out": sum(t.quantity for t in moves if t.transaction_type == "OUT"),
        })
    return result
```

```python
def test_stock_movement_chart_data_for_last_7_days(self):
    self.service.record_stock_in(self.product.id, 10)
    self.service.record_stock_out(self.product.id, 3)
    self.service.record_adjustment(self.product.id, -1)  # adjustments are not charted
    chart = self.service.get_stock_movement(days=7)
    self.assertEqual(len(chart["labels"]), 7)
    self.assertEqual(chart["labels"][-1], date.today().strftime("%b %d"))
    self.assertEqual(chart["stock_in"], [0, 0, 0, 0, 0, 0, 10])
    self.assertEqual(chart["stock_out"], [0, 0, 0, 0, 0, 0, 3])
```

## 6. Architecture Diagram

### 6.1 Layered architecture

```mermaid
flowchart TD
    B[Browser] -->|HTTP| V["Views<br/>(views.py)"]
    V -->|calls| S["InventoryService<br/>(business rules)"]
    S -->|depends on abstractions| I["Repository interfaces<br/>CategoryRepository · SupplierRepository<br/>ProductRepository · TransactionRepository"]
    I -.implemented by.-> D["Django repositories<br/>DjangoCategoryRepository · DjangoSupplierRepository<br/>DjangoProductRepository · DjangoTransactionRepository"]
    I -.implemented by (tests).-> F["Fake in-memory repositories"]
    D -->|Django ORM| M["Models<br/>Category · Supplier · Product · StockTransaction"]
    M -->|SQL via psycopg| P[("PostgreSQL 16")]
    C["get_inventory_service()<br/>composition root"] -.injects Django repos.-> S
```

### 6.2 Class diagram

```mermaid
classDiagram
    class BaseRepository {
        <<abstract>>
        +get_by_id(id)
        +get_all()
        +add(data)
        +update(entity, data)
        +delete(entity)
    }
    class DjangoRepository {
        +model
        +get_queryset()
        +count()
    }
    class CategoryRepository {
        <<abstract>>
        +get_by_name(name)
        +count()
    }
    class SupplierRepository {
        <<abstract>>
        +get_by_name(name)
        +count()
    }
    class ProductRepository {
        <<abstract>>
        +search(query, category_id, low_stock_only)
        +get_low_stock()
        +total_stock_value()
        +get_for_update(id)
        +get_by_sku(sku)
        +count_by_category(category_id)
        +stock_by_category()
    }
    class TransactionRepository {
        <<abstract>>
        +get_recent(limit)
        +filter(product_id, type)
        +daily_totals(days)
    }
    class InventoryService {
        -categories: CategoryRepository
        -suppliers: SupplierRepository
        -products: ProductRepository
        -transactions: TransactionRepository
        +record_stock_in()
        +record_stock_out()
        +record_adjustment()
        +delete_category()
        +get_dashboard_stats()
        +get_stock_by_category()
        +get_stock_movement(days)
    }

    BaseRepository <|-- DjangoRepository
    BaseRepository <|-- CategoryRepository
    BaseRepository <|-- SupplierRepository
    BaseRepository <|-- ProductRepository
    BaseRepository <|-- TransactionRepository
    DjangoRepository <|-- DjangoCategoryRepository
    CategoryRepository <|-- DjangoCategoryRepository
    DjangoRepository <|-- DjangoSupplierRepository
    SupplierRepository <|-- DjangoSupplierRepository
    DjangoRepository <|-- DjangoProductRepository
    ProductRepository <|-- DjangoProductRepository
    DjangoRepository <|-- DjangoTransactionRepository
    TransactionRepository <|-- DjangoTransactionRepository
    InventoryService o-- CategoryRepository
    InventoryService o-- SupplierRepository
    InventoryService o-- ProductRepository
    InventoryService o-- TransactionRepository
```

## 7. Benefits and Limitations

### Benefits

- **Separation of concerns:** each layer has one job, so the code is easier to read, review, and grade.
- **Testability:** business rules are tested in milliseconds with fakes (`test_services.py`), with no database container required.
- **Single source of truth for queries:** query optimizations such as `select_related` and `annotate(Count(...))` are made once, in the repository.
- **Swappable persistence:** replacing PostgreSQL or the ORM affects only `repositories/` and `get_inventory_service()`.
- **Safer stock handling:** the atomic unit of work and row locking are enforced in one place, so no view can bypass them.
- **Dependency inversion (SOLID "D"):** high-level policy (`InventoryService`) depends on abstractions, not on low-level details.

### Limitations

- **More code and indirection:** an extra layer and an interface for each entity. For a very small CRUD app this can feel like boilerplate.
- **Leaky abstraction:** Django repositories return `QuerySet`s, which pagination and form drop-downs rely on. Callers could technically chain ORM methods on them, so the boundary is held by convention and code review.
- **Some Django features bypass it:** the Django admin and `ModelForm` uniqueness validation query models directly. That is acceptable, but they sit outside the pattern.
- **Fakes must be maintained:** whenever a repository interface gains a method, the fake has to implement it too. The abstract base classes enforce this, since a missing method fails at instantiation.
- **Learning curve:** developers used to "fat models / fat views" in Django need to learn where code belongs.
