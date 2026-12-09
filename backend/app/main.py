from fastapi import FastAPI

app = FastAPI(
    title="SmartSearch",
    description="AI-powered e-commerce search engine",
    version="0.1.0",
)


@app.get("/health")
def health():
    # Report application liveness
    return {
        "status": "healthy",
        "service": "smartsearch",
    }