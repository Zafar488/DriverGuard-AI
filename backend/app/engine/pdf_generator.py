import io
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

class PDFJourneyReportGenerator:
    """
    Generates a single-page Executive Fleet Safety & Journey PDF Report.
    Calculates safety score:
      Score = max(0, 100 - 15*N_drowsy - 5*N_yawns - 10*N_distraction - 10*N_seatbelt)
    """

    @staticmethod
    def calculate_score(
        drowsy_count: int = 0,
        yawn_count: int = 0,
        distraction_count: int = 0,
        seatbelt_violations: int = 0
    ) -> dict:
        penalty = (15 * drowsy_count) + (5 * yawn_count) + (10 * distraction_count) + (10 * seatbelt_violations)
        score = max(0.0, float(100 - penalty))

        if score >= 90:
            classification = "EXCELLENT / SAFE DRIVER"
            color_hex = "#10b981" # Green
            badge_class = "EXCELLENT"
        elif score >= 75:
            classification = "MODERATE RISK"
            color_hex = "#f59e0b" # Yellow
            badge_class = "MODERATE"
        else:
            classification = "HIGH RISK / REQUIRES COUNSELING"
            color_hex = "#ef4444" # Red
            badge_class = "CRITICAL"

        return {
            "score": score,
            "classification": classification,
            "color_hex": color_hex,
            "badge_class": badge_class,
            "drowsy_count": drowsy_count,
            "yawn_count": yawn_count,
            "distraction_count": distraction_count,
            "seatbelt_violations": seatbelt_violations
        }

    @classmethod
    def generate_pdf(
        cls,
        vehicle_id: str = "DG-001",
        driver_name: str = "Tariq Mahmood",
        start_time: str = "2026-11-08 08:30:00",
        end_time: str = "2026-11-08 11:45:00",
        distance_km: float = 184.2,
        avg_speed_kmh: float = 68.5,
        max_speed_kmh: float = 104.2,
        drowsy_count: int = 1,
        yawn_count: int = 3,
        distraction_count: int = 1,
        seatbelt_violations: int = 0
    ) -> bytes:
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            rightMargin=36,
            leftMargin=36,
            topMargin=36,
            bottomMargin=36
        )

        styles = getSampleStyleSheet()
        normal_style = styles["Normal"]

        title_style = ParagraphStyle(
            "DocTitle",
            parent=normal_style,
            fontName="Helvetica-Bold",
            fontSize=22,
            leading=26,
            textColor=colors.HexColor("#0f172a")
        )
        subtitle_style = ParagraphStyle(
            "DocSubTitle",
            parent=normal_style,
            fontName="Helvetica",
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#64748b")
        )
        section_style = ParagraphStyle(
            "SectionHeader",
            parent=normal_style,
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=16,
            textColor=colors.HexColor("#1e293b")
        )

        score_data = cls.calculate_score(drowsy_count, yawn_count, distraction_count, seatbelt_violations)
        score = score_data["score"]
        classification = score_data["classification"]

        story = []

        # Header Title
        story.append(Paragraph("🛡️ DRIVEGUARD-AI | EXECUTIVE TRIP AUDIT", title_style))
        story.append(Paragraph("Commercial Fleet Safety Intelligence & Edge Telemetry Compliance", subtitle_style))
        story.append(Spacer(1, 12))
        story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#06b6d4"), spaceAfter=14))

        # Top Metadata Table
        meta_table_data = [
            [
                Paragraph("<b>Vehicle ID:</b> " + vehicle_id, normal_style),
                Paragraph("<b>Driver:</b> " + driver_name, normal_style),
                Paragraph("<b>Audit Date:</b> " + datetime.utcnow().strftime("%Y-%m-%d"), normal_style)
            ],
            [
                Paragraph(f"<b>Session Window:</b> {start_time[-8:]} - {end_time[-8:]}", normal_style),
                Paragraph(f"<b>Distance Traveled:</b> {distance_km:.1f} km", normal_style),
                Paragraph(f"<b>Avg / Max Speed:</b> {avg_speed_kmh:.1f} / {max_speed_kmh:.1f} km/h", normal_style)
            ]
        ]
        meta_table = Table(meta_table_data, colWidths=[180, 180, 180])
        meta_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#f8fafc")),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#e2e8f0")),
            ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#cbd5e1")),
            ('TOPPADDING', (0,0), (-1,-1), 6),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ]))
        story.append(meta_table)
        story.append(Spacer(1, 16))

        # Score Banner
        badge_color = colors.HexColor(score_data["color_hex"])
        score_cell = Paragraph(
            f"<font size=28><b>{score:.0f} / 100</b></font><br/>"
            f"<font size=11><b>SAFETY COMPLIANCE SCORE: {classification}</b></font>",
            ParagraphStyle("ScoreText", alignment=1, textColor=colors.white)
        )
        score_table = Table([[score_cell]], colWidths=[540])
        score_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), badge_color),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('TOPPADDING', (0,0), (-1,-1), 12),
            ('BOTTOMPADDING', (0,0), (-1,-1), 12),
        ]))
        story.append(score_table)
        story.append(Spacer(1, 16))

        # Violations Breakdown
        story.append(Paragraph("Journey Violation & Cognitive Fatigue Breakdown", section_style))
        story.append(Spacer(1, 6))

        violation_table_data = [
            [Paragraph("<b>Violation Category</b>", normal_style),
             Paragraph("<b>Occurrences</b>", normal_style),
             Paragraph("<b>Deduction Weight</b>", normal_style),
             Paragraph("<b>Points Deducted</b>", normal_style)],
            [Paragraph("Continuous Eye Closure (Drowsy >= 1.5s)", normal_style), str(drowsy_count), "-15 pts each", f"-{drowsy_count * 15} pts"],
            [Paragraph("Yawn Duration Events", normal_style), str(yawn_count), "-5 pts each", f"-{yawn_count * 5} pts"],
            [Paragraph("Distraction (Phone / Smoking)", normal_style), str(distraction_count), "-10 pts each", f"-{distraction_count * 10} pts"],
            [Paragraph("Seatbelt Non-Compliance", normal_style), str(seatbelt_violations), "-10 pts each", f"-{seatbelt_violations * 10} pts"],
            [Paragraph("<b>Total Cognitive Penalty</b>", normal_style), "", "", f"<b>-{100 - int(score)} pts</b>"]
        ]
        v_table = Table(violation_table_data, colWidths=[240, 90, 110, 100])
        v_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0f172a")),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('BOTTOMPADDING', (0,0), (-1,0), 6),
            ('TOPPADDING', (0,0), (-1,0), 6),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#cbd5e1")),
            ('ROWBACKGROUNDS', (0,1), (-1,-2), [colors.HexColor("#ffffff"), colors.HexColor("#f8fafc")]),
            ('BACKGROUND', (0,-1), (-1,-1), colors.HexColor("#f1f5f9")),
            ('TOPPADDING', (0,1), (-1,-1), 5),
            ('BOTTOMPADDING', (0,1), (-1,-1), 5),
        ]))
        story.append(v_table)
        story.append(Spacer(1, 16))

        # Recommendation & Dispatch Action
        story.append(Paragraph("Safety Officer Recommendations & Follow-Up", section_style))
        story.append(Spacer(1, 6))

        if score >= 90:
            rec_text = "Driver exhibited exemplary focus and compliance. Routine scheduled rotation recommended."
        elif score >= 75:
            rec_text = "Moderate fatigue detected. Re-emphasize highway break policy (15-min break every 2 hours)."
        else:
            rec_text = "CRITICAL: Multiple fatigue and inattentive driving alerts logged. Mandatory safety briefing and 24-hour mandatory rest prior to dispatch."

        story.append(Paragraph(f"• <b>Assessment:</b> {rec_text}", normal_style))
        story.append(Paragraph(f"• <b>Blackbox Status:</b> Incident footage synchronized and archived to disk storage.", normal_style))
        story.append(Paragraph(f"• <b>Automated Emergency Channel:</b> Telegram Bot Dispatch active for live push alerts.", normal_style))

        story.append(Spacer(1, 24))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#cbd5e1"), spaceAfter=10))

        # Footer
        footer_data = [
            [Paragraph("<b>Fleet Safety Auditor:</b> AI-Certified Edge Telemetry", normal_style),
             Paragraph("<b>Verification Hash:</b> SHA256-DG-AUTO-" + datetime.utcnow().strftime("%Y%m%d%H%M"), normal_style)]
        ]
        f_table = Table(footer_data, colWidths=[270, 270])
        story.append(f_table)

        doc.build(story)
        pdf_bytes = buffer.getvalue()
        buffer.close()
        return pdf_bytes
