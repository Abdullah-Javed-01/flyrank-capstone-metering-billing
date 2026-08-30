from fastapi import FastAPI

from app.api.routes.billing import router as billing_router
from app.api.routes.generate import router as generate_router
from app.api.routes.health import router as health_router
from app.api.routes.jobs import router as jobs_router
from app.api.routes.usage import router as usage_router
from app.core.config import get_settings


settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="FlyRank Backend AI Capstone — Usage Metering & Billing Engine",
)

app.include_router(health_router)
app.include_router(generate_router)
app.include_router(usage_router)
app.include_router(billing_router)
app.include_router(jobs_router)


@app.get("/", tags=["root"])
def root() -> dict[str, str]:
    return {
        "name": settings.app_name,
        "status": "running",
    }
