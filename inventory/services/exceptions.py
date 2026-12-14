"""Business-rule errors raised by the service layer (framework independent)."""


class InventoryError(Exception):
    """Base class for all inventory business-rule violations."""


class NotFoundError(InventoryError):
    """The requested entity does not exist."""


class InsufficientStockError(InventoryError):
    """A stock movement would make the quantity negative."""


class CategoryInUseError(InventoryError):
    """A category cannot be deleted while products still reference it."""


class InvalidQuantityError(InventoryError):
    """The quantity supplied for a stock movement is not valid."""
