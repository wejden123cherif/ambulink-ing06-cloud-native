import logging
import hmac
import os
import time

import psycopg
from fastapi import FastAPI, HTTPException, Request, Response, status
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from app.database import connect
from app.schemas import Ambulance, AmbulanceCreate


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("ambulink.api")

app = FastAPI(title="AmbuLink Ambulance API", version="0.1.0")
HTTP_REQUESTS = Counter(
    "ambulink_http_requests_total",
    "HTTP requests handled by the API",
    ("method", "route", "status_code"),
)
HTTP_ERRORS = Counter(
    "ambulink_http_errors_total",
    "HTTP responses with an error status",
    ("method", "route", "status_code"),
)
HTTP_DURATION = Histogram(
    "ambulink_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ("method", "route"),
)


@app.middleware("http")
async def record_http_metrics(request: Request, call_next):
    if request.url.path == "/metrics":
        return await call_next(request)

    started = time.perf_counter()
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        route_name = getattr(route, "path", "unmatched")
        method = request.method
        HTTP_REQUESTS.labels(method, route_name, str(status_code)).inc()
        if status_code >= 400:
            HTTP_ERRORS.labels(method, route_name, str(status_code)).inc()
        HTTP_DURATION.labels(method, route_name).observe(time.perf_counter() - started)


@app.get("/metrics", include_in_schema=False)
def metrics(request: Request) -> Response:
    expected_token = os.getenv("METRICS_TOKEN")
    supplied_token = request.headers.get("authorization", "")
    if not expected_token or not hmac.compare_digest(
        supplied_token, f"Bearer {expected_token}"
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/health/live", status_code=status.HTTP_200_OK)
def live() -> dict[str, str]:
    return {"status": "live"}


@app.get("/health/ready", status_code=status.HTTP_200_OK)
def ready() -> dict[str, str]:
    try:
        with connect() as connection:
            connection.execute("SELECT 1")
    except psycopg.Error:
        logger.warning("Readiness check failed: database unavailable")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from None
    return {"status": "ready"}


@app.get("/ambulances", response_model=list[Ambulance])
def list_ambulances() -> list[Ambulance]:
    try:
        with connect() as connection:
            rows = connection.execute(
                "SELECT id, code, status, zone, created_at "
                "FROM ambulances ORDER BY id"
            ).fetchall()
    except psycopg.Error:
        logger.exception("Failed to retrieve ambulances")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Ambulance service temporarily unavailable",
        ) from None
    return [Ambulance.model_validate(row) for row in rows]


@app.post("/ambulances", response_model=Ambulance, status_code=status.HTTP_201_CREATED)
def create_ambulance(ambulance: AmbulanceCreate) -> Ambulance:
    try:
        with connect() as connection:
            row = connection.execute(
                "INSERT INTO ambulances (code, status, zone) "
                "VALUES (%s, %s, %s) "
                "RETURNING id, code, status, zone, created_at",
                (ambulance.code, ambulance.status.value, ambulance.zone),
            ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ambulance code already exists",
        ) from None
    except psycopg.Error:
        logger.exception("Failed to create ambulance")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Ambulance service temporarily unavailable",
        ) from None
    return Ambulance.model_validate(row)
