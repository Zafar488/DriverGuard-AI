from __future__ import annotations

import io
import logging
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

LOG = logging.getLogger("driveguard.analytics")


@dataclass
class TripMetrics:
    vehicle_id: str = "DG-001"
    driver_name: str = "Fleet Operator"
    start_time: str = ""
    end_time: str = ""
    duration_minutes: float = 0.0
    drowsy_count: int = 0
    max_closure_seconds: float = 0.0
    yawn_count: int = 0
    microsleep_count: int = 0
    distraction_count: int = 0
    phone_incidents: int = 0
    smoking_incidents: int = 0
    gaze_away_incidents: int = 0
    reckless_count: int = 0
    seatbelt_violations: int = 0
    seatbelt_compliance_pct: float = 100.0
    safety_score: float = 100.0
    risk_category: str = "EXCELLENT / SAFE DRIVER"
    incidents: list[str] = field(default_factory=list)


def calculate_safety_score(
    drowsy_count: int,
    yawn_count: int,
    distraction_count: int,
    seatbelt_violations: int,
) -> tuple[float, str]:
    """Calculate commercial fleet driver score and risk tier.

    Score = max(0, 100 - (15 * N_drowsy) - (5 * N_yawns) - (10 * N_distraction) - (10 * N_seatbelt))
    """
    penalties = (
        (15 * max(0, drowsy_count))
        + (5 * max(0, yawn_count))
        + (10 * max(0, distraction_count))
        + (10 * max(0, seatbelt_violations))
    )
    score = float(max(0.0, 100.0 - penalties))
    if score >= 90.0:
        category = "EXCELLENT / SAFE DRIVER"
    elif score >= 75.0:
        category = "MODERATE RISK"
    else:
        category = "HIGH RISK / REQUIRES COUNSELING"
    return score, category


