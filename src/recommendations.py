"""Transparent investigation prompts generated from selected evidence and scenarios."""

from __future__ import annotations

from typing import Any

import pandas as pd


PRIORITY_ORDER = {"High": 0, "Watch": 1, "Context": 2}


def derive_operational_thresholds(performance: pd.DataFrame, workforce: pd.DataFrame) -> dict[str, float]:
    """Derive disclosed relative signal cutoffs from the latest scenario period."""
    latest_perf = performance.loc[performance.year.eq(performance.year.max()) & performance.quarter.eq(4)]
    latest_staff = workforce.loc[workforce.survey_year.eq(workforce.survey_year.max())]
    if latest_perf.empty or latest_staff.empty:
        raise ValueError("Latest Q4 performance and annual workforce observations are required")
    return {
        "wait_q75_weeks": float(latest_perf.elective_wait_weeks.quantile(.75)),
        "ed_q25_pct": float(latest_perf.ed_4hr_pct.quantile(.25)),
        "capacity_q75": float(latest_perf.capacity_strain_index.quantile(.75)),
        "los_q75_days": float(latest_perf.avg_length_of_stay_days.quantile(.75)),
        "readmission_q75_pct": float(latest_perf.readmission_30d_pct.quantile(.75)),
        "vacancy_q75_pct": float(latest_staff.vacancy_rate_pct.quantile(.75)),
        "burnout_q75": float(latest_staff.burnout_index.quantile(.75)),
    }


def _action(priority: str, issue: str, evidence: str, period: str, geography: str, action: str, rationale: str, owner: str, monitor: str, limitation: str) -> dict[str, str]:
    return {"priority": priority, "issue": issue, "evidence": evidence, "period": period, "geography": geography, "suggested_action": action, "rationale": rationale, "responsible_stakeholder": owner, "monitoring_indicator": monitor, "limitation": limitation}


