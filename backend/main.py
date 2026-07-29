"""
FastAPI Application — Entry Point

Configures CORS, lifespan events, static file serving, and route registration.
Run with: python -m uvicorn backend.main:app --reload --port 8000
"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.config.settings import get_settings
from backend.database.connection import init_db, close_db

# ─── Logging Setup ──────────────────────────────────────────────────

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


# ─── Lifespan ────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    logger.info("Starting %s v%s", settings.app_name, settings.app_version)

    # Ensure required directories exist
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    settings.reports_path.mkdir(parents=True, exist_ok=True)
    settings.logs_path.mkdir(parents=True, exist_ok=True)

    # Initialize database
    await init_db()
    logger.info("Database initialized")

    yield  # Application runs here

    # Shutdown
    await close_db()
    logger.info("Application shut down cleanly")


# ─── App Factory ─────────────────────────────────────────────────────

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AI-powered data analysis platform with multi-agent architecture",
    lifespan=lifespan,
)

# ─── CORS ────────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Global Exception Handler ───────────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception: %s", exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "detail": str(exc) if settings.debug else None},
    )


# ─── Route Registration ─────────────────────────────────────────────

from backend.api.health import router as health_router   # noqa: E402
from backend.api.upload import router as upload_router   # noqa: E402
from backend.api.analyze import router as analyze_router # noqa: E402
from backend.api.charts import router as charts_router   # noqa: E402
from backend.api.report import router as report_router   # noqa: E402
from backend.api.chat import router as chat_router       # noqa: E402

app.include_router(health_router, prefix="/api", tags=["Health"])
app.include_router(upload_router, prefix="/api", tags=["Upload"])
app.include_router(analyze_router, prefix="/api", tags=["Analysis"])
app.include_router(charts_router, prefix="/api", tags=["Charts"])
app.include_router(report_router, prefix="/api", tags=["Report"])
app.include_router(chat_router, prefix="/api", tags=["Chat"])


# ─── Static Files (Frontend) ────────────────────────────────────────

frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
if frontend_dir.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    import sys
    
    # Catch direct execution of the file without module resolution
    if __package__ is None:
        logger.error(
            "This module must be executed as a package. "
            "Run 'python -m backend.main' instead of running the file directly."
        )
        sys.exit(1)
        
    uvicorn.run("backend.main:app", host=settings.host, port=settings.port, reload=settings.debug)
