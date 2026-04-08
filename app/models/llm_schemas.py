"""Pydantic schemas that model the LLM's structured output.

These are **internal** contracts between the LLM and QueryParserService.
They are intentionally lean — only the fields the LLM is asked to produce.
"""

from pydantic import BaseModel, Field


class ParsedProductItem(BaseModel):
    """A single product alternative that could satisfy the user's shopping intent.

    The LLM returns a list of these, covering every distinct product category
    that might meet the user's described need (e.g. "keep hands warm" →
    thermal gloves, electronic hand warmer, chemical heat pack, heated mittens …).
    """

    product_type: str = Field(
        description=(
            "Core product category specific enough to be a useful search term. "
            "Use descriptive noun phrases (e.g. 'electronic hand warmer', "
            "'chemical heat pack', 'thermal gloves'). Must be a real product "
            "category available in the US retail market."
        ),
    )
    description: str = Field(
        description=(
            "A short 1-2 sentence description of this product category explaining "
            "what it is and why it could satisfy the user's need "
            "(e.g. 'Rechargeable electric warmers that fit in your pocket and provide "
            "hours of consistent heat for outdoor activities.')."
        ),
    )
    product_name: str | None = Field(
        default=None,
        description=(
            "Specific model or product name only when the user explicitly mentions one "
            "(e.g. 'Zippo Hand Warmer', 'HeatMax ToastieToes'). null otherwise."
        ),
    )
    color: str | None = Field(
        default=None,
        description=(
            "Simple lowercase English color name only when the user specifies a color "
            "(e.g. 'black', 'red', 'navy blue'). null if no color preference stated."
        ),
    )
    brand: str | None = Field(
        default=None,
        description=(
            "Brand name only when the user explicitly mentions a brand "
            "(e.g. 'Nike', 'Zippo', 'HotHands'). null if no brand preference stated."
        ),
    )


class ParsedIntentResponse(BaseModel):
    """Top-level structured response returned by the LLM for a shopping query.

    Contains a plain-language summary of the user's intent and an exhaustive
    list of product alternatives that could satisfy it.
    """

    intent_summary: str = Field(
        description=(
            "One short sentence describing what the user wants in plain English "
            "(e.g. 'User wants a way to keep their hands warm outdoors')."
        ),
    )
    products: list[ParsedProductItem] = Field(
        description=(
            "All distinct product types that could satisfy the user's intent. "
            "Must contain at least 2 and at most 6 alternatives. Each entry must be "
            "a genuinely different product category, not a color or size variant of "
            "the same item."
        ),
    )
