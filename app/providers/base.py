from abc import ABC, abstractmethod

from app.models.product import Product
from app.models.search_object import SearchObject


class BaseProductProvider(ABC):
    """Abstract base class for all product providers.

    Each concrete provider must implement the `search` method, making it
    trivial to add new providers (Open/Closed Principle).
    """

    @abstractmethod
    async def search(self, search_object: SearchObject) -> list[Product]:
        """Fetch products from the provider matching the given search object."""
        ...
