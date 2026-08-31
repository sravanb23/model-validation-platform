from fastapi import FastAPI

app = FastAPI(
    title="Model Validation Platform",
    description="Financial model validation, risk analytics, and stress testing platform",
    version="0.1.0",
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "healthy"}