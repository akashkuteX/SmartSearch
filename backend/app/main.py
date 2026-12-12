from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from starlette.concurrency import run_in_threadpool

from backend.app.storage.database import (
    open_pool,
    close_pool,
    check_database,
)

from backend.app.storage.search_client import (
    create_search_client,
)

from backend.app.api.search import router as search_router
from backend.app.embeddings.embedding_service import (
    EmbeddingService,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await run_in_threadpool(open_pool)

    try:
        app.state.search_client = create_search_client()

        try:
            # Initialize the shared embedding model
            app.state.embedder = await run_in_threadpool(
                EmbeddingService
            )

            yield

        finally:
            await run_in_threadpool(
                app.state.search_client.close
            )

    finally:
        await run_in_threadpool(close_pool)


app = FastAPI(
    title="SmartSearch",
    description="AI-powered e-commerce search engine",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(search_router)


@app.get("/health")
def health():
    # Report application liveness
    return {
        "status": "healthy",
        "service": "smartsearch",
    }


@app.get("/ready")
def readiness():
    # Verify database availability
    try:
        if not check_database():
            raise RuntimeError("Database unavailable")

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable",
        )

    return {
        "status": "ready",
        "database": "healthy",
    }