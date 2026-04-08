from fastapi import FastAPI

from app import app as shopping_app

# Re-export the app so uvicorn can discover it as "main:app"
app: FastAPI = shopping_app


@app.get("/health", tags=["health"])
def health_check() -> dict:
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
