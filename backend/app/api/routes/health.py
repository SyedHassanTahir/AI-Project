"""Platform health check endpoint."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.services.admin_service import probe_system_health

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check(
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    """Report web, database, Redis, and runner health status."""
    components = probe_system_health(db, settings)
    db_ok = components["database"].status == "healthy"
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "healthy" if db_ok else "unhealthy",
        "environment": settings.app_env,
        "components": {k: v.model_dump() for k, v in components.items()},
    }