def generate_trip_pdf(
    trip_data: dict[str, Any] | TripMetrics,
    output_path: str | Path | None = None,
) -> bytes:
    """Generate a single-page PDF executive journey safety audit report."""
    if isinstance(trip_data, TripMetrics):
        data = asdict(trip_data)
    else:
        data = dict(trip_data)

    vehicle_id = str(data.get("vehicle_id", "DG-001"))
    drowsy_count = int(data.get("drowsy_count", 0))
    yawn_count = int(data.get("yawn_count", 0))
    distraction_count = int(data.get("distraction_count", 0))
    seatbelt_violations = int(data.get("seatbelt_violations", 0))

    score, category = calculate_safety_score(
        drowsy_count, yawn_count, distraction_count, seatbelt_violations
    )
    data["safety_score"] = score
    data["risk_category"] = category

    now_utc = datetime.now(timezone.utc)
    now_str = now_utc.strftime("%Y-%m-%d %H:%M:%S UTC")
    timestamp_filename = now_utc.strftime("%Y%m%d_%H%M%S")

    # Destination buffer
    pdf_buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        pdf_buffer,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=20,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=2,
    )
    sub_style = ParagraphStyle(
        "DocSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        textColor=colors.HexColor("#64748b"),
        spaceAfter=12,
    )
    badge_style = ParagraphStyle(
        "Badge",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13,
        textColor=colors.white,
        alignment=1,
    )
    cell_style = ParagraphStyle(
        "Cell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=colors.HexColor("#1e293b"),
    )
    cell_bold = ParagraphStyle(
        "CellBold",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=colors.HexColor("#0f172a"),
    )

    story = []

    # 1. Header Banner
    story.append(Paragraph("DRIVEGUARD AI · FLEET INTELLIGENCE", title_style))
    story.append(
        Paragraph(
            f"Commercial Driver Safety Scorecard & Journey Telemetry Audit  ·  Generated: {now_str}",
            sub_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#334155"), spaceAfter=14))

    # 2. Score Badge
    badge_bg = (
        colors.HexColor("#16a34a")
        if score >= 90
        else (colors.HexColor("#d97706") if score >= 75 else colors.HexColor("#dc2626"))
    )
    score_table_data = [
        [
            Paragraph(
                f"OVERALL SAFETY SCORE: {score:.0f} / 100   —   RATING: {category}",
                badge_style,
            )
        ]
    ]
    score_table = Table(score_table_data, colWidths=[540])
    score_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), badge_bg),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(score_table)
    story.append(Spacer(1, 14))

    # 3. Vehicle & Trip Details Table
    drive_minutes = float(data.get("duration_minutes", 0.0))
    details_data = [
        [
            Paragraph("Vehicle ID:", cell_bold),
            Paragraph(vehicle_id, cell_style),
            Paragraph("Driver / Operator:", cell_bold),
            Paragraph(str(data.get("driver_name", "Fleet Operator")), cell_style),
        ],
        [
            Paragraph("Session Duration:", cell_bold),
            Paragraph(f"{drive_minutes:.1f} minutes", cell_style),
            Paragraph("Seatbelt Compliance:", cell_bold),
            Paragraph(f"{float(data.get('seatbelt_compliance_pct', 100.0)):.1f}%", cell_style),
        ],
    ]
    t_details = Table(details_data, colWidths=[120, 150, 130, 140])
    t_details.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(t_details)
    story.append(Spacer(1, 14))

    # 4. Critical Safety Metrics Matrix
    story.append(Paragraph("<b>TELEMETRY & VISION RISK METRICS</b>", cell_bold))
    story.append(Spacer(1, 6))

    metrics_table_data = [
        [
            Paragraph("Metric Description", cell_bold),
            Paragraph("Recorded Value", cell_bold),
            Paragraph("Penalty Weight", cell_bold),
            Paragraph("Subtotal Impact", cell_bold),
        ],
        [
            Paragraph("Drowsiness Episodes (Eye closure / GRU)", cell_style),
            Paragraph(str(drowsy_count), cell_style),
            Paragraph("-15 pts / event", cell_style),
            Paragraph(f"-{drowsy_count * 15} pts", cell_style),
        ],
        [
            Paragraph("Yawn Incidents (>2s duration)", cell_style),
            Paragraph(str(yawn_count), cell_style),
            Paragraph("-5 pts / event", cell_style),
            Paragraph(f"-{yawn_count * 5} pts", cell_style),
        ],
        [
            Paragraph("Distractions (Phone, Smoking, Head Away)", cell_style),
            Paragraph(str(distraction_count), cell_style),
            Paragraph("-10 pts / event", cell_style),
            Paragraph(f"-{distraction_count * 10} pts", cell_style),
        ],
        [
            Paragraph("Seatbelt Violations while Moving", cell_style),
            Paragraph(str(seatbelt_violations), cell_style),
            Paragraph("-10 pts / event", cell_style),
            Paragraph(f"-{seatbelt_violations * 10} pts", cell_style),
        ],
        [
            Paragraph("Reckless Posture / Erratic Motion", cell_style),
            Paragraph(str(data.get("reckless_count", 0)), cell_style),
            Paragraph("Advisory Flag", cell_style),
            Paragraph("Logged", cell_style),
        ],
    ]
    t_metrics = Table(metrics_table_data, colWidths=[200, 110, 110, 120])
    t_metrics.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 6),
                ("ALIGN", (1, 0), (-1, -1), "CENTER"),
            ]
        )
    )
    # Fix header text colors
    for col_idx in range(4):
        metrics_table_data[0][col_idx].style.textColor = colors.white
    story.append(t_metrics)
    story.append(Spacer(1, 16))

    # 5. Regulatory Audit & Sign-off Statement
    disclaimer = (
        "<b>Commercial Compliance Notice:</b> DriveGuard AI metrics are produced by multimodal computer vision "
        "and sensor telemetry fusion. This report satisfies corporate fleet safety oversight standards and driver "
        "audit verification. Violations must be reviewed with the designated transport safety officer."
    )
    story.append(Paragraph(disclaimer, cell_style))
    story.append(Spacer(1, 24))

    # Signatures
    sig_data = [
        [
            Paragraph("____________________________<br/><b>Driver Signature</b>", cell_style),
            Paragraph("____________________________<br/><b>Fleet Safety Officer Signature</b>", cell_style),
            Paragraph(f"<b>Audit Date:</b> {now_utc.strftime('%Y-%m-%d')}<br/><b>Status:</b> VERIFIED", cell_style),
        ]
    ]
    t_sig = Table(sig_data, colWidths=[180, 200, 160])
    t_sig.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "LEFT"), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.append(t_sig)

    # Build PDF
    doc.build(story)
    pdf_bytes = pdf_buffer.getvalue()

    # Save to disk if requested or in default reports/ dir
    if output_path is not None:
        target = Path(output_path)
    else:
        reports_dir = Path(__file__).resolve().parent.parent.parent / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)
        target = reports_dir / f"Trip_Summary_{vehicle_id}_{timestamp_filename}.pdf"

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(pdf_bytes)
        LOG.info("Trip PDF report exported successfully: %s (%d bytes)", target, len(pdf_bytes))
    except Exception as exc:
        LOG.warning("Could not write trip PDF to disk: %s", exc)

    return pdf_bytes
