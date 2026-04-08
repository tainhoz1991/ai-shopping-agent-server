from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import router as api_router


def create_app() -> FastAPI:
    """Application factory — creates and configures the FastAPI instance."""
    application = FastAPI(
        title="AI Shopping Agent",
        description="Search for products across multiple providers via a single API.",
        version="0.1.0",
    )

    # Allow all cross-origin requests (handles browser preflight OPTIONS calls)
    application.add_middleware(  # type: ignore[arg-type]
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(api_router)

    return application


app = create_app()
