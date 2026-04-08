# AI Shopping Agent

A FastAPI service that accepts a natural-language product search query and returns a unified list of products sourced from multiple external providers (currently Walmart). The codebase follows a strict layered architecture and adheres to **SOLID**, **DRY**, and **KISS** principles.

---

## Table of Contents

- [Project Structure](#project-structure)
- [Architecture Overview](#architecture-overview)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Environment Variables](#environment-variables)
- [Running the Server](#running-the-server)
- [API Reference](#api-reference)
  - [GET /health](#get-health)
  - [POST /api/v1/search](#post-apiv1search)
- [CORS](#cors)
- [Error Responses](#error-responses)
- [Adding a New Provider](#adding-a-new-provider)
- [Dependencies](#dependencies)

---

## Project Structure

```
ai-shopping-agent/
├── .env                                  # Runtime secrets (do NOT commit)
├── .env.example                          # Secrets template (safe to commit)
├── id_rsa                                # Walmart RSA private key (do NOT commit)
├── main.py                               # Uvicorn entry-point + /health route
├── smoke_test.py                         # Quick wiring verification script
├── pyproject.toml                        # Project metadata & dependencies (uv)
└── app/
    ├── __init__.py                       # create_app() factory, mounts all routers
    ├── core/
    │   └── config.py                     # Pydantic-settings Settings singleton
    ├── models/
    │   ├── search_object.py              # SearchObject – internal parsed query
    │   └── product.py                    # Product – normalised output shape
    ├── services/
    │   ├── query_parser.py               # Raw string → SearchObject
    │   └── product_search_service.py     # Fan-out to all providers concurrently
    ├── providers/
    │   ├── base.py                       # Abstract BaseProductProvider
    │   └── walmart/
    │       ├── auth.py                   # RSA-SHA256 signing → WM_* headers
    │       └── walmart_provider.py       # Walmart Affiliate Search API client
    └── api/
        └── v1/
            └── search.py                 # POST /api/v1/search controller
```

---

## Architecture Overview

```
HTTP Request
    │
    ▼
Controller  (app/api/v1/search.py)
    │  validates & deserialises request body
    ▼
QueryParserService  (app/services/query_parser.py)
    │  strips whitespace, enforces 300-char limit
    │  returns SearchObject
    ▼
ProductSearchService  (app/services/product_search_service.py)
    │  fans out concurrently to all registered providers
    │  aggregates results; failed providers are logged, not fatal
    ▼
BaseProductProvider  (app/providers/base.py)
    │
    ├─► WalmartProvider  (app/providers/walmart/walmart_provider.py)
    │       │  builds auth headers via WalmartAuth
    │       │  calls Walmart Affiliate API
    │       └─► list[Product]
    │
    └─► (future providers …)
    │
    ▼
SearchResponse  ──►  HTTP Response (JSON)
```

---

## Prerequisites

| Tool | Version |
|------|---------|
| Python | ≥ 3.14 |
| [uv](https://docs.astral.sh/uv/) | any recent |

---

## Installation

```bash
# 1. Clone the repository
git clone <repo-url>
cd ai-shopping-agent

# 2. Install all dependencies (creates .venv automatically)
uv sync

# 3. Copy the secrets template and fill in your values
copy .env.example .env
```

---

## Environment Variables

All secrets are loaded from a `.env` file in the project root. **Never commit `.env` or `id_rsa` to version control.**

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `WALMART_CONSUMER_ID` | **Yes** | — | Your Walmart Open API Consumer ID (UUID) |
| `WALMART_KEY_VERSION` | No | `1` | Key version used when generating the auth signature |
| `WALMART_PRIVATE_KEY_PATH` | No | `id_rsa` | Path to the RSA private key file (PEM format) |
| `GEMINI_API_KEY` | **Yes** | — | Google Gemini API key used by `QueryParserService` |
| `GEMINI_BASE_URL` | No | `https://generativelanguage.googleapis.com/v1beta/openai/` | Gemini OpenAI-compatible base URL |
| `GEMINI_MODEL` | No | `gemini-2.0-flash` | Gemini model name to use for query parsing |

### `.env.example`

```dotenv
# Walmart Affiliate API credentials
WALMART_CONSUMER_ID=your-consumer-id-here
WALMART_KEY_VERSION=1
WALMART_PRIVATE_KEY_PATH=id_rsa

# Gemini LLM (used by QueryParserService)
GEMINI_API_KEY=your-gemini-api-key-here
GEMINI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
# GEMINI_MODEL=gemini-2.0-flash
```

---

## Running the Server

```bash
# Development — auto-reloads on file changes
uv run uvicorn main:app --reload --host 127.0.0.1 --port 8000

# Production
uv run uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```

Interactive API docs are available at:
- **Swagger UI** → http://127.0.0.1:8000/docs
- **ReDoc** → http://127.0.0.1:8000/redoc

---

## API Reference

### GET /health

Lightweight liveness probe. Returns immediately without touching any external service.

| Property | Value |
|----------|-------|
| **Method** | `GET` |
| **Path** | `/health` |
| **Auth** | None |
| **Request body** | None |
| **Query params** | None |

#### Response `200 OK`

```json
{
  "status": "ok"
}
```

#### Example

```bash
curl http://127.0.0.1:8000/health
```

---

### POST /api/v1/search

Accepts a product search query, normalises it, queries all configured providers concurrently, and returns the aggregated list of products.

| Property | Value |
|----------|-------|
| **Method** | `POST` |
| **Path** | `/api/v1/search` |
| **Auth** | None (public) |
| **Content-Type** | `application/json` |

#### Request Body

```json
{
  "query": "red Nike running shoes under $100",
  "max_results": 10
}
```

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| `query` | `string` | **Yes** | min 1 char, max 300 chars | Natural-language product search query |
| `max_results` | `integer` | No | min `1`, max `50`, default `10` | Maximum number of results to request from each provider |

#### How the query is processed

1. The raw `query` string is sent to **Gemini (`gemini-2.0-flash`)** which extracts structured intent:

| Extracted field | Example | Used for |
|-----------------|---------|----------|
| `search_query_suggestion` | `"Nike red running shoes"` | Replaces `query` as the Walmart search term |
| `brand` | `"Nike"` | Appended as `facet.filter=brand:Nike` |
| `color` | `"red"` | Appended as `facet.filter=color:red` |
| `price.max` | `100` | Available on `SearchObject` for future price filtering |
| `product_type` | `"running shoes"` | Available for display / downstream filtering |
| `extra_keywords` | `["men", "size 10"]` | Available for downstream use |
| `confidence` | `85` | Returned in response for transparency |

2. If Gemini is unavailable (rate-limit, network error, etc.) the system **falls back gracefully** to the original raw query string — no error is returned to the caller.

#### Response `200 OK`

```json
{
  "query": "Nike red running shoes",
  "total": 2,
  "products": [
    {
      "id": "987654321",
      "name": "Nike Air Zoom Pegasus 40 Men's Running Shoes Red",
      "price": 89.99,
      "currency": "USD",
      "url": "https://www.walmart.com/ip/Nike-Air-Zoom-Pegasus-40/987654321",
      "image_url": "https://i5.walmartimages.com/asr/987654321.jpg",
      "source": "walmart"
    },
    {
      "id": "123456789",
      "name": "Nike Revolution 6 Men's Road Running Shoes Red/Black",
      "price": 64.99,
      "currency": "USD",
      "url": "https://www.walmart.com/ip/Nike-Revolution-6/123456789",
      "image_url": "https://i5.walmartimages.com/asr/123456789.jpg",
      "source": "walmart"
    }
  ]
}
```

#### Response Fields

| Field | Type | Always present | Description |
|-------|------|----------------|-------------|
| `query` | `string` | Yes | The normalised query that was actually searched |
| `total` | `integer` | Yes | Total number of products returned across all providers |
| `products` | `array[Product]` | Yes | Aggregated product list (may be empty `[]`) |

#### Product Object

| Field | Type | Nullable | Description |
|-------|------|----------|-------------|
| `id` | `string` | No | Provider-specific item identifier |
| `name` | `string` | No | Product display name |
| `price` | `number` | Yes | Sale price (falls back to MSRP if sale price unavailable) |
| `currency` | `string` | No | ISO 4217 currency code — always `"USD"` currently |
| `url` | `string` | Yes | Direct product page URL |
| `image_url` | `string` | Yes | Product image URL (large, falls back to thumbnail) |
| `source` | `string` | No | Provider name, e.g. `"walmart"` |

#### Example

```bash
curl -X POST http://127.0.0.1:8000/api/v1/search \
  -H "Content-Type: application/json" \
  -d '{"query": "wireless headphones", "max_results": 5}'
```

---

## CORS

### Why your frontend got `405 Method Not Allowed` on OPTIONS

Browsers enforce the **Cross-Origin Resource Sharing (CORS)** policy. Before sending any cross-origin `POST` / `PUT` / `DELETE` request, the browser automatically fires a **preflight** `OPTIONS` request to check whether the server allows cross-origin calls:

```
OPTIONS /api/v1/search HTTP/1.1
Origin: http://localhost:3000
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
```

Without CORS middleware, FastAPI has no route registered for `OPTIONS /api/v1/search`, so it returns **`405 Method Not Allowed`**. The browser then blocks the real `POST` entirely.

### Fix applied

`CORSMiddleware` is registered in `app/__init__.py` **before** any router is mounted:

```python
from fastapi.middleware.cors import CORSMiddleware

application.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # all origins allowed
    allow_methods=["*"],   # GET, POST, OPTIONS, …
    allow_headers=["*"],   # Content-Type, Authorization, …
)
```

The middleware intercepts every `OPTIONS` preflight and responds with the appropriate `Access-Control-Allow-*` headers — the browser's check passes and the real `POST` proceeds normally.

> **Note:** `allow_origins=["*"]` is suitable for development and public APIs. For production deployments with authentication cookies or sensitive data, replace `"*"` with an explicit list of trusted origins:
> ```python
> allow_origins=["https://your-frontend.com", "https://app.yourdomain.com"],
> allow_credentials=True,
> ```

---

## Error Responses

All errors follow the standard FastAPI/Pydantic error envelope.

### `422 Unprocessable Entity`

Returned when request validation fails — either by Pydantic (schema violation) or by `QueryParserService` (empty string after stripping whitespace, or input exceeds 300 characters).

```json
{
  "detail": "Search query must not be empty."
}
```

```json
{
  "detail": [
    {
      "type": "string_too_long",
      "loc": ["body", "query"],
      "msg": "String should have at most 300 characters",
      "input": "...",
      "ctx": {"max_length": 300}
    }
  ]
}
```

### `500 Internal Server Error`

Returned when an unexpected error occurs. Individual provider failures (e.g. Walmart API is down) are **not** fatal — they are logged as warnings and the request continues with results from remaining providers.

---

## Adding a New Provider

1. Create `app/providers/<name>/<name>_provider.py` and subclass `BaseProductProvider`:

```python
from app.models.product import Product
from app.models.search_object import SearchObject
from app.providers.base import BaseProductProvider

class AmazonProvider(BaseProductProvider):
    async def search(self, search_object: SearchObject) -> list[Product]:
        # call Amazon API, map to Product, return list
        ...
```

2. Register the new provider in `app/api/v1/search.py` inside `get_product_search_service()`:

```python
from app.providers.amazon.amazon_provider import AmazonProvider

def get_product_search_service() -> ProductSearchService:
    providers = [WalmartProvider(), AmazonProvider()]
    return ProductSearchService(providers)
```

No other files need to change.

---

## Dependencies

| Package | Purpose |
|---------|---------|
| `fastapi` | Web framework & OpenAPI generation |
| `uvicorn[standard]` | ASGI server |
| `pydantic-settings` | Environment variable / `.env` loading |
| `httpx` | Async HTTP client for provider API calls and Gemini requests |
| `cryptography` | RSA-SHA256 signing for Walmart authentication |
| `python-dotenv` | `.env` file support |
| `google-generativeai` | Gemini SDK (transitive; API called via OpenAI-compatible HTTP) |
