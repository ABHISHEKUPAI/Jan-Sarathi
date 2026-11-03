
from fastapi import FastAPI

app = FastAPI(
    title="CivicOS API",
    description="A multilingual citizen government workflow platform",
    version="0.1.0",
)


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "application": "CivicOS",
        "version": "0.1.0",
    }
