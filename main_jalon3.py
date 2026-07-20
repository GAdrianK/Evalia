"""FastAPI application entry point for Milestone 3.

Initializes database tables on startup, mounts API router routes, and serves the application.
"""

from contextlib import asynccontextmanager
import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI

from api.database import init_db
from api.routes import router as api_router

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager to handle application startup and shutdown events."""
    print("⚙️ Initializing database tables...")
    await init_db()
    print("✅ Database ready (SQLite: evaluations.db).")
    yield
    print("👋 Shutting down LLM Evaluation API Server.")


app = FastAPI(
    title="Industrial LLM Evaluation & Synthetic Data Platform",
    description="Asynchronous API for RAG Triplet evaluation (LLM-as-a-Judge) and Evol-Instruct dataset generation.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(api_router)


@app.get("/", tags=["Health"])
async def root_health_check():
    """Root health check endpoint."""
    return {
        "status": "online",
        "service": "LLM Evaluation Platform API",
        "version": "1.0.0",
        "docs_url": "/docs",
    }


if __name__ == "__main__":
    uvicorn.run("main_jalon3:app", host="0.0.0.0", port=8000, reload=True)
