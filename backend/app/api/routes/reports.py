from fastapi import APIRouter, Response, Query
from pydantic import BaseModel
from typing import Optional
from app.engine.pdf_generator import PDFJourneyReportGenerator

router = APIRouter()

class TripReportRequest(BaseModel):
    vehicle_id: str = "DG-001"
    driver_name: str = "Tariq Mahmood"
    start_time: str = "2026-11-08 08:30:00"
    end_time: str = "2026-11-08 11:45:00"
    distance_km: float = 184.2
    avg_speed_kmh: float = 68.5
    max_speed_kmh: float = 104.2
    drowsy_count: int = 1
    yawn_count: int = 3
    distraction_count: int = 1
    seatbelt_violations: int = 0

@router.get("/reports/trip-summary")
def get_trip_summary(
    vehicle_id: str = "DG-001",
    drowsy_count: int = Query(1, ge=0),
    yawn_count: int = Query(3, ge=0),
    distraction_count: int = Query(1, ge=0),
    seatbelt_violations: int = Query(0, ge=0)
):
    score_data = PDFJourneyReportGenerator.calculate_score(
        drowsy_count=drowsy_count,
        yawn_count=yawn_count,
        distraction_count=distraction_count,
        seatbelt_violations=seatbelt_violations
    )
    return {
        "vehicle_id": vehicle_id,
        "safety_score": score_data["score"],
        "risk_category": score_data["classification"],
        "color_hex": score_data["color_hex"],
        "breakdown": score_data
    }

@router.post("/reports/trip-summary/pdf")
def export_trip_summary_pdf(payload: TripReportRequest):
    pdf_bytes = PDFJourneyReportGenerator.generate_pdf(
        vehicle_id=payload.vehicle_id,
        driver_name=payload.driver_name,
        start_time=payload.start_time,
        end_time=payload.end_time,
        distance_km=payload.distance_km,
        avg_speed_kmh=payload.avg_speed_kmh,
        max_speed_kmh=payload.max_speed_kmh,
        drowsy_count=payload.drowsy_count,
        yawn_count=payload.yawn_count,
        distraction_count=payload.distraction_count,
        seatbelt_violations=payload.seatbelt_violations
    )

    filename = f"driveguard_report_{payload.vehicle_id}_{payload.start_time[:10]}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename={filename}"
        }
    )
