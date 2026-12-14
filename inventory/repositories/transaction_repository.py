"""Stock-transaction repository: abstract interface + Django ORM implementation."""
from abc import abstractmethod
from datetime import datetime, time, timedelta
from typing import Any, Iterable, Optional

from django.db.models import Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from ..constants import STOCK_IN, STOCK_OUT
from ..models import StockTransaction
from .base import BaseRepository, DjangoRepository


class TransactionRepository(BaseRepository[Any]):
    """Contract for recording and querying stock movements."""

    @abstractmethod
    def get_recent(self, limit: int = 10) -> Iterable[Any]:
        """The ``limit`` most recent transactions, newest first."""

    @abstractmethod
    def filter(self, product_id: Optional[int] = None, transaction_type: Optional[str] = None) -> Iterable[Any]:
        """Transactions, optionally narrowed by product and/or type."""

    @abstractmethod
    def count(self) -> int:
        """Total number of transactions."""

    @abstractmethod
    def daily_totals(self, days: int = 7) -> list[dict]:
        """Stock In / Stock Out quantities for each of the last ``days`` days
        (oldest first, today last, days without movement included as 0):
        ``[{"date": date, "stock_in": 10, "stock_out": 4}, ...]``."""


class DjangoTransactionRepository(DjangoRepository[StockTransaction], TransactionRepository):
    model = StockTransaction

    def get_queryset(self):
        return StockTransaction.objects.select_related("product", "performed_by").order_by("-created_at", "-id")

    def get_recent(self, limit: int = 10):
        return self.get_queryset()[:limit]

    def filter(self, product_id: Optional[int] = None, transaction_type: Optional[str] = None):
        qs = self.get_queryset()
        if product_id:
            qs = qs.filter(product_id=product_id)
        if transaction_type:
            qs = qs.filter(transaction_type=transaction_type)
        return qs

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
