"""Product — the normalised product representation returned to callers."""

from pydantic import BaseModel, Field, HttpUrl


class Product(BaseModel):
    """Normalised product representation returned by any provider.

    All provider-specific response shapes are mapped to this model so the
    rest of the application remains provider-agnostic.
    """

    id: str = Field(
        description="Provider-specific unique product identifier (e.g. Walmart itemId).",
    )
    name: str = Field(
        description="Display name of the product as returned by the provider.",
    )
    price: float | None = Field(
        default=None,
        description="Sale price in the currency specified by the `currency` field. null if unavailable.",
    )
    currency: str = Field(
        default="USD",
        description="ISO 4217 currency code for the price (e.g. 'USD').",
    )
    url: HttpUrl | None = Field(
        default=None,
        description="Direct product page URL on the provider's website.",
    )
    image_url: HttpUrl | None = Field(
        default=None,
        description="URL of the product's primary image.",
    )
    source: str = Field(
        description="Provider identifier (e.g. 'walmart'). Useful for attribution and deduplication.",
    )
    category: str | None = Field(
        default=None,
        description=(
            "Product category derived from the LLM-identified product_type of the SearchObject "
            "used to find this item (e.g. 'electronic hand warmer', 'thermal gloves'). "
            "Useful for grouping results by intent when multiple product alternatives were searched."
        ),
    )
    common: bool = Field(
        default=False,
        description="True for the first (most relevant) product in its category, false for the rest.",
    )
