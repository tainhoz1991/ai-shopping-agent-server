"""ProductSearchService — orchestrates searches across all providers for all product alternatives."""

import asyncio
import logging

from app.models.product import Product
from app.models.search_object import SearchObject
from app.providers.base import BaseProductProvider

logger = logging.getLogger(__name__)


class ProductSearchService:
    """Orchestrates product searches across multiple providers and multiple search objects.

    Accepts a list of SearchObjects (one per product alternative) and fans out
    calls to every provider concurrently.  Results are aggregated and
    deduplicated by (source, id) so the same physical item is not returned twice
    even if it appears under different product-type queries.

    Providers are injected via the constructor (Dependency Inversion Principle),
    making it easy to add, remove, or mock providers without changing this class.
    """

    def __init__(self, providers: list[BaseProductProvider]) -> None:
        self._providers = providers

    async def search(self, search_objects: list[SearchObject]) -> list[Product]:
        """Fan out searches to all providers for every product alternative concurrently.

        Failures in individual (provider, search_object) pairs are logged but
        do not abort the overall request — partial results are still returned.

        Args:
            search_objects: One SearchObject per product alternative produced
                            by QueryParserService.

        Returns:
            Deduplicated list of Products aggregated from all providers.
        """
        tasks = [
            provider.search(so)
            for so in search_objects
            for provider in self._providers
        ]
        task_labels = [
            (type(provider).__name__, so.query)
            for so in search_objects
            for provider in self._providers
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        seen: set[tuple[str, str]] = set()
        products: list[Product] = []

        for (provider_name, query), result in zip(task_labels, results):
            if isinstance(result, Exception):
                logger.warning(
                    "Provider %s failed for query %r: %s",
                    provider_name,
                    query,
                    result,
                )
            else:
                for product in result:  # type: ignore[union-attr]
                    key = (product.source, product.id)
                    if key not in seen:
                        seen.add(key)
                        products.append(product)

        return products
