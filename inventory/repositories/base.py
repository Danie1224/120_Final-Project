"""
Repository Pattern: base abstractions
=====================================

A *repository* sits between the business logic (``InventoryService``) and the
data source (Django ORM / PostgreSQL). It behaves like an in-memory collection
of domain objects: callers ask it to *get*, *add*, *update* or *delete*
entities and never care **how** the data is stored.

This module defines two layers:

``BaseRepository`` (abstract interface)
    The contract every repository must fulfil. It is a pure Python ``ABC`` and
    has **no Django dependency**, so the service layer can be tested with
    simple in-memory fakes (see ``inventory/tests/test_services.py``).

``DjangoRepository`` (concrete base)
    A reusable implementation of the generic CRUD methods on top of a Django
    model. Concrete repositories (``DjangoProductRepository`` and others)
    inherit from it **and** from their entity-specific abstract interface.

Rule of this codebase: *every Django ORM query lives inside
``inventory/repositories/``*. Views and services never call
``Model.objects`` directly.
"""
from abc import ABC, abstractmethod
from typing import Any, Generic, Iterable, Optional, TypeVar

T = TypeVar("T")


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

    @abstractmethod
    def update(self, entity: T, data: dict[str, Any]) -> T:
        """Apply ``data`` to ``entity``, persist it and return it."""

    @abstractmethod
    def delete(self, entity: T) -> None:
        """Remove ``entity`` from the store."""


class DjangoRepository(BaseRepository[T]):
    """Generic Django ORM implementation of :class:`BaseRepository`.

    Subclasses set ``model`` and may override :meth:`get_queryset` to add
    ``select_related`` / annotations.
    """

    model: Any = None

    def get_queryset(self):
        return self.model.objects.all()

    def get_by_id(self, entity_id: int) -> Optional[T]:
        return self.get_queryset().filter(pk=entity_id).first()

    def get_all(self):
        return self.get_queryset()

    def add(self, data: dict[str, Any]) -> T:
        return self.model.objects.create(**data)

    def update(self, entity: T, data: dict[str, Any]) -> T:
        for field, value in data.items():
            setattr(entity, field, value)
        entity.save()
        return entity

    def delete(self, entity: T) -> None:
        entity.delete()

    def count(self) -> int:
        return self.model.objects.count()
