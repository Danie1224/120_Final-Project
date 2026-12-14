"""Stock-transaction repository: abstract interface + Django ORM implementation."""
from abc import abstractmethod
from typing import Any, Iterable, Optional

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
