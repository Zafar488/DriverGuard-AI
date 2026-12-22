from fastapi import APIRouter
from app.api.routes import (
    health,
    incidents,
    gps,
    geofences,
    reports,
    notifications,
    copilot,
    poi,
    cockpit
)

api_router = APIRouter()

api_router.include_router(health.router, tags=["Health"])
api_router.include_router(cockpit.router, tags=["Cockpit"])
api_router.include_router(incidents.router, tags=["Incidents & Blackbox"])
api_router.include_router(gps.router, tags=["SafeTrace GPS"])
api_router.include_router(geofences.router, tags=["Geofences"])
api_router.include_router(reports.router, tags=["Reports & Safety Scores"])
api_router.include_router(notifications.router, tags=["Notifications"])
api_router.include_router(copilot.router, tags=["AI Copilot"])
api_router.include_router(poi.router, tags=["Rest Stops & POI"])
