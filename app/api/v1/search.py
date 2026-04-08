"""Search API endpoint — accepts a natural language query and returns matched products."""

from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.models.product import Product
from app.services.product_search_service import ProductSearchService
from app.services.query_parser import QueryParserService

router = APIRouter(prefix="/search", tags=["search"])


# ── Request / Response schemas ────────────────────────────────────────────────

class SearchRequest(BaseModel):
    """Body accepted by the search endpoint."""

    query: str = Field(
        ...,
        min_length=1,
        max_length=300,
        description="Natural language product search query (max 300 characters)",
        examples=["I want something to keep my hands warm"],
    )
    max_results: int = Field(
        default=10,
        ge=1,
        le=50,
        description="Maximum number of results to return per product alternative",
    )


class ProductCategory(BaseModel):
    """A group of products belonging to one LLM-identified product alternative."""

    category_name: str = Field(description="The product type used as the search term for this category.")
    category_description: str = Field(description="Short LLM-generated description of this product category.")
    total: int = Field(description="Number of products in this category.")
    products: list[Product] = Field(description="Products found for this category.")


class SearchResponse(BaseModel):
    """Envelope returned by the search endpoint."""

    query: str = Field(description="The original query submitted by the user.")
    total_product: int = Field(description="Total number of deduplicated products across all categories.")
    categories: list[ProductCategory] = Field(description="Products grouped by LLM-identified product alternative.")


# ── Dependency providers ──────────────────────────────────────────────────────

def get_query_parser() -> QueryParserService:
    return QueryParserService()


def get_product_search_service() -> ProductSearchService:
    from app.providers.walmart.walmart_provider import WalmartProvider

    providers = [WalmartProvider()]
    return ProductSearchService(providers)


# ── Route ─────────────────────────────────────────────────────────────────────

@router.post(
    "",
    response_model=SearchResponse,
    summary="Search for products",
    description=(
        "Accepts a natural language search query (≤ 300 characters). "
        "The LLM identifies all product types that could match the intent, "
        "then searches each provider for every alternative in parallel. "
        "Results are deduplicated and returned as a single flat list."
    ),
)
async def search_products(
    body: SearchRequest,
    parser: QueryParserService = Depends(get_query_parser),
    search_service: ProductSearchService = Depends(get_product_search_service),
) -> SearchResponse:
    """Controller: validate → parse (multi-product) → search → respond."""
    try:
        search_objects = await parser.parse(body.query, max_results=body.max_results)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    products = await search_service.search(search_objects)

    # Build a description lookup keyed by product_type
    desc_by_type: dict[str, str] = {
        so.product_type: so.description or ""
        for so in search_objects
        if so.product_type
    }

    # Group products by category (product_type), preserving LLM order
    grouped: dict[str, list[Product]] = defaultdict(list)
    for product in products:
        key = product.category or ""
        grouped[key].append(product)

    # Mark the first product in each category as common=True
    categories: list[ProductCategory] = []
    for so in search_objects:
        key = so.product_type or ""
        cat_products = grouped.get(key, [])
        for i, p in enumerate(cat_products):
            p.common = i == 0
        categories.append(
            ProductCategory(
                category_name=so.product_type or key,
                category_description=desc_by_type.get(key, ""),
                total=len(cat_products),
                products=cat_products,
            )
        )

    return SearchResponse(
        query=body.query,
        total_product=len(products),
        categories=categories,
    )
