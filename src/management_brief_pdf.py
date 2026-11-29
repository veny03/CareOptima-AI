"""In-memory PDF management brief rendering for the Streamlit Action Centre."""

from __future__ import annotations

from datetime import date
from html import escape
from io import BytesIO
from pathlib import PurePath
from typing import Any

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
    KeepTogether,
)


TEAL = "#16877C"
NAVY = "#103A43"
SLATE = "#475569"
PALE = "#EAF3F2"
MUTED = "#64748B"


def _safe_text(value: Any) -> str:
    """Escape dynamic values before placing them in ReportLab Paragraph XML."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "Not available"
    return escape(str(value)).replace("\n", "<br/>")


def _paragraph(value: Any, style: ParagraphStyle) -> Paragraph:
    return Paragraph(_safe_text(value), style)


def management_brief_filename(region_code: str, generated: date | None = None) -> str:
    """Return a portable filename for a selected-region management brief."""
    stamp = (generated or date.today()).isoformat()
    safe_region = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in str(region_code))
    return f"capacisus_management_brief_{safe_region}_{stamp}.pdf"


def _header_footer(canvas: Any, doc: Any) -> None:
    canvas.saveState()
    width, height = A4
    canvas.setStrokeColor(colors.HexColor(PALE))
    canvas.setLineWidth(0.7)
    canvas.line(doc.leftMargin, height - 16 * mm, width - doc.rightMargin, height - 16 * mm)
    canvas.setFont("Helvetica-Bold", 8.5)
    canvas.setFillColor(colors.HexColor(NAVY))
    canvas.drawString(doc.leftMargin, height - 12 * mm, "CAPACISUS AI")
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor(MUTED))
    canvas.drawRightString(width - doc.rightMargin, height - 12 * mm, "Healthcare Capacity & Sustainability Intelligence")
    canvas.line(doc.leftMargin, 13 * mm, width - doc.rightMargin, 13 * mm)
    canvas.drawString(doc.leftMargin, 8.5 * mm, "Deliver more care. Waste fewer resources.")
    canvas.drawRightString(width - doc.rightMargin, 8.5 * mm, f"Page {doc.page}")
    canvas.restoreState()


def _table(rows: list[list[Any]], widths: list[float], styles: dict[str, ParagraphStyle], *, header: bool = True) -> Table:
    converted = [[_paragraph(cell, styles["TableHeader" if row_no == 0 and header else "Table"]) for cell in row] for row_no, row in enumerate(rows)]
    table = Table(converted, colWidths=widths, repeatRows=1 if header else 0, hAlign="LEFT")
    commands = [
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D7E2E8")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    if header:
        commands += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY)), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
    table.setStyle(TableStyle(commands))
    return table


def build_management_brief_pdf(
    region: pd.Series,
    recommendations: list[dict[str, str]],
    forecast: pd.Series | None = None,
    capacity_scenario: dict[str, Any] | None = None,
    inventory_scenario: dict[str, Any] | None = None,
    sustainability_estimates: pd.DataFrame | None = None,
    generated: date | None = None,
) -> bytes:
    """Build a shareable, selected-region management brief entirely in memory."""
    generated = generated or date.today()
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Cover", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=24, leading=29, textColor=colors.HexColor(NAVY), spaceAfter=8))
    styles.add(ParagraphStyle(name="Tagline", parent=styles["Normal"], fontSize=12, leading=16, textColor=colors.HexColor(TEAL), spaceAfter=18))
    styles.add(ParagraphStyle(name="Section", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=14, leading=18, textColor=colors.HexColor(NAVY), spaceBefore=12, spaceAfter=6))
    styles.add(ParagraphStyle(name="Subsection", parent=styles["Heading3"], fontName="Helvetica-Bold", fontSize=10.5, leading=14, textColor=colors.HexColor(TEAL), spaceBefore=8, spaceAfter=3))
    styles.add(ParagraphStyle(name="BodyBrief", parent=styles["BodyText"], fontSize=9.2, leading=13, textColor=colors.HexColor(SLATE), spaceAfter=5))
    styles.add(ParagraphStyle(name="SmallBrief", parent=styles["BodyText"], fontSize=8, leading=10.5, textColor=colors.HexColor(MUTED), spaceAfter=3))
    styles.add(ParagraphStyle(name="Table", parent=styles["BodyText"], fontSize=7.8, leading=10, textColor=colors.HexColor(SLATE)))
    styles.add(ParagraphStyle(name="TableHeader", parent=styles["BodyText"], fontName="Helvetica-Bold", fontSize=7.8, leading=10, textColor=colors.white))
    styles.add(ParagraphStyle(name="Callout", parent=styles["BodyText"], fontSize=9.2, leading=13, textColor=colors.HexColor(NAVY), backColor=colors.HexColor(PALE), borderPadding=8, spaceBefore=4, spaceAfter=8))

    country = region.get("country_name", "Not available")
    region_code = region.get("system_code", "Not available")
    assessment = region.get("year_quarter", "Latest available quarter")
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=17 * mm, leftMargin=17 * mm, topMargin=23 * mm, bottomMargin=19 * mm, title="CapaciSus AI Healthcare Operations Management Brief", author="CapaciSus AI")
    story: list[Any] = [
        _paragraph("CapaciSus AI", styles["Cover"]),
        _paragraph("Deliver more care. Waste fewer resources.", styles["Tagline"]),
        _paragraph("Healthcare Operations Management Brief", styles["Cover"]),
        _paragraph(f"Generated {generated.isoformat()} | Selected country: {country} | Region: {region_code} | Latest assessment: {assessment}", styles["BodyBrief"]),
        Spacer(1, 4 * mm),
        _paragraph("This brief is a human-reviewed investigation aid. Healthcare performance values are simulated challenge data; external WHO/UNICEF references and illustrative facility scenarios are kept separate.", styles["Callout"]),
        _paragraph("Executive summary", styles["Section"]),
        _paragraph(f"The selected region is assessed at {assessment}. Its recorded scenario indicators show a median elective wait of {float(region.get('elective_wait_weeks', float('nan'))):.1f} weeks, ED four-hour performance of {float(region.get('ed_4hr_pct', float('nan'))):.1f}%, and a relative capacity strain index of {float(region.get('capacity_strain_index', float('nan'))):.1f}/100. The Action Centre below converts these signals into review prompts; it does not prescribe staffing, discharge or purchasing decisions.", styles["BodyBrief"]),
        _paragraph("Selected-region indicators", styles["Section"]),
        _table([
            ["Indicator", "Selected value", "Interpretation"],
            ["Median elective wait", f"{float(region.get('elective_wait_weeks', float('nan'))):.1f} weeks", "Regional median; not a pooled patient median"],
            ["ED within four hours", f"{float(region.get('ed_4hr_pct', float('nan'))):.1f}%", "Admitted, transferred or discharged within four hours"],
            ["ICU occupancy", f"{float(region.get('icu_occupancy_pct', float('nan'))):.1f}%", "Not general inpatient bed occupancy"],
            ["Capacity strain index", f"{float(region.get('capacity_strain_index', float('nan'))):.1f}/100", "Relative composite of three performance signals"],
        ], [48 * mm, 35 * mm, 82 * mm], styles),
        _paragraph("Prioritized findings and actions", styles["Section"]),
    ]
    if recommendations:
        for number, item in enumerate(recommendations, 1):
            block = [
                _paragraph(f"{number}. {item.get('priority', 'Review')} priority — {item.get('issue', 'Management review')}", styles["Subsection"]),
                _table([
                    ["What is happening?", item.get("evidence", "Not available")],
                    ["Why does it matter?", item.get("rationale", "Review the signal with local evidence.")],
                    ["What should management do?", item.get("suggested_action", "Validate locally before action.")],
                    ["Responsible stakeholder", item.get("responsible_stakeholder", "Local management")],
                    ["How to measure progress", item.get("monitoring_indicator", "Confirm an appropriate local indicator")],
                ], [43 * mm, 122 * mm], styles, header=False),
                _paragraph(f"Assessment context: {item.get('period', 'Not available')} | {item.get('geography', 'Selected scope')}", styles["SmallBrief"]),
                _paragraph(f"Limitation: {item.get('limitation', 'Local validation is required.')}", styles["SmallBrief"]),
            ]
            story.append(KeepTogether(block))
    else:
        story.append(_paragraph("No configured review rule was triggered for the selected inputs. This is not evidence that the region has no operational risk.", styles["BodyBrief"]))

    story += [_paragraph("Forecast evidence", styles["Section"])]
    if forecast is None or forecast.empty:
        story.append(_paragraph("No forecast row is available for the selected region.", styles["BodyBrief"]))
    else:
        story.append(_paragraph(f"The saved demonstration forecast covers origin {forecast.get('forecast_origin', 'Not available')} to target {forecast.get('target_quarter', 'Not available')}. Predicted wait is {float(forecast.get('predicted_wait_weeks', float('nan'))):.1f} weeks, a change of {float(forecast.get('expected_change_weeks', float('nan'))):+.1f} weeks, with relative classification {forecast.get('risk_label', 'Not available')}. This is a model output for known fictional regions, not a live or calibrated risk probability.", styles["BodyBrief"]))

    story += [_paragraph("Capacity and procurement scenarios", styles["Section"])]
    if capacity_scenario:
        story.append(_paragraph(f"Capacity scenario (hypothetical): {capacity_scenario.get('baseline_occupied_bed_days', 0):,.0f} baseline bed-days versus {capacity_scenario.get('proposed_occupied_bed_days_fixed_admissions', 0):,.0f} proposed at fixed admissions, releasing {capacity_scenario.get('bed_days_released', 0):,.0f} bed-days. Capacity reuse and potential resource avoidance are alternative interpretations; neither is a measured saving or a discharge recommendation.", styles["BodyBrief"]))
    else:
        story.append(_paragraph("No capacity scenario was calculated in this session.", styles["BodyBrief"]))
    if inventory_scenario:
        story.append(_paragraph(f"Inventory scenario (hypothetical): {inventory_scenario.get('item_name', 'Selected item')} — {inventory_scenario.get('stockout_status', 'No status')}. Usable stock is {inventory_scenario.get('usable_stock_units', 0):,.0f} units, with {inventory_scenario.get('coverage_days', 0) if inventory_scenario.get('coverage_days') is not None else 'N/A'} days of cover and a reorder-point gap of {inventory_scenario.get('reorder_point_gap_units', 0):,.0f} units. Verify physical stock, orders and clinical criticality before any action.", styles["BodyBrief"]))
    else:
        story.append(_paragraph("No inventory scenario was calculated in this session.", styles["BodyBrief"]))

    story += [_paragraph("External reference context", styles["Section"])]
    if sustainability_estimates is not None and not sustainability_estimates.empty:
        rows = [["Indicator", "Estimate", "Reference year"]]
        for _, row in sustainability_estimates.head(8).iterrows():
            rows.append([row.get("indicator", "JMP indicator"), f"{float(row.get('coverage_pct', float('nan'))):.1f}%", row.get("year", "Not available")])
        story.append(_table(rows, [88 * mm, 35 * mm, 42 * mm], styles))
    story.append(_paragraph("WHO/UNICEF JMP service indicators describe facility service availability. WHO healthcare-waste references are contextual. Neither source supplies local waste mass, water use, energy use, procurement transactions or measured savings for this selected fictional region.", styles["BodyBrief"]))

    story += [
        _paragraph("Data sources, methodology and limitations", styles["Section"]),
        _paragraph("Healthcare performance, workforce and spending values come from the supplied simulated challenge dataset. Regional indicators are descriptive summaries; the capacity strain index is a relative composite based on ICU occupancy, elective waits and ED performance. Forecasts use chronological held-out evaluation and a persistence comparator. Thresholds are relative distribution cutoffs or explicit scenario rules, not clinical standards. User-entered facility scenarios are illustrative and require local verification. Associations do not establish causes, and human review remains required.", styles["BodyBrief"]),
        _paragraph("Sources: supplied challenge data and processed analytical outputs; WHO/UNICEF JMP healthcare-facility data (washdata.org/data/healthcare); WHO healthcare-waste fact sheet (who.int/news-room/fact-sheets/detail/health-care-waste/).", styles["SmallBrief"]),
    ]
    doc.build(story, onFirstPage=_header_footer, onLaterPages=_header_footer)
    return buffer.getvalue()
