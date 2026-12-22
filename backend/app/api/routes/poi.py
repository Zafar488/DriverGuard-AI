import math
from fastapi import APIRouter, Query
from typing import List, Dict, Any, Optional

router = APIRouter()

# Curated High-Speed Motorway & Highway Service Plazas
SERVICE_PLAZAS = [
    {
        "id": "poi_bhera",
        "name": "Bhera Service Plaza (M-2 North/South)",
        "type": "Rest Area / Fuel & Food Court",
        "amenities": ["Fuel (PSO)", "Gloria Jean's Coffee", "McDonald's", "Mosque", "Driver Motel"],
        "latitude": 32.4820,
        "longitude": 72.9090,
        "rating": 4.6
    },
    {
        "id": "poi_chakri",
        "name": "Chakri Rest Area (M-2 KM 342)",
        "type": "Fuel & Refreshment",
        "amenities": ["Fuel (Total Parco)", "Chai Khana", "Clean Washrooms", "Tire Workshop"],
        "latitude": 33.2840,
        "longitude": 72.8250,
        "rating": 4.2
    },
    {
        "id": "poi_kalar_kahar",
        "name": "Kallar Kahar Salt Range Midway Plaza",
        "type": "Scenic Rest Stop & Cafe",
        "amenities": ["Fresh Mountain Air", "Coffee Lounge", "Pharmacy", "Emergency Workshop"],
        "latitude": 32.7750,
        "longitude": 72.7100,
        "rating": 4.5
    },
    {
        "id": "poi_sukheki",
        "name": "Sukheki Service Plaza (M-2 KM 138)",
        "type": "Full Service Fleet Station",
        "amenities": ["24/7 Dining", "Espresso Bar", "Fleet Truck Parking", "Rest Pods"],
        "latitude": 31.8480,
        "longitude": 73.5040,
        "rating": 4.4
    },
    {
        "id": "poi_sialkot_m11",
        "name": "Sambrial Motorway Interchange Rest Hub (M-11)",
        "type": "Express Stop",
        "amenities": ["Quick Fuel", "Kiosk Cafe", "EV Supercharger"],
        "latitude": 32.4780,
        "longitude": 74.3540,
        "rating": 4.3
    }
]

def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculates great-circle distance between two points in kilometers."""
    R = 6371.0 # Earth radius in km
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return round(R * c, 1)

@router.get("/poi/recommendations")
def get_nearby_rest_stops(
    latitude: float = Query(33.6844, description="Current vehicle latitude"),
    longitude: float = Query(73.0479, description="Current vehicle longitude"),
    current_speed_kmh: float = Query(75.0, description="Current vehicle speed")
):
    speed = max(40.0, current_speed_kmh)
    results = []

    for plaza in SERVICE_PLAZAS:
        dist_km = haversine_distance(latitude, longitude, plaza["latitude"], plaza["longitude"])
        eta_minutes = int((dist_km / speed) * 60)
        nav_url = f"https://www.google.com/maps/dir/?api=1&destination={plaza['latitude']},{plaza['longitude']}"

        results.append({
            **plaza,
            "distance_km": dist_km,
            "eta_minutes": max(1, eta_minutes),
            "navigation_url": nav_url
        })

    # Sort by nearest distance
    results.sort(key=lambda x: x["distance_km"])
    return {
        "current_coords": {"latitude": latitude, "longitude": longitude},
        "count": len(results),
        "recommendations": results
    }

@router.get("/poi/break-status")
def get_break_status(
    safety_score: float = Query(82.0),
    continuous_driving_minutes: Optional[int] = Query(None),
    drive_minutes: Optional[float] = Query(None),
    drowsy_count: Optional[int] = Query(0)
):
    mins = int(continuous_driving_minutes if continuous_driving_minutes is not None else (drive_minutes or 65))
    needs_break = safety_score < 75.0 or mins >= 90 or (drowsy_count or 0) >= 2
    reason = []
    if safety_score < 75.0:
        reason.append(f"Low Safety Score ({safety_score:.0f}/100) indicates acute driver fatigue.")
    if mins >= 90:
        reason.append(f"Continuous driving for {mins} mins exceeds 90-min safety threshold.")
    if (drowsy_count or 0) >= 2:
        reason.append(f"Multiple drowsiness events ({drowsy_count}) logged.")

    if not reason:
        reason.append("Driver parameters within optimal alertness bounds.")

    return {
        "needs_break": needs_break,
        "break_recommended": needs_break,
        "recommendation": "IMMEDIATE REST STOP ADVISED" if needs_break else "CONDITIONS NORMAL",
        "continuous_driving_minutes": mins,
        "drive_minutes": float(mins),
        "reasons": reason,
        "reason": "; ".join(reason)
    }
