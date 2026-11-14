"""
Health checks for FastAPI.
"""
from fastapi import APIRouter
from src.api.models import HealthResponse, DependencyStatus
from typing import Optional
import requests
import os


router = APIRouter()


def check_mongodb() -> DependencyStatus:
    """Check MongoDB health."""
    try:
        # Replace with actual MongoDB health check
        # Example: from pymongo import MongoClient; MongoClient().admin.command("ping")
        return DependencyStatus(status="green")
    except Exception:
        return DependencyStatus(status="red")


def check_influxdb() -> DependencyStatus:
    """Check InfluxDB health."""
    try:
        # Replace with actual InfluxDB health check
        # Example: from influxdb_client import InfluxDBClient; InfluxDBClient().health()
        return DependencyStatus(status="green")
    except Exception:
        return DependencyStatus(status="red")


def check_redis() -> DependencyStatus:
    """Check Redis health."""
    try:
        # Replace with actual Redis health check
        # Example: import redis; redis.Redis().ping()
        return DependencyStatus(status="green")
    except Exception:
        return DependencyStatus(status="red")


def check_yahoo_finance() -> DependencyStatus:
    """Check Yahoo Finance API health by probing the chart endpoint."""
    try:
        response = requests.get(
            "https://query1.finance.yahoo.com/v8/finance/chart/SBIN.NS",
            timeout=5,
        )
        if response.status_code == 200:
            return DependencyStatus(status="green")
        else:
            return DependencyStatus(status="yellow")
    except Exception:
        return DependencyStatus(status="red")


def _collect_dependencies() -> dict:
    """Probe every dependency once and return the status map."""
    return {
        "mongodb": check_mongodb(),
        "influxdb": check_influxdb(),
        "redis": check_redis(),
        "yahoo_finance_api": check_yahoo_finance(),
    }


def health() -> HealthResponse:
    """
    Check the health status of all dependencies.

    Liveness: degraded dependencies (yellow) are reported but the overall
    status stays operational. This function never raises.

    Returns:
        HealthResponse: Status of dependencies (green/yellow/red).
    """
    dependencies = _collect_dependencies()

    status = "green"
    if any(dep.status == "red" for dep in dependencies.values()):
        status = "red"
    elif any(dep.status == "yellow" for dep in dependencies.values()):
        status = "yellow"

    return HealthResponse(status=status, dependencies=dependencies)


def readiness(required: Optional[list] = None) -> tuple[bool, dict, list]:
    """Readiness probe for orchestrators.

    Ready unless a *critical* dependency is unusable. In Phase 0 the ticker
    catalog and demo paths are always serviceable, so the critical set is empty
    by default and readiness is always true. Operators may name critical
    dependencies (e.g. ``mongodb``) via ``READINESS_REQUIRED_DEPS``.

    Args:
        required: Names of dependencies that must not be red for readiness.

    Returns:
        (ready, dependencies_map, blocking_names)
    """
    dependencies = _collect_dependencies()
    statuses = {name: dep.status for name, dep in dependencies.items()}
    required = required or []
    blocking = [name for name in required if statuses.get(name) == "red"]
    return (len(blocking) == 0), statuses, blocking