def generate_recommendations(
    region: pd.Series,
    thresholds: dict[str, float],
    workforce: pd.Series | None = None,
    forecast: pd.Series | None = None,
    comparison_2019: pd.Series | None = None,
    sustainability_estimates: pd.DataFrame | None = None,
    capacity_scenario: dict[str, Any] | None = None,
    inventory_scenario: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    """Generate evidence-specific, relative alerts; no root-cause or intervention claims."""
    country = str(region.get("country_name", "Selected country"))
    code = str(region.get("system_code", "Selected fictional region"))
    period = str(region.get("year_quarter", "Latest available quarter"))
    scope = f"{country} — fictional region {code}"
    items: list[dict[str, str]] = []
    wait = float(region.get("elective_wait_weeks", 0))
    if wait >= thresholds["wait_q75_weeks"]:
        items.append(_action("High", "Relative elective waiting-time pressure", f"{wait:.1f} weeks; at or above the latest-Q4 regional 75th percentile ({thresholds['wait_q75_weeks']:.1f} weeks).", period, scope, "Review the elective pathway, demand/capacity assumptions and local patient-level waiting list with service leads.", "A high relative scenario wait warrants investigation, not a prescribed throughput target.", "Elective-care operations lead", "Regional median wait and waiting-list tail by specialty", "Regional medians are synthetic and are not patient-level or actual national measures."))
    ed = float(region.get("ed_4hr_pct", 100))
    if ed <= thresholds["ed_q25_pct"]:
        items.append(_action("Watch", "Relative emergency access pressure", f"{ed:.1f}% within four hours; at or below the latest-Q4 regional 25th percentile ({thresholds['ed_q25_pct']:.1f}%).", period, scope, "Investigate demand, flow and service context using local operational data.", "ED four-hour performance measures admitted, transferred or discharged within four hours, not first clinician contact.", "Emergency care operations lead", "ED four-hour measure with arrivals, case mix and disposition volumes", "Synthetic regional data cannot identify operational causes."))
    capacity = float(region.get("capacity_strain_index", 0))
    if capacity >= thresholds["capacity_q75"]:
        items.append(_action("Watch", "High relative capacity strain index", f"Index {capacity:.1f}/100; latest-Q4 regional 75th percentile is {thresholds['capacity_q75']:.1f}.", period, scope, "Review the ICU, ED and elective-wait components separately before setting a local review priority.", "The index averages fixed pre-pandemic empirical percentile scores for three service metrics.", "Regional operations and clinical governance", "All three raw capacity components and the composite trend", "Analytical construct only; not a validated clinical standard and not a general bed occupancy measure."))
    if workforce is not None and not workforce.empty:
        vacancy = float(workforce.get("vacancy_rate_pct", 0))
        burnout = float(workforce.get("burnout_index", 0))
        if vacancy >= thresholds["vacancy_q75_pct"] or burnout >= thresholds["burnout_q75"]:
            items.append(_action("Watch", "Workforce pressure signal", f"Vacancy {vacancy:.1f}% (Q75 {thresholds['vacancy_q75_pct']:.1f}%); burnout {burnout:.1f}/100 (Q75 {thresholds['burnout_q75']:.1f}).", f"Annual Q4 survey {int(workforce.get('survey_year', 0))}", scope, "Review staffing establishment, vacancies, workload and staff feedback with workforce representatives.", "Vacancy and burnout are reported separately; their association does not establish cause.", "Workforce director and staff representatives", "Vacancy rate, burnout survey and staffing coverage", "Synthetic annual Q4 survey values; not quarterly staffing measures or current real-world staffing."))
    los = float(region.get("avg_length_of_stay_days", 0))
    readmit = float(region.get("readmission_30d_pct", 0))
    if los >= thresholds["los_q75_days"] and readmit >= thresholds["readmission_q75_pct"]:
        items.append(_action("Watch", "Length-of-stay and readmission review", f"Average stay {los:.1f} days (Q75 {thresholds['los_q75_days']:.1f}); 30-day readmission {readmit:.1f}% (Q75 {thresholds['readmission_q75_pct']:.1f}%).", period, scope, "Assess discharge coordination and readmission context while protecting clinical appropriateness and patient safety.", "The paired relative signal is a review prompt, not proof of avoidable stay or preventable readmission.", "Clinical quality and discharge coordination teams", "Length of stay and 30-day readmission by appropriate case mix", "Both indicators are synthetic regional summaries; no patient-level case mix or causal evidence."))
    if forecast is not None and not forecast.empty:
        change = float(forecast.get("expected_change_weeks", 0))
        risk = str(forecast.get("risk_label", ""))
        if change >= 1.0:
            items.append(_action("High" if risk == "High combined pressure and deterioration" else "Watch", "Forecasted elective wait deterioration", f"Predicted change +{change:.1f} weeks; label: {risk}.", f"Origin {forecast.get('forecast_origin', '2024 Q4')}; target {forecast.get('target_quarter', '2025 Q1')}", scope, "Review the forecast alongside local waiting-list data and capacity plans; assign a human analyst to verify inputs.", "Random Forest is a scenario forecast validated on later quarters in known fictional regions.", "Elective-care planning lead", "Actual waiting-list trajectory and subsequent quarterly median wait", "2025 Q1 actual outcomes are not included; forecast is not a live 2026 prediction or calibrated risk probability."))
    if comparison_2019 is not None and not comparison_2019.empty:
        old_spend = float(comparison_2019.get("health_spend_per_capita_usd_2019", 0))
        new_spend = float(comparison_2019.get("health_spend_per_capita_usd_2024", 0))
        old_wait = float(comparison_2019.get("elective_wait_weeks_2019", 0))
        new_wait = float(comparison_2019.get("elective_wait_weeks_2024", 0))
        if new_spend > old_spend and new_wait > old_wait:
            items.append(_action("Context", "Spending and waiting-time co-movement", f"Annualised nominal spend/person changed ${old_spend:,.0f}→${new_spend:,.0f}; mean regional median wait {old_wait:.1f}→{new_wait:.1f} weeks (2019–2024).", "2019 vs 2024", scope, "Review case mix, input prices, allocation and delivery bottlenecks with finance and operations; do not equate spend with waste.", "Co-occurring changes can motivate inquiry but do not demonstrate that spending caused waits or wastage.", "Finance and service operations leads", "Nominal spend, wait by specialty, price/case mix and service activity", "All performance and spending values are synthetic; spending is nominal and annualised."))
    if sustainability_estimates is not None and not sustainability_estimates.empty:
        sub = sustainability_estimates.loc[sustainability_estimates.coverage_pct.lt(100)]
        if not sub.empty:
            indicator = str(sub.iloc[0].get("indicator", "JMP service indicator"))
            value = float(sub.iloc[0].coverage_pct)
            year = int(sub.iloc[0].year)
            items.append(_action("Context", "Country-level environmental service reference", f"JMP {indicator}: {value:.1f}% basic service coverage, reference year {year}.", str(year), f"Real-world country reference: {country}", "If relevant, verify local facility service readiness with facility-level audits before planning remedial work.", "JMP country estimates concern service availability and can contextualize but cannot be assigned to this fictional region.", "Sustainability and facility management leads", "Facility-level service audit for the selected service", "Real external country estimate; incomplete coverage, varying years; not waste mass, consumption or a fictional-region observation."))
    if capacity_scenario:
        released = float(capacity_scenario.get("bed_days_released", 0))
        items.append(_action("Context", "User-entered capacity scenario", f"Hypothetical calculation releases {released:,.0f} bed-days for the entered admissions/LOS assumptions.", "User-entered scenario", scope, "Check proposed LOS and assumptions with clinical, staffing and supply leaders before considering any change.", "Scenario arithmetic is not evidence that LOS can safely be reduced or that savings will be realized.", "Clinical governance, nursing and operations", "Patient safety, readmissions, staffing and local resource use", "Input data are hypothetical and do not represent measured admissions or bed occupancy."))
    if inventory_scenario:
        status = str(inventory_scenario.get("stockout_status", ""))
        gap = float(inventory_scenario.get("reorder_point_gap_units", 0))
        exposure = float(inventory_scenario.get("potential_expiry_exposure_units", 0))
        if "stockout" in status.lower() or "zero projected buffer" in status.lower():
            items.append(_action("High", "Hypothetical inventory shortage signal", f"{inventory_scenario.get('item_name')}: {status}; threshold gap {gap:g} units.", "User-entered scenario", scope, "Authorized procurement/pharmacy staff should verify usable stock, open orders, demand and lead time; consider approved redistribution if appropriate.", "This is an input-driven screening calculation, not a stockout observation or purchase order.", "Procurement and pharmacy teams", "Physical stock, confirmed orders, demand and supplier status", "Hypothetical inputs; basic rule assumes constant demand/lead time and no open orders."))
        elif inventory_scenario.get("reorder_review"):
            items.append(_action("Watch", "Hypothetical reorder review", f"{inventory_scenario.get('item_name')}: inventory is at/below reorder point; threshold gap {gap:g} units.", "User-entered scenario", scope, "Review inventory position, confirmed orders, pack sizes, expiry and clinical criticality before any order decision.", "A reorder-point gap is not an optimized order quantity.", "Procurement and pharmacy teams", "Available stock, stock on order and demand", "Hypothetical scenario; this simple calculation does not optimize order size."))
        if exposure > 0:
            items.append(_action("Watch", "Hypothetical expiry exposure", f"{inventory_scenario.get('item_name')}: {exposure:g} units potentially at risk under entered demand/FEFO assumptions.", "User-entered scenario", scope, "Verify batch-level expiry and FEFO rotation; consider authorized redistribution before expiry.", "Estimate assumes constant demand and stock rotation; it is not measured waste.", "Pharmacy and procurement teams", "Batch-level expiry, usable quantity and consumption", "Aggregate inputs cannot determine exact expiry loss."))
    items.sort(key=lambda item: (PRIORITY_ORDER[item["priority"]], item["issue"]))
    return items


def render_management_brief(
    region: pd.Series,
    recommendations: list[dict[str, str]],
    forecast: pd.Series | None = None,
    capacity_scenario: dict[str, Any] | None = None,
    inventory_scenario: dict[str, Any] | None = None,
) -> str:
    """Render a concise, data-specific downloadable Markdown decision brief."""
    lines = [
        "# CareOptima AI — Management review brief", "",
        "> Synthetic hackathon scenario data — not actual country performance.", "",
        f"- Selected fictional system: **{region.get('country_name', 'N/A')} / {region.get('system_code', 'N/A')}**",
        f"- Observed scenario quarter: **{region.get('year_quarter', 'N/A')}**",
        f"- Regional median elective wait: **{float(region.get('elective_wait_weeks', float('nan'))):.1f} weeks**",
        f"- ED four-hour measure: **{float(region.get('ed_4hr_pct', float('nan'))):.1f}%**",
        f"- Capacity strain: **{float(region.get('capacity_strain_index', float('nan'))):.1f}/100** (relative analytical index)",
        "", "## Forecast", "",
    ]
    if forecast is None or forecast.empty:
        lines.append("No forecast row is available for the selected region.")
    else:
        lines += [
            f"Selected model: **{forecast.get('risk_label', 'N/A')}**; origin {forecast.get('forecast_origin', 'N/A')} to target {forecast.get('target_quarter', 'N/A')}. ",
            f"Predicted wait {float(forecast.get('predicted_wait_weeks', float('nan'))):.1f} weeks; change {float(forecast.get('expected_change_weeks', float('nan'))):+.1f} weeks.",
            "This is a synthetic scenario forecast; 2025 Q1 actual outcomes are not supplied and the model is not a current 2026 forecast.",
        ]
    lines += ["", "## Entered scenarios", ""]
    if capacity_scenario:
        lines.append(f"Capacity simulator: {capacity_scenario['bed_days_released']:,.0f} hypothetical bed-days released; resource savings are conditional on user-entered marginal factors and fixed admissions.")
    else:
        lines.append("No capacity scenario has been entered in this session.")
    if inventory_scenario:
        lines.append(f"Inventory planner: {inventory_scenario['item_name']} — {inventory_scenario['stockout_status']}; reorder-point gap {inventory_scenario['reorder_point_gap_units']:g} units. These are hypothetical facility inputs, not measured inventory.")
    else:
        lines.append("No inventory scenario has been entered in this session.")
    lines += ["", "## Prioritized investigation prompts", ""]
    if recommendations:
        for number, item in enumerate(recommendations, 1):
            lines += [
                f"### {number}. {item['priority']}: {item['issue']}", "",
                f"- Evidence: {item['evidence']} ({item['period']}; {item['geography']})",
                f"- Suggested action: {item['suggested_action']}",
                f"- Responsible: {item['responsible_stakeholder']}",
                f"- Monitor: {item['monitoring_indicator']}",
                f"- Limitation: {item['limitation']}", "",
            ]
    else:
        lines.append("No rule-based review trigger was met for the selected inputs; absence of a prompt is not evidence of absence of operational risk.")
    lines += [
        "## Method and responsible use", "",
        "This brief combines descriptive summaries of simulated challenge data, an independently evaluated chronological forecast, real-world country-level JMP references where explicitly shown, and user-entered hypothetical scenarios. These sources are not statistically combined. Thresholds are relative distribution cutoffs or explicit scenario conventions, not clinical standards. Associations do not establish causes. Human review and local data verification are required before action.",
    ]
    return "\n".join(lines)

