from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.database.health import check_database
from app.database.session import get_db

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
def liveness():
    return {"status": "ok"}


@router.get("/ready")
def readiness(request: Request, db: Session = Depends(get_db)):
    checks = {"database": check_database(db)}
    url = request.app.state.settings.redis_url
    if url:
        try:
            import redis
            redis.Redis.from_url(url, socket_timeout=1).ping()
            checks["redis"] = True
        except Exception:  # noqa: BLE001
            checks["redis"] = False
    ok = all(checks.values())
    return JSONResponse({"status": "ready" if ok else "degraded", "checks": checks}, status_code=200 if ok else 503)
