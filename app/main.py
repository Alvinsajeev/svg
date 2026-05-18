"""FastAPI application entry point for the SVG editor API."""

from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from app.routers import svg

app = FastAPI(
    title="SVG Editor API",
    description="REST API for applying common edits to SVG documents.",
    version="1.0.0",
)

app.include_router(svg.router)


@app.get("/", include_in_schema=False)
async def root() -> RedirectResponse:
    """Send browsers to the interactive API docs."""
    return RedirectResponse(url="/docs")


@app.get("/health", tags=["meta"])
async def health() -> dict[str, str]:
    """Simple liveness probe."""
    return {"status": "ok"}
