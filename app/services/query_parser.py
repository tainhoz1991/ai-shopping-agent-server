"""QueryParserService — converts a raw user query into structured search objects.

The LLM is asked to enumerate ALL product types that could satisfy the user's
intent (not just the most obvious one).  Each alternative becomes its own
SearchObject so the search layer can fan them out in parallel.
"""

import logging

from openai import OpenAI

from app.core.llm_client import LLMClientFactory
from app.models.llm_schemas import ParsedIntentResponse, ParsedProductItem
from app.models.search_object import SearchObject

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
You are a US retail shopping assistant.

Your ONLY job: Given the customer's natural language description of what they want, \
identify EVERY distinct type of physical product that could satisfy their need.

RULES:
1. Think broadly — consider all different approaches to solving the same problem.
   Example: "keep hands warm" → thermal gloves, electronic hand warmer, \
chemical heat pack, heated gloves, hand warmer mittens, fleece gloves.
2. Only suggest products that are commonly sold in US retail stores or online \
   (Walmart, Amazon, Target, etc.).
3. Return 2 to 6 product alternatives. Each must be a genuinely different \
   product category — NOT a size, colour, or style variant of the same item.
4. product_type must be descriptive enough to be a good search query \
   (e.g. "electronic hand warmer", not just "warmer").
5. Set product_name only when the user explicitly names a specific model \
   (e.g. "Zippo Hand Warmer"). Otherwise null.
6. Set color only when the user explicitly states a colour preference. \
   Use simple lowercase English (e.g. "black"). Otherwise null.
7. Set brand only when the user explicitly names a brand (e.g. "HotHands"). \
   Otherwise null.
8. For each product alternative, write a short 1-2 sentence description \
   explaining what it is and why it could satisfy the user's need.
9. Respond with NOTHING but a single valid JSON object — no markdown, \
   no explanation, no extra text.\
"""

_USER_PROMPT_TEMPLATE = """\
Customer request: {user_query}\
"""


class QueryParserService:
    """Transforms a raw user input string into a list of SearchObjects.

    Calls an OpenAI-compatible LLM (Gemini by default) with structured outputs
    to enumerate all product alternatives matching the user's intent.  Each
    alternative is converted into its own SearchObject so providers can search
    for them in parallel.

    Args:
        client: An ``OpenAI`` instance pointed at the desired provider.
        model:  The model name to use for completions.

    If neither is supplied the factory default (Gemini ``gemini-2.0-flash``) is used.
    """

    MAX_QUERY_LENGTH = 300

    def __init__(self, client: OpenAI | None = None, model: str | None = None) -> None:
        default_client, default_model = LLMClientFactory.openai()
        self._client = client or default_client
        self._model = model or default_model

    async def parse(self, raw_input: str, max_results: int = 10) -> list[SearchObject]:
        """Validate *raw_input*, call the LLM, and return one SearchObject per product alternative.

        Args:
            raw_input:   The user-provided search string (≤ 300 characters).
            max_results: How many results each provider should return per alternative.

        Returns:
            A list of SearchObjects, one per distinct product type identified by the LLM.
            Never empty — falls back to a single SearchObject from the raw query on failure.

        Raises:
            ValueError: If *raw_input* is empty or exceeds the character limit.
        """
        cleaned = raw_input.strip()

        if not cleaned:
            raise ValueError("Search query must not be empty.")

        if len(cleaned) > self.MAX_QUERY_LENGTH:
            raise ValueError(
                f"Search query must be at most {self.MAX_QUERY_LENGTH} characters "
                f"(got {len(cleaned)})."
            )

        intent = await self._call_llm(self._client, self._model, cleaned)
        return self._build_search_objects(cleaned, intent, max_results)

    # ── LLM call ──────────────────────────────────────────────────────────────

    @staticmethod
    async def _call_llm(
        client: OpenAI,
        model: str,
        user_query: str,
    ) -> ParsedIntentResponse:
        """Call the LLM and return a ParsedIntentResponse with all product alternatives.

        Uses the OpenAI SDK's ``chat.completions.parse`` for structured output
        deserialization directly into the Pydantic model.

        Falls back to a single-product response wrapping the raw query on any
        error so the caller always receives at least one usable SearchObject.

        Args:
            client:     An ``OpenAI`` client pointing at any compatible provider.
            model:      Model identifier string (e.g. ``"gemini-2.0-flash"``).
            user_query: The cleaned user search string.
        """
        try:
            logger.debug("Calling LLM (model=%s) for query: %r", model, user_query)
            result = client.chat.completions.parse(
                model=model,
                messages=[
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": _USER_PROMPT_TEMPLATE.format(user_query=user_query)},
                ],
                response_format=ParsedIntentResponse,
            )
            intent: ParsedIntentResponse = result.choices[0].message.parsed
            logger.debug(
                "LLM identified %d product alternative(s) for %r: %s",
                len(intent.products),
                user_query,
                [p.product_type for p in intent.products],
            )
            return intent
        except Exception as exc:  # noqa: BLE001
            logger.warning("LLM call failed, falling back to plain query. Reason: %s", exc)
            return ParsedIntentResponse(
                intent_summary=user_query,
                products=[ParsedProductItem(product_type=user_query)],
            )

    # ── Mapping ───────────────────────────────────────────────────────────────

    @staticmethod
    def _build_search_objects(
        raw_query: str,
        intent: ParsedIntentResponse,
        max_results: int,
    ) -> list[SearchObject]:
        """Convert each ParsedProductItem into a SearchObject with a constructed query string.

        Args:
            raw_query:   Original user input used as fallback query.
            intent:      Structured LLM output with product alternatives.
            max_results: Passed through to each SearchObject.
        """
        if not intent.products:
            return [SearchObject(query=raw_query, max_results=max_results)]

        return [
            SearchObject(
                query=_build_query(item) or raw_query,
                max_results=max_results,
                product_type=item.product_type,
                description=item.description,
                product_name=item.product_name,
                brand=item.brand,
                color=item.color,
            )
            for item in intent.products
        ]


def _build_query(item: ParsedProductItem) -> str:
    """Construct a compact search query string from a ParsedProductItem.

    Priority order: brand → product_name (when distinct from product_type)
    → product_type → color.  Fields are joined with spaces.
    """
    parts: list[str] = []

    if item.brand:
        parts.append(item.brand)

    if item.product_name and item.product_name.lower() != (item.product_type or "").lower():
        parts.append(item.product_name)

    if item.product_type:
        parts.append(item.product_type)

    if item.color:
        parts.append(item.color)

    return " ".join(parts).strip()
