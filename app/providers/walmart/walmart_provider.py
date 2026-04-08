import httpx

from app.models.product import Product
from app.models.search_object import SearchObject
from app.providers.base import BaseProductProvider
from app.providers.walmart.auth import WalmartAuth

_WALMART_SEARCH_URL = "https://developer.api.walmart.com/api-proxy/service/affil/product/v2/search"


class WalmartProvider(BaseProductProvider):
    """Product provider that queries the Walmart Affiliate Search API.

    Reference: https://www.walmart.io/docs/affiliates/v1/search
    """

    def __init__(self, auth: WalmartAuth | None = None) -> None:
        self._auth = auth or WalmartAuth()

    async def search(self, search_object: SearchObject) -> list[Product]:
        """Call the Walmart search endpoint and return normalised products."""
        params: dict[str, str | int] = {
            "query": search_object.query,
            "numItems": search_object.max_results,
            "format": "json",
            "facet": "on",
        }

        # Append facet filters only when the LLM extracted a value
        facet_filters: list[str] = []
        # if search_object.color:
        #     facet_filters.append(f"color:{search_object.color}")
        # if search_object.brand:
        #     facet_filters.append(f"brand:{search_object.brand}")

        # Walmart accepts repeated facet.filter query params; httpx handles lists
        # if facet_filters:
        #     params["facet.filter"] = facet_filters  # type: ignore[assignment]

        headers = {
            **self._auth.get_headers(),
            "Accept": "application/json",
        }

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(_WALMART_SEARCH_URL, params=params, headers=headers)
            response.raise_for_status()
            return self._parse_response(response.json(), category=search_object.product_type)

    @staticmethod
    def _parse_response(data: dict, *, category: str | None = None) -> list[Product]:
        """Map the Walmart API JSON response to a list of Product models.

        Args:
            data:     Raw JSON response from the Walmart API.
            category: The product_type from the SearchObject; stored on each
                      Product so callers can group results by search intent.
        """
        items: list[dict] = data.get("items", [])
        products: list[Product] = []

        for item in items:
            products.append(
                Product(
                    id=str(item.get("itemId", "")),
                    name=item.get("name", ""),
                    price=item.get("salePrice") or item.get("msrp"),
                    url=item.get("productUrl"),
                    image_url=item.get("largeImage") or item.get("thumbnailImage"),
                    source="walmart",
                    category=category,
                )
            )

        return products
