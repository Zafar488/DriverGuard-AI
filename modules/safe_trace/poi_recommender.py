from __future__ import annotations

import json
import logging
import math
import urllib.error
import urllib.request
from typing import Any

LOG = logging.getLogger("driveguard.poi")

# Curated High-Speed Motorway & Highway Service Areas
DEFAULT_HIGHWAY_POIS: list[dict[str, Any]] = [
    {
        "name": "Bhera Motorway Service Area (M-2)",
        "category": "Motorway Service Plaza",
        "amenities": ["Fuel", "Rest Area", "Food Court", "Coffee", "Prayer Hall"],
        "latitude": 32.4820,
        "longitude": 72.9090,
    },
    {
        "name": "Sukheki Service Area (M-2)",
        "category": "Motorway Service Plaza",
        "amenities": ["Fuel", "Chai Dhaba", "Rest Area", "Washrooms"],
        "latitude": 31.8670,
        "longitude": 73.5040,
    },
    {
        "name": "Chakri Rest Area (M-2)",
        "category": "Highway Rest Stop",
        "amenities": ["Fuel", "Mart", "Tea & Coffee"],
        "latitude": 33.2750,
        "longitude": 72.8420,
    },
    {
        "name": "Nooriabad Highway Service Plaza (M-9)",
        "category": "Motorway Service Plaza",
        "amenities": ["Total Parco", "Fast Food", "Rest Area"],
        "latitude": 25.1320,
        "longitude": 68.0160,
    },
    {
        "name": "Kalar Kahar Lake Rest & Scenic Stop",
        "category": "Scenic Break Area",
        "amenities": ["Chai & Snacks", "Scenic View", "Fresh Air Walk"],
        "latitude": 32.7810,
        "longitude": 72.7050,
    },
    {
        "name": "Rawalpindi - Islamabad Safe Haven Rest Stop",
        "category": "City-Highway Junction",
        "amenities": ["Shell V-Power", "Gloria Jean's Coffee", "24/7 Mart"],
        "latitude": 33.6844,
        "longitude": 73.0479,
    },
    {
        "name": "Sukkur Interchange Service Hub (M-5)",
        "category": "Motorway Service Plaza",
        "amenities": ["PSO Fuel", "Truck Rest Area", "Restaurants"],
        "latitude": 27.7130,
        "longitude": 68.8570,
    },
]


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate the great circle distance between two points in kilometers."""
    radius_km = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2.0) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lon / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return radius_km * c


class SmartPOIRecommender:
    """Intelligent GPS-aware Rest Stop, Fuel Plaza, and Coffee Recommender for fatigued drivers."""

    def __init__(self, fallback_pois: list[dict[str, Any]] | None = None) -> None:
        self.pois = fallback_pois or DEFAULT_HIGHWAY_POIS

    def get_recommendations(
        self,
        current_lat: float,
        current_lon: float,
        speed_kmh: float = 80.0,
        radius_km: float = 80.0,
        limit: int = 4,
    ) -> list[dict[str, Any]]:
        """Find the closest rest areas and coffee stops sorted by ETA."""
        candidates = list(self.pois)

        # Attempt quick OpenStreetMap Overpass lookup if available
        osm_spots = self._fetch_osm_pois(current_lat, current_lon, radius_km=min(radius_km, 30.0))
        if osm_spots:
            candidates.extend(osm_spots)

        evaluated: list[dict[str, Any]] = []
        effective_speed = max(30.0, speed_kmh if speed_kmh > 10.0 else 75.0)

        seen_names = set()
        for poi in candidates:
            name = poi.get("name", "Roadside Rest Area")
            if name in seen_names:
                continue
            seen_names.add(name)

            p_lat = float(poi["latitude"])
            p_lon = float(poi["longitude"])
            dist_km = haversine_distance_km(current_lat, current_lon, p_lat, p_lon)

            # Driving ETA in minutes
            eta_minutes = round((dist_km / effective_speed) * 60.0, 1)

            nav_url = f"https://www.google.com/maps/dir/?api=1&destination={p_lat:.5f},{p_lon:.5f}"

            evaluated.append(
                {
                    "name": name,
                    "category": poi.get("category", "Rest Stop"),
                    "amenities": poi.get("amenities", ["Rest Stop", "Refreshments"]),
                    "latitude": p_lat,
                    "longitude": p_lon,
                    "distance_km": round(dist_km, 1),
                    "eta_minutes": eta_minutes,
                    "navigation_url": nav_url,
                }
            )

        evaluated.sort(key=lambda item: item["distance_km"])
        return evaluated[:limit]

    def _fetch_osm_pois(self, lat: float, lon: float, radius_km: float = 20.0) -> list[dict[str, Any]]:
        """Query OpenStreetMap Overpass API with a strict 2.5s timeout."""
        radius_m = int(radius_km * 1000)
        query = (
            f"[out:json][timeout:2];"
            f"(node(around:{radius_m},{lat},{lon})[amenity~'fuel|cafe|fast_food|restaurant'];);"
            f"out 5;"
        )
        url = "https://overpass-api.de/api/interpreter"
        try:
            req = urllib.request.Request(
                url,
                data=query.encode("utf-8"),
                headers={"User-Agent": "DriveGuard-Safety-Advisor/1.0"},
            )
            with urllib.request.urlopen(req, timeout=2.5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                nodes = data.get("elements", [])
                results = []
                for node in nodes:
                    tags = node.get("tags", {})
                    name = tags.get("name") or tags.get("brand") or tags.get("amenity", "Service Stop").title()
                    amenity = tags.get("amenity", "Rest Area").title()
                    results.append(
                        {
                            "name": f"{name} ({amenity})",
                            "category": "Nearby Roadside Spot",
                            "amenities": [amenity, "Refreshments"],
                            "latitude": node["lat"],
                            "longitude": node["lon"],
                        }
                    )
                return results
        except Exception:
            # Overpass timeout or offline - seamlessly return empty and use curated highway database
            return []

    def should_recommend_break(
        self,
        safety_score: float,
        continuous_drive_minutes: float,
        drowsy_count: int,
    ) -> tuple[bool, str]:
        """Determine if a break advisory should be dispatched."""
        if safety_score < 75.0 or drowsy_count >= 2:
            return True, "HIGH_FATIGUE: Safety score dropped below safe threshold. Recommended taking a 15-minute rest break."
        if continuous_drive_minutes >= 90.0:
            return True, "CONTINUOUS_DRIVE: Driving uninterrupted for over 90 minutes. A short tea/coffee break will restore alertness."
        return False, ""


# Singleton POI Recommender
POI_RECOMMENDER = SmartPOIRecommender()
