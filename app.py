"""CapaciSus AI — local-first healthcare capacity and sustainability intelligence app."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.app_data import ApplicationDataError, filter_performance, latest_country_estimate, load_app_data
from src.management_brief_pdf import build_management_brief_pdf, management_brief_filename
from src.recommendations import derive_operational_thresholds, generate_recommendations, render_management_brief
from src.scenarios import calculate_capacity_scenario, calculate_inventory_scenario


ROOT = Path(__file__).resolve().parent
SYNTHETIC_NOTICE = "Simulated healthcare performance data — not verified national statistics"
EXTERNAL_NOTICE = "Real-world external reference data — country-level service estimates; not fictional-region observations"
SCENARIO_NOTICE = "Hypothetical facility-input scenario — not observed inventory, resource use or savings"
COLORS = {"navy": "#103A43", "teal": "#16877C", "background": "#F1F5F9", "amber": "#D97706", "red": "#DC2626", "slate": "#64748B"}
RECOVERY_COLORS = {"Returned / improved": "#16877C", "Substantial recovery": "#2F9E75", "Partial recovery": "#D97706", "Limited recovery": "#B45309", "Worsened": "#DC2626", "Not classifiable": "#64748B"}
INDICATOR_LABELS = {
    "basic_water_service_pct": "Basic water services",
    "basic_sanitation_service_pct": "Basic sanitation services",
    "basic_hygiene_service_pct": "Basic hygiene services",
    "basic_environmental_cleaning_service_pct": "Basic environmental cleaning",
    "basic_health_care_waste_management_service_pct": "Basic health-care waste management",
}
COLUMN_LABELS = {
    "country_name": "Country", "system_code": "Fictional region", "system_name": "Health system",
    "year_quarter": "Quarter", "survey_year": "Survey year", "pandemic_phase": "Pandemic phase",
    "icu_occupancy_pct": "ICU occupancy (%)", "ed_4hr_pct": "ED within 4 hours (%)",
    "elective_wait_weeks": "Median elective wait (weeks)", "capacity_strain_index": "Capacity strain index (0–100)",
    "readmission_30d_pct": "30-day readmission (%)", "avg_length_of_stay_days": "Average stay (days)",
    "health_spend_per_capita_usd": "Annualised health spend (USD/person)", "beds_per_1000": "Beds per 1,000 people",
    "burnout_index": "Burnout index (0–100)", "vacancy_rate_pct": "Vacancy rate (%)",
    "doctors_per_1000": "Doctors per 1,000", "nurses_per_1000": "Nurses per 1,000",
    "country": "Country", "iso3": "Country code", "indicator": "Facility service indicator",
    "service_type": "Service area", "service_level": "Service level", "coverage_pct": "Facilities with service (%)",
    "data_class": "Data source", "reference_year": "Reference year", "year": "Year", "quarter": "Quarter",
    "value": "Estimate", "unit": "Unit", "coverage_scope": "Coverage scope", "source_url": "Source",
    "source_publication_date": "Publication date", "retrieval_date": "Retrieved",
    "interpretation": "Interpretation", "countries_with_estimates": "Countries with estimates",
    "countries_without_estimate": "Countries without estimates", "min_reference_year": "Earliest reference year",
    "max_reference_year": "Latest reference year", "rows": "Estimate rows", "challenge_countries_total": "Challenge countries",
    "recovery_pct": "Recovery from 2021 deterioration (%)", "recovery_category": "Recovery status",
    "wait_2019_weeks": "2019 median wait (weeks)", "wait_2021_weeks": "2021 median wait (weeks)",
    "wait_2024_weeks": "2024 median wait (weeks)", "remaining_gap_2024_weeks": "2024 gap to baseline (weeks)",
    "strictly_recovered_to_2019": "At/below 2019 baseline", "initial_deterioration_weeks": "2019–2021 increase (weeks)",
    "actual_wait_weeks": "Observed next-quarter wait (weeks)", "selected_predicted_weeks": "Selected model (weeks)",
    "persistence_predicted_weeks": "Persistence baseline (weeks)", "target_quarter_label": "Target quarter",
    "origin_quarter": "Forecast origin", "forecast_origin": "Forecast origin", "target_quarter": "Forecast target",
    "current_wait_weeks": "Current wait (weeks)", "predicted_wait_weeks": "Predicted wait (weeks)",
    "expected_change_weeks": "Expected change (weeks)", "risk_label": "Relative risk classification",
    "risk_pressure_threshold_weeks": "Training-data reference threshold (weeks)",
    "health_spend_per_capita_usd_2019": "2019 annualised spend (USD/person)",
    "health_spend_per_capita_usd_2024": "2024 annualised spend (USD/person)",
    "mae_weeks": "Mean absolute error (weeks)", "rmse_weeks": "Root mean squared error (weeks)",
    "r2": "R-squared", "feature": "Model feature", "mae_increase_mean": "Validation MAE increase (weeks)",
    "icu_strain_score": "ICU strain score (0–100)", "ed_strain_score": "ED strain score (0–100)",
    "wait_strain_score": "Elective-wait strain score (0–100)", "recovery_achieved_weeks": "Recovery from peak (weeks)",
    "flagged_count": "Flagged observations", "n": "Observations", "pearson_r": "Pearson correlation",
    "spearman_rho": "Spearman correlation",
    "reference_id": "WHO reference statistic", "definition": "Definition", "population_scope": "Population scope",
    "publication_date": "Publication date", "comparison_group": "Comparison group", "income_group": "Income group",
}


st.set_page_config(page_title="CapaciSus AI", page_icon="CS", layout="wide", initial_sidebar_state="expanded")


@st.cache_data(show_spinner="Loading validated local data and existing analysis outputs…")
def _load_data() -> dict[str, Any]:
    return load_app_data(ROOT)


@st.cache_resource(show_spinner=False)
def _load_model(path: str) -> Any | None:
    try:
        return joblib.load(path)
    except (OSError, ValueError, EOFError, ImportError, AttributeError):
        return None


def _chart(fig: go.Figure, key: str, synthetic: bool = True) -> None:
    fig.update_layout(
        template="plotly_white", margin={"l": 16, "r": 18, "t": 55, "b": 54},
        font={"color": COLORS["navy"], "family": "Inter, Segoe UI, sans-serif", "size": 12},
        title_font={"size": 17, "color": COLORS["navy"]}, legend_title_text="",
        paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF", hoverlabel={"bgcolor": "#FFFFFF", "font_color": COLORS["navy"]},
    )
    fig.update_xaxes(showgrid=False, automargin=True, title_font={"size": 12})
    fig.update_yaxes(gridcolor="#E8EEF1", zerolinecolor="#CBD5E1", automargin=True, title_font={"size": 12}, tickformat=".1f")
    fig.update_traces(hoverlabel={"font": {"size": 12}})
    x_numbers = [value for trace in fig.data if trace.x is not None for value in trace.x if isinstance(value, (int, float, np.integer, np.floating)) and np.isfinite(value)]
    if x_numbers and all(1900 <= value <= 2100 and float(value).is_integer() for value in x_numbers):
        fig.update_xaxes(tickformat=".0f")
    for trace in fig.data:
        if isinstance(trace.hovertemplate, str):
            trace.hovertemplate = trace.hovertemplate.replace(".3f", ".1f").replace(".4f", ".1f")
    if synthetic:
        fig.add_annotation(text=SYNTHETIC_NOTICE, xref="paper", yref="paper", x=0, y=-0.24, showarrow=False, font={"size": 11, "color": COLORS["slate"]}, align="left")
    st.plotly_chart(fig, use_container_width=True, key=key)


def _caption_synthetic(extra: str = "") -> None:
    st.caption(f"{SYNTHETIC_NOTICE}. {extra}".strip())


def _table(frame: pd.DataFrame, height: int = 340) -> None:
    if frame is None or frame.empty:
        st.info("No observations are available for this selection.")
    else:
        hidden_keys = [column for column in frame.columns if (str(column).endswith("_id") and str(column) != "reference_id") or str(column) in {"perf_id", "workforce_id", "date_id"}]
        display = frame.drop(columns=hidden_keys, errors="ignore").copy()
        display.columns = [COLUMN_LABELS.get(str(column), str(column).replace("_", " ").strip().capitalize()) for column in display.columns]
        for column in display.columns:
            if column in {"Year", "Survey year", "Reference year", "Quarter"}:
                numeric_year = pd.to_numeric(display[column], errors="coerce")
                if numeric_year.notna().all():
                    display[column] = numeric_year.round().astype("int64").astype(str)
                continue
            if pd.api.types.is_float_dtype(display[column]):
                display[column] = display[column].round(2)
        st.dataframe(display, use_container_width=True, hide_index=True, height=height)


def _safe(frame: pd.DataFrame | None) -> pd.DataFrame:
    return frame if isinstance(frame, pd.DataFrame) else pd.DataFrame()


def _aggregate_time(frame: pd.DataFrame, metrics: list[str], groups: list[str] | None = None) -> pd.DataFrame:
    if frame.empty:
        return pd.DataFrame()
    group_fields = groups or ["year_quarter"]
    columns = [column for column in metrics if column in frame.columns]
    return frame.groupby(group_fields, as_index=False, observed=True)[columns].mean().sort_values(group_fields)


def _add_phase_context(fig: go.Figure, dates: pd.DataFrame, quarters: list[str]) -> go.Figure:
    """Add unobtrusive acute/recovery bands using the supplied phase calendar."""
    if dates.empty or not quarters:
        return fig
    quarter_dates = dates.drop_duplicates("year_quarter").set_index("year_quarter")
    for phase, color in [("Acute Pandemic", "#FEE2E2"), ("Recovery", "#FEF3C7")]:
        phase_quarters = [q for q in quarters if q in quarter_dates.index and quarter_dates.loc[q, "pandemic_phase"] == phase]
        if phase_quarters:
            fig.add_vrect(x0=phase_quarters[0], x1=phase_quarters[-1], fillcolor=color, opacity=0.38, line_width=0,
                          annotation_text=phase, annotation_position="top left", annotation_font_size=10,
                          annotation_font_color=COLORS["slate"])
    fig.update_xaxes(tickmode="array", tickvals=quarters[::4])
    return fig


def _add_recovery_category(frame: pd.DataFrame) -> pd.DataFrame:
    selected = frame.copy()
    mapping = {
        "returned_or_improved": "Returned / improved", "substantial_recovery": "Substantial recovery",
        "partial_recovery": "Partial recovery", "limited_recovery": "Limited recovery",
        "worsened": "Worsened", "not_classifiable": "Not classifiable",
    }
    if "recovery_category" in selected:
        selected["Recovery status"] = selected.recovery_category.map(mapping).fillna("Not classifiable")
    return selected


def _executive_metrics(data: dict[str, Any]) -> dict[str, Any]:
    """Read headline values from the existing verified analytical outputs."""
    phase = _safe(data["processed"].get("phase_comparison"))
    icu_delta = float("nan")
    if not phase.empty:
        means = phase.groupby("pandemic_phase").icu_occupancy_pct.mean()
        if {"Pre-Pandemic", "Acute Pandemic"}.issubset(means.index):
            icu_delta = float(means["Acute Pandemic"] - means["Pre-Pandemic"])
    wait_change = _safe(data["processed"].get("global_wait_change"))
    wait_delta = float(wait_change.iloc[0]["change_2019_to_2021_weeks"]) if not wait_change.empty else float("nan")
    recovery = _safe(data["processed"].get("country_recovery"))
    recovered = int(recovery["strictly_recovered_to_2019"].fillna(False).sum()) if not recovery.empty else None
    metrics = data["reports"].get("model_metrics", {})
    selected_model = metrics.get("selected_model_by_validation_mae")
    improvement = metrics.get("test_improvement_vs_persistence_pct", {}).get(selected_model) if selected_model else None
    return {"icu_delta_pp": icu_delta, "wait_delta_weeks": wait_delta, "countries_recovered": recovered,
            "countries_total": int(recovery.country_name.nunique()) if not recovery.empty else None,
            "model_name": selected_model, "model_test_improvement_pct": improvement}


def _scope_label(country: str, system_code: str, years: tuple[int, int]) -> str:
    place = "All countries" if country == "All countries" else country
    if system_code != "All regions":
        place += f" · {system_code}"
    return f"{place} · {years[0]}–{years[1]}"


def _sidebar(data: dict[str, Any]) -> tuple[str, str, tuple[int, int], str]:
    with st.sidebar:
        st.markdown("<div class='brand-lockup'><div class='brand-mark'>CS</div><div><strong>CapaciSus AI</strong><small>HEALTHCARE CAPACITY &amp; SUSTAINABILITY INTELLIGENCE</small></div></div><p class='brand-tagline'>Deliver more care.<br>Waste fewer resources.</p>", unsafe_allow_html=True)
        st.markdown("<div class='sidebar-section-label'>WORKSPACE</div>", unsafe_allow_html=True)
        page = st.radio("Navigate", [
            "Executive Overview", "Healthcare Performance", "Capacity Early Warning",
            "Sustainability Intelligence", "Resource & Procurement Planner", "Action Centre",
        ], label_visibility="visible", key="page_navigation")
        countries = sorted(data["health_system"].country_name.dropna().unique().tolist())
        country = st.selectbox("Country context", ["All countries", *countries], index=0)
        systems = data["health_system"]
        if country != "All countries":
            systems = systems.loc[systems.country_name.eq(country)]
        codes = sorted(systems.system_code.dropna().unique().tolist())
        region_code = st.selectbox("Fictional region", ["All regions", *codes], index=0)
        years = st.slider("Performance data period", 2018, 2024, (2018, 2024), step=1)
        st.markdown("<div class='sidebar-section-label'>ANALYSIS SCOPE</div>", unsafe_allow_html=True)
        st.caption("Date range filters healthcare performance views. Model evaluation and external reference years remain fixed and separately labelled.")
        with st.expander("Data Sources & Methodology"):
            st.markdown(
                "**Data sources**\n\n"
                "- **Healthcare Performance Data:** performance, workforce and spending values from the supplied simulated dataset, covering fictional regions. They are not verified national statistics.\n"
                "- **Sustainability Reference Data:** WHO/UNICEF JMP and WHO healthcare-waste references. These external sources are kept separate from fictional-region outcomes.\n"
                "- **Illustrative Facility Scenarios:** planner inputs are user-entered assumptions, not measured facility activity or realized savings.\n\n"
                "**Analytical methods and limitations**\n\n"
                "Country/quarter summaries use equal regional averages; annual performance uses quarterly means. The capacity strain index uses three equally weighted empirical percentiles fixed to pooled pre-pandemic observations. Recovery percent is (2021 wait − 2024 wait)/(2021 wait − 2019 wait) × 100.\n\n"
                "**Predictive Capacity Intelligence** predicts the next consecutive quarter for known fictional regions, with chronological target-year splits and a persistence comparator. Annual Q4 workforce values are used only when strictly prior to forecast origin. Forecasts are historical model evaluations and demonstrations, not live predictions; model importance is associative, not causal.\n\n"
                "Scenario calculators use user-entered assumptions. Results are not realized savings, optimized orders, clinical targets or automated decisions. Human review and local verification are required."
            )
        return page, country, years, region_code


def _navigate_to(page: str) -> None:
    """Set the existing sidebar route from a contextual shortcut."""
    st.session_state["page_navigation"] = page


def _filter_scope(data: dict[str, Any], country: str, years: tuple[int, int], region_code: str) -> pd.DataFrame:
    return filter_performance(data["performance"], country, region_code, years[0], years[1])


def _selected_region(data: dict[str, Any], country: str, region_code: str) -> tuple[pd.Series, pd.Series | None, pd.Series | None]:
    perf = data["performance"]
    latest = perf.loc[perf.date_id.eq(perf.date_id.max())]
    if country != "All countries":
        latest = latest.loc[latest.country_name.eq(country)]
    if region_code != "All regions":
        latest = latest.loc[latest.system_code.eq(region_code)]
    if latest.empty:
        raise ApplicationDataError("No latest-quarter performance row exists for the selected scope")
    if region_code == "All regions":
        selected = latest.sort_values("capacity_strain_index", ascending=False).iloc[0]
    else:
        selected = latest.iloc[0]
    staff = data["workforce"].loc[data["workforce"].system_id.eq(selected.system_id)].sort_values("survey_year")
    staff_row = staff.iloc[-1] if not staff.empty else None
    forecast_frame = _safe(data["processed"].get("next_quarter_forecasts"))
    forecast_rows = forecast_frame.loc[forecast_frame.system_id.eq(selected.system_id)] if not forecast_frame.empty else pd.DataFrame()
    forecast_row = forecast_rows.iloc[0] if not forecast_rows.empty else None
    return selected, staff_row, forecast_row


def _render_overview(data: dict[str, Any], country: str, years: tuple[int, int], region_code: str) -> None:
    st.title("Executive Overview")
    st.write("A clear view of care access, capacity pressure and responsible resource decisions.")
    st.caption(f"Healthcare Performance Data · {_scope_label(country, region_code, years)}")
    headline = _executive_metrics(data)
    st.subheader("A system-wide access and capacity review is warranted")
    st.caption("Global findings are fixed across the synthetic challenge dataset and do not change with the selected country or region.")
    metric_cols = st.columns(4)
    values = [
        ("Acute ICU occupancy change", "Not available" if pd.isna(headline["icu_delta_pp"]) else f"{headline['icu_delta_pp']:+.1f} pp", "Acute pandemic vs pre-pandemic"),
        ("Elective wait increase", "Not available" if pd.isna(headline["wait_delta_weeks"]) else f"{headline['wait_delta_weeks']:+.1f} weeks", "2019 to 2021"),
        ("At/below 2019 wait baseline", "Not available" if headline["countries_recovered"] is None else f"{headline['countries_recovered']} / {headline['countries_total']}", "Countries by 2024"),
        ("Model MAE improvement", "Not available" if headline["model_test_improvement_pct"] is None else f"{headline['model_test_improvement_pct']:.1f}%", f"{headline['model_name'] or 'Selected model'} vs persistence · held-out 2024"),
    ]
    for col, (label, value, help_text) in zip(metric_cols, values):
        col.metric(label, value, help=help_text)
    if pd.notna(headline["icu_delta_pp"]) and pd.notna(headline["wait_delta_weeks"]):
        st.markdown(
            f"<div class='executive-insight'><span class='eyebrow'>MANAGEMENT FOCUS</span><br>"
            f"Mean ICU occupancy changed <b>{headline['icu_delta_pp']:+.1f} percentage points</b> during the acute phase, while elective waits changed "
            f"<b>{headline['wait_delta_weeks']:.1f} weeks</b> from 2019 to 2021. Review local access pathways, capacity and workforce context together; "
            "protect clinically appropriate care and verify against current operational data.</div>", unsafe_allow_html=True,
        )
    with st.expander("Dataset coverage and interpretation"):
        st.write("The dataset contains 32 country labels, 212 fictional regions and quarterly observations from 2018–2024. Performance, workforce and spending values are simulated and are not verified national statistics. ICU occupancy is not general inpatient bed occupancy; headline aggregates come from existing verified analytical outputs.")
        st.write("Forecast improvement is held-out 2024 mean absolute error relative to persistence. It is historical scenario evaluation, not a live 2026 forecast.")

    perf_scope = _filter_scope(data, country, years, region_code)
    if perf_scope.empty:
        st.warning("No performance rows match the selected filters. Broaden the country, region or period selection.")
        return
    labels = {"elective_wait_weeks": "Elective median wait (weeks)", "ed_4hr_pct": "ED within four hours (%)", "icu_occupancy_pct": "ICU occupancy (%)"}
    metric = st.selectbox("Trend to inspect", list(labels), format_func=labels.get, key="overview_metric")
    trend = _aggregate_time(perf_scope, [metric])
    if not trend.empty:
        _chart(px.line(trend, x="year_quarter", y=metric, markers=True, labels={metric: labels[metric], "year_quarter": "Quarter"}, title=f"Selected-scope trend · {_scope_label(country, region_code, years)}"), "overview_trend")
        _caption_synthetic("Regional observations are averaged; this is not patient-weighted.")

    recovery = _safe(data["processed"].get("country_recovery"))
    if not recovery.empty:
        recovery_plot = _add_recovery_category(recovery)
        recovery_counts = recovery_plot["Recovery status"].value_counts().rename_axis("Recovery status").reset_index(name="Countries")
        st.subheader("Elective recovery status")
        st.caption("Global 2019 baseline comparison through 2024; counts are not narrowed by the selected region filter.")
        recovery_fig = px.bar(recovery_counts, x="Countries", y="Recovery status", color="Recovery status", text="Countries", orientation="h", color_discrete_map=RECOVERY_COLORS, category_orders={"Recovery status": list(RECOVERY_COLORS)}, title="Countries by elective waiting-time recovery status")
        recovery_fig.update_traces(textposition="outside", cliponaxis=False)
        _chart(recovery_fig, "overview_recovery")
        st.caption("Recovery categories are analytical summaries of synthetic country-average regional median waits, not clinical targets.")

    latest = perf_scope.sort_values("date_id").groupby("system_id", as_index=False).tail(1)
    top = latest.sort_values("capacity_strain_index", ascending=False).head(8)
    st.subheader("Priority systems for management investigation")
    _table(top[["country_name", "system_code", "year_quarter", "capacity_strain_index", "elective_wait_weeks", "ed_4hr_pct", "icu_occupancy_pct"]].rename(columns={"capacity_strain_index": "Capacity strain (0–100)", "elective_wait_weeks": "Median elective wait (weeks)", "ed_4hr_pct": "ED within 4h (%)", "icu_occupancy_pct": "ICU occupancy (%)"}))
    _caption_synthetic("Priority order is a relative index ranking, not a clinical triage or validated standard.")
    st.markdown("**Board review prompt:** investigate the selected-scope access and capacity signals with local case mix, demand, staffing and patient-safety evidence before changing service plans.")
    shortcut_cols = st.columns(3)
    shortcut_cols[0].button("Explore performance", on_click=_navigate_to, args=("Healthcare Performance",), key="shortcut_performance")
    shortcut_cols[1].button("Review forecasts", on_click=_navigate_to, args=("Capacity Early Warning",), key="shortcut_forecast")
    shortcut_cols[2].button("Open management actions", on_click=_navigate_to, args=("Action Centre",), key="shortcut_actions")
    with st.expander("How to use this workspace"):
        st.markdown("Start with the global findings, choose a country/region and date window, inspect performance and forecast evidence, then enter facility-specific assumptions in the planner. Review generated prompts in Action Centre. External references and hypothetical inputs remain separated from synthetic performance.")


def _render_performance(data: dict[str, Any], country: str, years: tuple[int, int], region_code: str) -> None:
    st.title("Healthcare Performance Data")
    st.caption("Historical Performance Analysis · descriptive trends, recovery patterns and capacity context")
    perf = _filter_scope(data, country, years, region_code)
    if perf.empty:
        st.warning("No performance data for the current filters.")
        return
    _caption_synthetic(f"Scope: {_scope_label(country, region_code, years)}. Regional rows remain at region-quarter grain before display aggregation.")
    tab_shock, tab_wait, tab_spend, tab_work, tab_disease, tab_capacity = st.tabs(["Pandemic shock", "Elective recovery", "Spending & peers", "Workforce", "Disease trends", "Capacity strain"])
    with tab_shock:
        st.subheader("Acute-care shock")
        display_labels = {"icu_occupancy_pct": "ICU occupancy (%)", "ed_4hr_pct": "ED completed within four hours (%)", "respiratory_illness_pct": "Recorded respiratory consultations (%)"}
        variable = st.selectbox("Quarterly measure", list(display_labels), format_func=display_labels.get, key="shock_metric")
        st.markdown("**Finding:** inspect the acute-period shift against the supplied pre-pandemic baseline; the phase band marks the challenge dataset’s own calendar labels.")
        agg = _aggregate_time(perf, [variable])
        phase_fig = px.line(agg, x="year_quarter", y=variable, markers=True, labels={variable: display_labels[variable], "year_quarter": "Quarter"}, title=f"{display_labels[variable]} over time")
        phase_fig.update_traces(line_color=COLORS["teal"], line_width=2.5, marker_size=5)
        phase_fig = _add_phase_context(phase_fig, data["raw"]["date"], agg.year_quarter.tolist())
        _chart(phase_fig, "performance_shock")
        phase = _safe(data["processed"].get("phase_comparison"))
        if country != "All countries" and not phase.empty:
            phase = phase.loc[phase.country_name.eq(country)]
        if not phase.empty and {"Pre-Pandemic", "Acute Pandemic"}.issubset(set(phase.pandemic_phase)):
            phase_means = phase.groupby("pandemic_phase")[variable].mean()
            delta = float(phase_means["Acute Pandemic"] - phase_means["Pre-Pandemic"])
            st.info(f"**Operational interpretation:** equal-country phase means changed by {delta:+.1f} {('percentage points' if variable != 'respiratory_illness_pct' else 'percentage points')} from pre-pandemic to acute phase. This is descriptive synthetic evidence, not a causal effect.")
        if not phase.empty:
            st.markdown("**Supporting phase summaries**")
            phase_metrics = [c for c in ["icu_occupancy_pct", "ed_4hr_pct", "elective_wait_weeks", "capacity_strain_index"] if c in phase]
            _table(phase[[c for c in ["country_name", "pandemic_phase", *phase_metrics] if c in phase]])
        st.caption("ICU occupancy refers to ICU beds only. ED four-hour performance is the share admitted, transferred or discharged within four hours.")

    with tab_wait:
        st.subheader("Elective backlog and recovery")
        st.markdown("**Finding:** follow the selected-scope regional median wait through the recovery period; country recovery categories use the 2019 baseline and remain global when no country is selected.")
        wait = _aggregate_time(perf, ["elective_wait_weeks"])
        wait_fig = px.line(wait, x="year_quarter", y="elective_wait_weeks", markers=True, title="Quarterly mean of regional median waits", labels={"elective_wait_weeks": "Median wait (weeks)", "year_quarter": "Quarter"})
        wait_fig.update_traces(line_color=COLORS["teal"], line_width=2.5, marker_size=5)
        _add_phase_context(wait_fig, data["raw"]["date"], wait.year_quarter.tolist())
        _chart(wait_fig, "performance_wait")
        selected_annual_wait = perf.groupby("year").elective_wait_weeks.mean()
        if {2019, 2021}.issubset(selected_annual_wait.index):
            st.info(f"**Operational interpretation:** selected-scope annual means changed {selected_annual_wait[2019]:.1f} → {selected_annual_wait[2021]:.1f} weeks (+{selected_annual_wait[2021] - selected_annual_wait[2019]:.1f}) from 2019 to 2021. This is a regional-summary comparison, not a pooled patient median.")
        rec = _safe(data["processed"].get("country_recovery"))
        if country != "All countries" and not rec.empty:
            rec = rec.loc[rec.country_name.eq(country)]
        if not rec.empty:
            cols = [c for c in ["country_name", "wait_2019_weeks", "wait_2021_weeks", "wait_2024_weeks", "remaining_gap_2024_weeks", "recovery_pct", "recovery_category"] if c in rec]
            _table(_add_recovery_category(rec)[[c for c in cols if c != "recovery_category"] + (["Recovery status"] if "recovery_category" in rec else [])])
        nordic = _safe(data["processed"].get("nordic_wait_quarterly"))
        nordic = nordic.loc[nordic.year.ge(2021)] if not nordic.empty else nordic
        if not nordic.empty:
            _chart(px.line(nordic, x="year_quarter", y="elective_wait_weeks", color="country_name", markers=True, title="Nordic and Germany trajectory (2021 onward)", labels={"elective_wait_weeks": "Mean regional median wait (weeks)", "year_quarter": "Quarter"}), "nordic_waits")
        uk_eu = _safe(data["processed"].get("uk_eu_trends"))
        if not uk_eu.empty:
            _chart(px.line(uk_eu, x="year", y="elective_wait_weeks", color="comparison_group", markers=True, title="UK vs EU annual mean of regional median waits", labels={"elective_wait_weeks": "Wait (weeks)", "comparison_group": "Group", "year": "Year"}), "uk_eu_waits")
            st.caption("UK/EU comparison is a fixed global benchmark, independent of sidebar country filters; EU excludes the UK.")

    with tab_spend:
        st.subheader("Spending and resource benchmarking")
        years_table = _safe(data["processed"].get("country_year"))
        if country != "All countries" and not years_table.empty:
            years_table = years_table.loc[years_table.country_name.eq(country)]
        if not years_table.empty:
            spend = years_table.groupby(["year", "country_name"], as_index=False).health_spend_per_capita_usd.mean()
            _chart(px.line(spend, x="year", y="health_spend_per_capita_usd", color="country_name" if country == "All countries" else None, markers=True, title="Nominal annualised spending per person", labels={"health_spend_per_capita_usd": "USD/person/year (nominal)", "year": "Year"}), "performance_spending")
        benchmark = _safe(data["processed"].get("income_benchmarks"))
        if not benchmark.empty:
            benchmark_labels = {"health_spend_per_capita_usd": "Annualised health spend (USD/person)", "elective_wait_weeks": "Median elective wait (weeks)", "ed_4hr_pct": "ED completed within four hours (%)", "avg_length_of_stay_days": "Average length of stay (days)", "readmission_30d_pct": "30-day readmission (%)", "beds_per_1000": "Beds per 1,000 people"}
            chosen_metric = st.selectbox("Income-group measure", list(benchmark_labels), format_func=benchmark_labels.get, key="benchmark_metric")
            _chart(px.line(benchmark, x="year", y=chosen_metric, color="income_group", markers=True, title="Equal-country mean by income group", labels={chosen_metric: benchmark_labels[chosen_metric], "year": "Year"}), "income_benchmark")
        st.caption("Spending is nominal annualised USD/person, not PPP/inflation adjusted. Lower spending or shorter stay is not proof of efficiency or waste.")

    with tab_work:
        st.subheader("Workforce intelligence")
        st.markdown("**Finding:** annual Q4 workforce records are shown separately from quarterly service outcomes; associations are descriptive and repeated region-years are not independent.")
        staff = data["workforce"]
        if country != "All countries":
            staff = staff.loc[staff.country_name.eq(country)]
        if region_code != "All regions":
            staff = staff.loc[staff.system_code.eq(region_code)]
        staff = staff.loc[staff.survey_year.between(years[0], years[1])]
        if not staff.empty:
            annual = staff.groupby("survey_year", as_index=False)[["burnout_index", "vacancy_rate_pct", "doctors_per_1000", "nurses_per_1000"]].mean()
            metric = st.selectbox("Annual Q4 workforce measure", ["burnout_index", "vacancy_rate_pct", "doctors_per_1000", "nurses_per_1000"], format_func=lambda k: {"burnout_index": "Burnout index (0–100)", "vacancy_rate_pct": "Vacancy rate (%)", "doctors_per_1000": "Doctors per 1,000", "nurses_per_1000": "Nurses per 1,000"}[k], key="workforce_metric")
            _chart(px.line(annual, x="survey_year", y=metric, markers=True, title="Annual workforce survey (fieldwork in Q4)"), "workforce_trend")
        corr = _safe(data["processed"].get("region_year_join"))
        # The saved region-year table is descriptive and maintains one row per survey-year.
        if country != "All countries" and not corr.empty:
            corr = corr.loc[corr.country_name.eq(country)]
        if region_code != "All regions" and not corr.empty:
            corr = corr.loc[corr.system_code.eq(region_code)]
        if not corr.empty:
            _chart(px.scatter(corr, x="vacancy_rate_pct", y="burnout_index", color="income_group", hover_name="system_code", title="Vacancy vs burnout · repeated annual region-year observations"), "workforce_scatter")
            _table(_safe(data["processed"].get("staffing_correlations")))
        uk_eu_staff = _safe(data["processed"].get("uk_eu_workforce_trends"))
        if not uk_eu_staff.empty:
            _chart(px.line(uk_eu_staff, x="survey_year", y="vacancy_rate_pct", color="comparison_group", markers=True, title="UK vs EU workforce vacancy rates", labels={"vacancy_rate_pct": "Vacancy rate (%)", "survey_year": "Survey year"}), "uk_eu_workforce")
        hi_burnout = _safe(data["processed"].get("uk_vs_high_income_burnout"))
        if not hi_burnout.empty:
            _chart(px.line(hi_burnout.loc[hi_burnout.survey_year.ge(2022)], x="survey_year", y="burnout_index", color="comparison_group", markers=True, title="UK vs other high-income burnout after 2022"), "burnout_hi_income")
        st.caption("Workforce measures are annual Q4 surveys. Pooled/repeated-region correlations are descriptive, not causal or independent observations.")

    with tab_disease:
        st.subheader("Long-running recorded disease indicators")
        st.markdown("**Interpretation:** these are simulated recorded indicators, not verified disease burden; age structure and reporting coverage affect comparisons.")
        disease = _safe(data["processed"].get("disease_who_region_year"))
        if not disease.empty:
            metric = st.selectbox("Recorded indicator", ["cardiovascular_prevalence_pct", "diabetes_prevalence_pct", "cancer_incidence_per_100k"], format_func=lambda k: {"cardiovascular_prevalence_pct": "Cardiovascular prevalence (%)", "diabetes_prevalence_pct": "Age-adjusted adult diabetes prevalence (%)", "cancer_incidence_per_100k": "Recorded cancer incidence per 100,000/year"}[k], key="disease_metric")
            _chart(px.line(disease, x="year", y=metric, color="who_region", markers=True, title="Equal-region mean by supplied WHO region"), "disease_trend")
        cancer = _safe(data["processed"].get("disease_income_year"))
        if not cancer.empty:
            _chart(px.line(cancer, x="year", y="cancer_incidence_per_100k", color="income_band", markers=True, title="Recorded cancer incidence by income band"), "cancer_income")
        st.caption("All disease and performance values are simulated. Cardiovascular and cancer series are crude/age-sensitive; recorded diagnoses do not establish true disease burden. Diabetes is age-adjusted for adults aged 20–79.")

    with tab_capacity:
        st.subheader("Healthcare Capacity Strain Index")
        st.markdown("**Interpretation:** higher values indicate relatively worse ICU occupancy, ED access and elective waiting-time scores. This analytical review aid is not a clinical standard or a general-bed occupancy rate.")
        st.caption("Method: equal mean of three fixed pooled pre-pandemic empirical percentile scores (2018 Q1–2020 Q1).")
        comps = [c for c in ["icu_strain_score", "ed_strain_score", "wait_strain_score", "capacity_strain_index"] if c in perf]
        if comps:
            cap = _aggregate_time(perf, comps)
            _chart(px.line(cap, x="year_quarter", y="capacity_strain_index", markers=True, title="Capacity strain index and fixed baseline reference", labels={"capacity_strain_index": "Index (0–100)", "year_quarter": "Quarter"}), "capacity_strain")
            _table(perf[["country_name", "system_code", "year_quarter", "icu_occupancy_pct", "icu_strain_score", "ed_4hr_pct", "ed_strain_score", "elective_wait_weeks", "wait_strain_score", "capacity_strain_index"]].tail(20))
        sens = _safe(data["processed"].get("capacity_weight_sensitivity"))
        if not sens.empty:
            st.caption("Alternate-weight sensitivity; the displayed index remains the established equal-weight measure.")
            _table(sens)


def _render_forecast(data: dict[str, Any], country: str, region_code: str) -> None:
    st.title("Predictive Capacity Intelligence")
    st.info("The 2025 Q1 demonstration forecasts use 2024 Q4 synthetic observations. Actual 2025 outcomes are not supplied. These are not current 2026 predictions.")
    forecasts = _safe(data["processed"].get("next_quarter_forecasts"))
    metrics = data["reports"].get("model_metrics", {})
    predictions = _safe(data["processed"].get("model_predictions"))
    if forecasts.empty or not metrics:
        st.warning("Saved forecast outputs or model metrics are unavailable. The app will continue without retraining or substituting mock forecasts.")
        return
    scoped = forecasts.copy()
    if country != "All countries":
        scoped = scoped.loc[scoped.country_name.eq(country)]
    if region_code != "All regions":
        scoped = scoped.loc[scoped.system_code.eq(region_code)]
    if scoped.empty:
        st.warning("No forecast row matches the selected region; select another region.")
        return
    risk_order = {"High combined pressure and deterioration": 0, "Elevated persistent pressure": 1, "Deteriorating": 2, "Lower relative risk": 3}
    scoped = scoped.assign(_risk_order=scoped.risk_label.map(risk_order).fillna(4)).sort_values(["_risk_order", "predicted_wait_weeks"], ascending=[True, False])
    st.caption("DEMONSTRATION FORECAST · Origin: 2024 Q4 · Target: 2025 Q1 · Historical held-out 2024 evaluation is shown separately below.")
    selected_code = region_code if region_code != "All regions" else st.selectbox("Forecast region", scoped.system_code.tolist(), key="forecast_region")
    selected = scoped.loc[scoped.system_code.eq(selected_code)].iloc[0]
    selected_country = str(selected.country_name)
    st.markdown(f"### {selected_country} <span class='region-chip'>{selected_code}</span>", unsafe_allow_html=True)
    st.caption(f"Forecast origin **{selected.forecast_origin}** → target **{selected.target_quarter}** · Synthetic fictional-region scenario; no actual 2025 Q1 outcomes are supplied.")
    with st.container(border=True):
        cards = st.columns(4)
        cards[0].metric("Current wait", f"{selected.current_wait_weeks:.1f} weeks")
        cards[1].metric("Forecast wait", f"{selected.predicted_wait_weeks:.1f} weeks")
        cards[2].metric("Expected change", f"{selected.expected_change_weeks:+.1f} weeks")
        cards[3].markdown("**Relative risk**")
        risk_color = COLORS["red"] if "High" in selected.risk_label or "Deteriorating" in selected.risk_label else COLORS["amber"] if "Elevated" in selected.risk_label else COLORS["teal"]
        cards[3].markdown(f"<span class='status-pill' style='--status-color:{risk_color}'>{selected.risk_label}</span>", unsafe_allow_html=True)
    st.caption(f"Heuristic residual range: {selected.validation_residual_p10_heuristic_weeks:.1f}–{selected.validation_residual_p90_heuristic_weeks:.1f} weeks. This is not a calibrated prediction interval. {SYNTHETIC_NOTICE}.")
    st.subheader("Ranked region forecasts")
    forecast_columns = ["country_name", "system_code", "forecast_origin", "target_quarter", "current_wait_weeks", "predicted_wait_weeks", "expected_change_weeks", "risk_label"]
    _table(scoped[[c for c in forecast_columns if c in scoped]], 250)
    st.subheader("Model performance")
    st.caption("Fixed model evaluation uses chronological target-year splits; these results are global and are not filtered to this selection.")
    metric_rows = []
    for split_name, split_label in [("validation_metrics", "Validation 2023"), ("test_metrics_refit_train_plus_validation", "Held-out test 2024")]:
        for model_name, values in metrics.get(split_name, {}).items():
            metric_rows.append({"Split": split_label, "Model": model_name, "n": values["n"], "MAE (weeks)": values["mae_weeks"], "RMSE (weeks)": values["rmse_weeks"], "R-squared": values["r2"], "MAE improvement vs persistence (%)": metrics.get("validation_improvement_vs_persistence_pct" if split_name == "validation_metrics" else "test_improvement_vs_persistence_pct", {}).get(model_name)})
    _table(pd.DataFrame(metric_rows), 250)
    st.caption(f"Selected by validation MAE: {metrics.get('selected_model_by_validation_mae', 'Unavailable')}. R-squared is a fit statistic, not percentage prediction accuracy. Test evaluation is later-quarter performance in known fictional regions.")
    chart_tab, importance_tab, errors_tab, method_tab = st.tabs(["Held-out 2024 predictions", "Feature interpretation", "Error slices", "Method & limitations"])
    with chart_tab:
        test_all = predictions.loc[predictions.split.eq("test")].copy() if not predictions.empty else pd.DataFrame()
        if not test_all.empty:
            st.markdown("**Complete held-out test set · 2024 target quarters**")
            st.caption("Each marker is one fictional region-quarter. No regions are connected across one another; this is separate from the 2025 Q1 demonstration forecast above.")
            scatter = go.Figure()
            scatter.add_trace(go.Scatter(x=test_all.actual_wait_weeks, y=test_all.selected_predicted_weeks, mode="markers", name="Selected model", marker={"color": COLORS["teal"], "size": 7, "opacity": .65}, customdata=test_all[["system_code", "target_quarter_label"]], hovertemplate="Region %{customdata[0]} · %{customdata[1]}<br>Actual %{x:.1f} weeks<br>Predicted %{y:.1f} weeks<extra></extra>"))
            if "persistence_predicted_weeks" in test_all:
                scatter.add_trace(go.Scatter(x=test_all.actual_wait_weeks, y=test_all.persistence_predicted_weeks, mode="markers", name="Persistence baseline", marker={"color": COLORS["slate"], "size": 6, "opacity": .35, "symbol": "circle-open"}, customdata=test_all[["system_code", "target_quarter_label"]], hovertemplate="Region %{customdata[0]} · %{customdata[1]}<br>Actual %{x:.1f} weeks<br>Persistence %{y:.1f} weeks<extra></extra>"))
            plotted_values = [test_all.actual_wait_weeks, test_all.selected_predicted_weeks]
            if "persistence_predicted_weeks" in test_all:
                plotted_values.append(test_all.persistence_predicted_weeks.dropna())
            axis_min = float(min(series.min() for series in plotted_values if not series.empty))
            axis_max = float(max(series.max() for series in plotted_values if not series.empty))
            scatter.add_trace(go.Scatter(x=[axis_min, axis_max], y=[axis_min, axis_max], mode="lines", name="Perfect agreement", line={"color": COLORS["red"], "dash": "dash", "width": 1.5}))
            scatter.update_layout(title="Held-out 2024: actual vs predicted wait", xaxis_title="Observed next-quarter median wait (weeks)", yaxis_title="Predicted next-quarter median wait (weeks)", legend={"orientation": "h", "y": -0.2})
            scatter.update_xaxes(range=[axis_min, axis_max])
            scatter.update_yaxes(range=[axis_min, axis_max], scaleanchor="x", scaleratio=1)
            _chart(scatter, "heldout_scatter")
            selected_test = test_all.loc[test_all.system_code.eq(selected_code)].sort_values("target_quarter_label")
            if not selected_test.empty:
                chronology = go.Figure()
                chronology.add_trace(go.Scatter(x=selected_test.target_quarter_label, y=selected_test.actual_wait_weeks, mode="lines+markers", name="Observed", line={"color": COLORS["navy"], "width": 2.5}))
                chronology.add_trace(go.Scatter(x=selected_test.target_quarter_label, y=selected_test.selected_predicted_weeks, mode="lines+markers", name="Selected model", line={"color": COLORS["teal"], "width": 2.5, "dash": "dash"}))
                chronology.update_layout(title=f"Chronological held-out 2024 results · {selected_code}", xaxis_title="Target quarter", yaxis_title="Median elective wait (weeks)")
                _chart(chronology, "selected_region_test_timeline")
        else:
            st.info("No held-out test predictions are available in the saved analysis output.")
        comparison_fig = px.bar(pd.DataFrame(metric_rows), x="Model", y="MAE (weeks)", color="Split", barmode="group", color_discrete_map={"Validation 2023": COLORS["amber"], "Held-out test 2024": COLORS["teal"]}, title="Mean absolute error by model and evaluation period", labels={"MAE (weeks)": "Mean absolute error (weeks)"})
        _chart(comparison_fig, "forecast_model_comparison")
    with importance_tab:
        importance = _safe(data["processed"].get("random_forest_permutation_importance_validation"))
        if not importance.empty:
            top = importance.nlargest(15, "mae_increase_mean").sort_values("mae_increase_mean")
            _chart(px.bar(top, x="mae_increase_mean", y="feature", orientation="h", title="Random Forest permutation importance on validation data", labels={"mae_increase_mean": "Increase in validation MAE when permuted (weeks)"}), "forecast_feature_importance")
        ridge = _safe(data["processed"].get("ridge_coefficients"))
        if not ridge.empty:
            _table(ridge.head(15))
        st.caption("Permutation importance and standardized Ridge coefficients describe model associations, not causal effects. Importance is evaluated on validation observations, never test outcomes.")
    with errors_tab:
        slices = metrics.get("test_error_slices", {})
        error_country = pd.DataFrame(slices.get("country_name", []))
        if country != "All countries" and not error_country.empty:
            error_country = error_country.loc[error_country.country_name.eq(country)]
        st.markdown("Held-out 2024 test MAE by country")
        _table(error_country)
        st.markdown("Held-out 2024 test MAE by income group")
        _table(pd.DataFrame(slices.get("income_group", [])))
        st.markdown("Held-out 2024 test MAE by actual wait band")
        _table(pd.DataFrame(slices.get("actual_wait_band", [])))
    with method_tab:
        st.markdown(f"**Target:** {metrics.get('target_definition', 'Unavailable')}.")
        st.markdown(f"**Chronology:** {metrics.get('split_method', 'Unavailable')} — counts `{json.dumps(metrics.get('split_counts', {}))}`.")
        st.markdown(f"**Workforce rule:** {metrics.get('feature_policy', 'Unavailable')} Same-quarter Q4 workforce inputs excluded.")
        st.markdown(f"**Fitted model artifact:** {'available and loaded' if data.get('loaded_model') else 'not available; static verified outputs remain usable'}.")
        for limitation in metrics.get("limitations", []):
            st.markdown(f"- {limitation}")


def _render_sustainability(data: dict[str, Any], country: str) -> None:
    st.title("Sustainability Reference Data")
    st.info(EXTERNAL_NOTICE)
    st.markdown("JMP basic-service indicators describe availability of services at healthcare facilities. They do **not** measure waste mass, water consumption, energy use, or the fictional regions in the synthetic data.")
    global_2025 = _safe(data["processed"].get("jmp_global_2025"))
    latest = _safe(data["processed"].get("jmp_latest_country_estimates"))
    availability = _safe(data["processed"].get("jmp_country_indicator_coverage"))
    coverage = _safe(data["processed"].get("jmp_indicator_coverage"))
    if not global_2025.empty:
        st.subheader("Global 2025 healthcare-facility basic-service estimates")
        st.markdown("**Service availability—not resource consumption or waste generated.**")
        global_plot = global_2025.copy()
        global_plot["Indicator"] = global_plot.indicator.map(INDICATOR_LABELS).fillna(global_plot.indicator)
        global_plot["Estimate label"] = global_plot.apply(lambda row: f"{row['value']:g}%", axis=1)
        reference_fig = px.bar(global_plot.sort_values("value"), x="value", y="Indicator", orientation="h", text="Estimate label", color_discrete_sequence=[COLORS["teal"]], labels={"value": "Healthcare facilities with basic service (%)", "Indicator": "Service"}, title="Global facility-service availability · reference year 2025")
        reference_fig.update_traces(textposition="outside", cliponaxis=False)
        _chart(reference_fig, "jmp_global_estimates", synthetic=False)
        with st.expander("Definitions, dates and source metadata"):
            _table(global_plot[[c for c in ["Indicator", "value", "unit", "reference_year", "coverage_scope", "source_publication_date", "retrieval_date", "interpretation", "source_url"] if c in global_plot]], 250)
    if not coverage.empty:
        st.subheader("Country coverage across the 32 challenge-country codes")
        coverage_display = coverage.copy()
        coverage_display["indicator"] = coverage_display.indicator.map(INDICATOR_LABELS).fillna(coverage_display.indicator)
        _table(coverage_display.rename(columns={"indicator": "Service indicator"}))
        st.caption("Coverage varies by service and year; unavailable data remain missing rather than zero.")
    indicators = sorted(latest.indicator.dropna().unique().tolist()) if not latest.empty else []
    if indicators:
        chosen_indicator = st.selectbox("Country indicator", indicators, format_func=lambda key: INDICATOR_LABELS.get(key, key), key="jmp_indicator")
        years = sorted(latest.loc[latest.indicator.eq(chosen_indicator), "year"].dropna().astype(int).unique().tolist())
        chosen_year = st.selectbox("Reference year (exact year only)", years, index=len(years) - 1 if years else 0, key="jmp_year") if years else None
        same_year = latest.loc[latest.indicator.eq(chosen_indicator) & latest.year.eq(chosen_year)].copy() if chosen_year is not None else pd.DataFrame()
        all_codes = set(data["raw"]["country"].iso3.dropna())
        available_codes = set(same_year.iso3.dropna()) if not same_year.empty else set()
        available_col, missing_col = st.columns(2)
        available_col.metric("Countries with an estimate", f"{len(available_codes)} / {len(all_codes)}", help=f"{INDICATOR_LABELS.get(chosen_indicator, chosen_indicator)} · exact reference year {chosen_year}")
        missing_col.metric("Unavailable for selected year", len(all_codes - available_codes), help="Not zero; another year is not substituted.")
        st.subheader("Country comparison — exact selected reference year")
        st.caption(f"{INDICATOR_LABELS.get(chosen_indicator, chosen_indicator)} · {chosen_year}. Missing estimates remain unavailable; no other year is substituted.")
        if country != "All countries" and not same_year.empty:
            country_rows = same_year.loc[same_year.country.eq(country)]
            _table(country_rows[[c for c in ["country", "iso3", "year", "service_type", "service_level", "coverage_pct", "data_class"] if c in country_rows]])
            if country_rows.empty:
                st.info(f"No {chosen_indicator} estimate for {country} in {chosen_year}; not interpreted as zero.")
        else:
            if same_year.empty:
                st.info(f"No {INDICATOR_LABELS.get(chosen_indicator, chosen_indicator)} country estimates are available for {chosen_year}; unavailable is not zero.")
            if not same_year.empty:
                country_fig = px.bar(same_year.sort_values("coverage_pct"), x="coverage_pct", y="country", orientation="h", text="coverage_pct", title=f"{INDICATOR_LABELS.get(chosen_indicator, chosen_indicator)} · {chosen_year}", labels={"coverage_pct": "Facilities with service (%)", "country": "Country"}, color_discrete_sequence=[COLORS["teal"]])
                country_fig.update_traces(texttemplate="%{x:.1f}%", textposition="outside", cliponaxis=False)
                _chart(country_fig, "jmp_country_comparison", synthetic=False)
            _table(same_year[[c for c in ["country", "iso3", "year", "service_type", "service_level", "coverage_pct", "data_class"] if c in same_year]])
        if not availability.empty:
            indicator_coverage = availability.loc[availability.indicator.eq(chosen_indicator)]
            indicator_coverage = indicator_coverage.copy()
            indicator_coverage["indicator"] = indicator_coverage.indicator.map(INDICATOR_LABELS).fillna(indicator_coverage.indicator)
            _table(indicator_coverage, 240)
    who = _safe(data["processed"].get("who_waste_reference"))
    if not who.empty:
        st.subheader("WHO healthcare-waste reference statistics")
        who_display = who.copy()
        who_display["reference_id"] = who_display.reference_id.map({
            "waste_general_share": "General / non-hazardous share",
            "waste_hazardous_share": "Hazardous share",
            "hazardous_waste_high_income_upper_average": "High-income hazardous waste per bed-day",
            "hazardous_waste_low_income_average": "Low-income hazardous waste per bed-day",
        }).fillna(who_display.reference_id)
        who_display["value"] = who_display.apply(lambda row: f"{row['value']:g} {row['unit']}", axis=1)
        with st.expander("WHO contextual reference values and definitions", expanded=True):
            _table(who_display, 245)
        st.caption("WHO figures are broad contextual references—not national measurements, fictional-region values, or marginal avoidable resource factors.")
    st.markdown("Sources: [WHO/UNICEF JMP healthcare-facility data](https://washdata.org/data/healthcare) · [JMP data API](https://washdata.org/data/api) · [WHO healthcare-waste fact sheet](https://www.who.int/news-room/fact-sheets/detail/health-care-waste/).")
    audit = data["reports"].get("external_audit", {})
    if audit:
        st.caption(f"JMP extract retrieval date: {audit.get('retrieval_date', 'as documented')}; 32 challenge-country coverage varies by indicator. See `docs/SUSTAINABILITY_DATA_SOURCES.md` for provenance and missingness.")
    st.warning("Do not join these country references to fictional health-system regions, infer waste quantities from service coverage, or translate WHO broad averages into automatic savings.")


def _render_planner(data: dict[str, Any], country: str, region_code: str) -> None:
    st.title("Illustrative Facility Scenarios")
    st.caption("Both tools use hypothetical facility inputs. No measured admissions, general bed occupancy, inventory, waste, water use, energy use or procurement transactions are present in the challenge dataset.")
    try:
        selected, _, _ = _selected_region(data, country, region_code)
        selected_id = str(selected.get("system_id", ""))
        los_reference = float(selected.avg_length_of_stay_days)
        reference_note = f"Starting LOS reference from selected synthetic region at {selected.year_quarter}: {los_reference:.1f} days; admissions remain user-entered."
    except (ApplicationDataError, TypeError, ValueError):
        selected_id = ""
        los_reference = 5.0
        reference_note = "No selected regional LOS available; 5 days is an illustrative starting input."
    stored_capacity = st.session_state.get("capacity_scenario")
    stored_inventory = st.session_state.get("inventory_scenario")
    if stored_capacity and st.session_state.get("capacity_scenario_region") != selected_id:
        st.info("A capacity scenario from another selected region is retained in session state but is not shown here. Recalculate it for the current region before using it.")
        stored_capacity = None
    if stored_inventory and st.session_state.get("inventory_scenario_region") != selected_id:
        st.info("An inventory scenario from another selected region is retained in session state but is not shown here. Recalculate it for the current region before using it.")
        stored_inventory = None
    tab_capacity, tab_inventory = st.tabs(["Capacity & sustainable resource scenario", "Smart procurement & inventory"])
    with tab_capacity:
        st.subheader("Bed-day capacity scenario")
        st.caption(reference_note)
        st.info("The starting length of stay may come from the selected synthetic region; all admissions and resource factors below are hypothetical user inputs, not measured facility data.")
        with st.form("capacity_scenario_form"):
            admissions = st.number_input("Annual inpatient admissions (hypothetical)", min_value=0, value=1000, step=100)
            current_los = st.number_input("Current average length of stay (days)", min_value=0.1, max_value=365.0, value=max(0.1, min(365.0, los_reference)), step=0.1)
            proposed_los = st.number_input("Hypothetical clinically appropriate proposed LOS (days)", min_value=0.1, max_value=float(max(current_los, 0.1)), value=float(max(0.1, round(current_los * .9, 1))), step=0.1)
            st.markdown("**Optional facility-specific marginal factors**")
            c1, c2 = st.columns(2)
            water_supplied = c1.checkbox("Provide water factor", key="water_factor_supplied")
            water = c1.number_input("Water (litres / avoidable bed-day)", min_value=0.0, value=0.0, step=1.0)
            electricity_supplied = c2.checkbox("Provide electricity factor", key="electricity_factor_supplied")
            electricity = c2.number_input("Electricity (kWh / avoidable bed-day)", min_value=0.0, value=0.0, step=1.0)
            waste_supplied = c1.checkbox("Provide waste factor", key="waste_factor_supplied")
            waste = c1.number_input("Waste (kg / avoidable bed-day)", min_value=0.0, value=0.0, step=0.1)
            cost_supplied = c2.checkbox("Provide variable-cost factor", key="cost_factor_supplied")
            cost = c2.number_input("Variable operating cost (USD / avoidable bed-day)", min_value=0.0, value=0.0, step=1.0)
            submitted = st.form_submit_button("Calculate scenario", type="primary")
        if submitted:
            try:
                scenario = calculate_capacity_scenario(admissions, current_los, proposed_los, water, electricity, waste, cost)
                st.session_state["capacity_scenario"] = scenario
                st.session_state["capacity_scenario_region"] = selected_id
                st.session_state["capacity_inputs"] = {"annual_admissions": admissions, "current_los_days": current_los, "proposed_los_days": proposed_los, "water_litres_per_bed_day": water, "electricity_kwh_per_bed_day": electricity, "waste_kg_per_bed_day": waste, "variable_cost_per_bed_day": cost}
                st.session_state["capacity_factors_supplied"] = {"Water": water_supplied, "Electricity": electricity_supplied, "Waste": waste_supplied, "Variable cost": cost_supplied}
            except ValueError as exc:
                st.error(str(exc))
        scenario = stored_capacity if not submitted else st.session_state.get("capacity_scenario")
        if submitted:
            scenario = st.session_state.get("capacity_scenario")
        if scenario:
            _caption_synthetic(SCENARIO_NOTICE)
            metrics_cols = st.columns(4)
            metrics_cols[0].metric("Baseline bed-days", f"{scenario['baseline_occupied_bed_days']:,.0f}")
            metrics_cols[1].metric("Proposed bed-days", f"{scenario['proposed_occupied_bed_days_fixed_admissions']:,.0f}")
            metrics_cols[2].metric("Potential bed-days released", f"{scenario['bed_days_released']:,.0f}")
            metrics_cols[3].metric("Equivalent bed-years", f"{scenario['equivalent_full_year_beds']:.1f}")
            bedday_fig = go.Figure()
            bedday_fig.add_trace(go.Bar(x=["Baseline", "Proposed at fixed admissions"], y=[scenario["baseline_occupied_bed_days"], scenario["proposed_occupied_bed_days_fixed_admissions"]], marker_color=[COLORS["slate"], COLORS["teal"]], text=[f"{scenario['baseline_occupied_bed_days']:,.0f}", f"{scenario['proposed_occupied_bed_days_fixed_admissions']:,.0f}"], textposition="outside", name="Bed-days"))
            bedday_fig.update_layout(title="Illustrative bed-day comparison", xaxis_title="Scenario", yaxis_title="Bed-days per year", showlegend=False)
            _chart(bedday_fig, "capacity_beddays")
            st.markdown("**Two different uses of released capacity**")
            use_capacity, avoid_use = st.columns(2)
            use_capacity.markdown(f"**Capacity reuse**  \nUp to **{scenario['theoretical_additional_episodes']:,} theoretical episodes** at proposed LOS, only if demand, safe care, staffing, supplies and beds permit.")
            supplied_flags = st.session_state.get("capacity_factors_supplied", {})
            supplied_factors = {"Water": ("potential_water_avoided_litres_fixed_admissions", "L"), "Electricity": ("potential_electricity_avoided_kwh_fixed_admissions", "kWh"), "Waste": ("potential_waste_avoided_kg_fixed_admissions", "kg"), "Variable cost": ("potential_variable_cost_avoided_fixed_admissions", "USD")}
            factor_lines = [f"{label}: **{scenario[key]:,.1f} {unit}**" for label, (key, unit) in supplied_factors.items() if supplied_flags.get(label, False)]
            avoid_use.markdown("**Conditional resource reduction at fixed admissions**  \n" + ("  \n".join(factor_lines) if factor_lines else "No marginal resource factors supplied; potential savings are **not estimated**."))
            if len(factor_lines) < len(supplied_factors):
                st.caption("Unprovided factors are not estimated; they are not interpreted as zero consumption or zero savings. A supplied zero is explicitly shown as a user-entered factor scenario.")
            st.warning("The same released bed-days cannot simultaneously be treated as fully redeployed capacity and guaranteed absolute resource savings. Never use this calculator to prescribe early discharge or a target LOS.")
            st.caption("Formulas: admissions × LOS; released days × user-entered marginal rate; bed-year equivalent = released days / 365; theoretical additional episodes = floor(released days / proposed LOS). Patient safety, case mix, readmissions, workforce and supplies govern real decisions.")
    with tab_inventory:
        st.subheader("Essential-supply inventory screening")
        st.info("Enter current usable stock and facility assumptions. This simple version assumes no confirmed incoming orders or backorders.")
        with st.form("inventory_scenario_form"):
            item = st.text_input("Item name", value="Illustrative essential supply")
            c1, c2 = st.columns(2)
            stock = c1.number_input("Current usable stock (units)", min_value=0.0, value=250.0, step=10.0)
            demand = c2.number_input("Average daily consumption (units/day)", min_value=0.0, value=25.0, step=1.0)
            lead = c1.number_input("Supplier lead time (days)", min_value=0.0, value=7.0, step=1.0)
            safety = c2.number_input("Safety stock (units)", min_value=0.0, value=100.0, step=10.0)
            unit_cost = c1.number_input("Unit cost (USD; illustrative)", min_value=0.0, value=5.0, step=1.0)
            expiring = c2.number_input("Quantity approaching expiry (units)", min_value=0.0, value=20.0, step=1.0)
            expiry_days = c1.number_input("Days until expiry", min_value=0.0, value=30.0, step=1.0)
            earlier = c2.number_input("Earlier-expiry units ahead under FEFO (units)", min_value=0.0, value=0.0, step=1.0)
            inv_submitted = st.form_submit_button("Calculate inventory scenario", type="primary")
        if inv_submitted:
            try:
                result = calculate_inventory_scenario(item, stock, demand, lead, safety, unit_cost, expiring, expiry_days, earlier)
                st.session_state["inventory_scenario"] = result
                st.session_state["inventory_scenario_region"] = selected_id
                st.session_state["inventory_inputs"] = {"item_name": item, "usable_stock": stock, "daily_consumption": demand, "lead_time_days": lead, "safety_stock": safety, "unit_cost": unit_cost, "expiring_quantity": expiring, "days_until_expiry": expiry_days, "earlier_expiring_units": earlier}
            except ValueError as exc:
                st.error(str(exc))
        result = stored_inventory if not inv_submitted else st.session_state.get("inventory_scenario")
        if inv_submitted:
            result = st.session_state.get("inventory_scenario")
        if result:
            _caption_synthetic(SCENARIO_NOTICE)
            cols = st.columns(5)
            cols[0].metric("Stock coverage", "N/A" if result["coverage_days"] is None else f"{result['coverage_days']:.1f} days")
            cols[1].metric("Current usable stock", f"{result['usable_stock_units']:,.0f} units")
            cols[2].metric("Reorder point", f"{result['reorder_point_units']:,.0f} units")
            cols[3].metric("Gap to threshold", f"{result['reorder_point_gap_units']:,.0f} units")
            cols[4].metric("Expiry exposure", f"{result['potential_expiry_exposure_units']:,.0f} units")
            inventory_fig = go.Figure()
            inventory_values = [result["usable_stock_units"], result["lead_time_demand_units"], result["reorder_point_units"], result["projected_stock_before_delivery_units"]]
            inventory_labels = ["Current stock", "Lead-time demand", "Reorder threshold", "Projected at delivery"]
            inventory_colors = [COLORS["teal"], COLORS["amber"], COLORS["navy"], COLORS["red"] if result["projected_stock_before_delivery_units"] <= 0 else COLORS["slate"]]
            inventory_fig.add_trace(go.Bar(x=inventory_labels, y=inventory_values, marker_color=inventory_colors, text=[f"{value:,.0f}" for value in inventory_values], textposition="outside", name="Units"))
            inventory_fig.update_layout(title=f"Inventory screen · {result['item_name']}", xaxis_title="Stock measure", yaxis_title="Units", showlegend=False)
            _chart(inventory_fig, "inventory_comparison")
            if "Potential stockout" in result["stockout_status"]:
                st.error("**High-priority replenishment review:** " + result["stockout_status"])
            elif "Zero projected buffer" in result["stockout_status"]:
                st.warning("**Caution:** " + result["stockout_status"])
            elif result["reorder_review"]:
                st.warning("**Replenishment review indicated:** " + result["stockout_status"])
            else:
                st.success("**No threshold trigger under entered assumptions.** Confirm stock-on-order and clinical criticality before relying on this screen.")
            st.info(f"**Management interpretation:** review {result['item_name']} against verified physical stock, confirmed orders, demand variability and supplier lead time. The calculated gap is not an optimized order quantity.")
            st.write(f"**Lead-time demand:** {result['lead_time_demand_units']:,.1f} units · **Projected stock before delivery:** {result['projected_stock_before_delivery_units']:,.1f} units · **Illustrative gap value:** ${result['illustrative_gap_cost']:,.2f}.")
            st.write(f"**Potential expiry exposure:** {result['potential_expiry_exposure_units']:,.1f} units · illustrative value ${result['potential_expiry_exposure_cost']:,.2f}.")
            st.caption(result["inventory_assumption"] + " " + result["expiry_assumption"])
            if demand == 0:
                st.info("Zero demand: stock coverage is not applicable; review expiry or excess stock instead of dividing by zero.")
            csv = pd.DataFrame([result]).to_csv(index=False)
            st.download_button("Download inventory scenario CSV", csv, file_name="capacisus_hypothetical_inventory_scenario.csv", mime="text/csv", key="inventory_download")
            st.caption("Management prompts only: verify physical stock, orders, expiry and clinical criticality; consider approved FEFO rotation or redistribution. No purchase order is generated.")


def _render_actions(data: dict[str, Any], country: str, region_code: str) -> None:
    st.title("Action Centre")
    try:
        selected, workforce, forecast = _selected_region(data, country, region_code)
    except ApplicationDataError as exc:
        st.warning(str(exc))
        return
    thresholds = derive_operational_thresholds(data["performance"], data["workforce"])
    history = data["performance"].loc[data["performance"].system_id.eq(selected.system_id)]
    annual = history.groupby("year", as_index=False).agg(elective_wait_weeks=("elective_wait_weeks", "mean"), health_spend_per_capita_usd=("health_spend_per_capita_usd", "mean"))
    old = annual.loc[annual.year.eq(2019)]
    new = annual.loc[annual.year.eq(2024)]
    compare = None
    if not old.empty and not new.empty:
        compare = pd.Series({
            "health_spend_per_capita_usd_2019": old.iloc[0].health_spend_per_capita_usd,
            "health_spend_per_capita_usd_2024": new.iloc[0].health_spend_per_capita_usd,
            "elective_wait_weeks_2019": old.iloc[0].elective_wait_weeks,
            "elective_wait_weeks_2024": new.iloc[0].elective_wait_weeks,
        })
    external = _safe(data["processed"].get("jmp_latest_country_estimates"))
    if not external.empty:
        external = external.loc[external.iso3.eq(selected.iso3)]
    selected_id = str(selected.get("system_id", ""))
    capacity_scenario = st.session_state.get("capacity_scenario") if st.session_state.get("capacity_scenario_region") == selected_id else None
    inventory_scenario = st.session_state.get("inventory_scenario") if st.session_state.get("inventory_scenario_region") == selected_id else None
    recs = generate_recommendations(
        selected, thresholds, workforce,
        pd.Series(forecast) if forecast is not None else None,
        compare, external,
        capacity_scenario, inventory_scenario,
    )
    st.markdown("Use this workspace to turn the latest available regional assessment into human-reviewed investigation prompts. The selected region is automatic unless you choose one in the sidebar; the dashboard date filter does not change the assessment quarter used here.")
    st.markdown(f"### Evidence focus · {selected.country_name} <span class='region-chip'>{selected.system_code}</span>", unsafe_allow_html=True)
    st.caption(f"Latest available assessment quarter: {selected.year_quarter} · selected country: {selected.country_name}. The sidebar performance date filter is historical viewing context, not a substitute for this assessment period.")
    if region_code == "All regions":
        st.info("Priority region was selected automatically: among latest-quarter records in the chosen country scope, the app focuses the highest capacity-strain index. Select a specific region in the sidebar to follow another region consistently.")
    else:
        st.caption("The selected fictional region is used consistently for the available performance record, its saved forecast and these management prompts.")
    st.caption("Rules use latest-Q4 2024 cross-region quartiles as relative alert cutoffs, plus explicit model/scenario rules. These are not clinical standards or causal explanations.")
    if not recs:
        st.success("No configured review rule was triggered for this selected region. This is not evidence that the system has no operational risks.")
    for item in recs:
        with st.container(border=True):
            priority_color = COLORS["red"] if item["priority"] == "High" else COLORS["amber"] if item["priority"] == "Watch" else COLORS["teal"]
            st.markdown(f"<span class='status-pill' style='--status-color:{priority_color}'>{item['priority']} priority</span>", unsafe_allow_html=True)
            st.markdown(f"#### {item['issue']}")
            st.markdown("**What is happening? Supporting evidence and threshold**")
            st.write(f"{item['evidence']} · {item['period']} · {item['geography']}")
            st.markdown("**Why does it matter?**")
            st.write(item["rationale"])
            st.markdown("**What should management do?**")
            st.write(item["suggested_action"])
            owner_col, monitor_col = st.columns(2)
            owner_col.markdown("**Responsible stakeholder**")
            owner_col.write(item["responsible_stakeholder"])
            monitor_col.markdown("**Monitoring indicator**")
            monitor_col.write(item["monitoring_indicator"])
            with st.expander("Rationale and limitations"):
                st.warning(item["limitation"])
    brief = render_management_brief(selected, recs, pd.Series(forecast) if forecast is not None else None, capacity_scenario, inventory_scenario)
    pdf_brief = build_management_brief_pdf(selected, recs, pd.Series(forecast) if forecast is not None else None, capacity_scenario, inventory_scenario, external)
    st.download_button("Download Management Brief (PDF)", pdf_brief, file_name=management_brief_filename(str(selected.system_code)), mime="application/pdf", type="primary")
    st.download_button("Download management brief (Markdown)", brief, file_name=f"capacisus_brief_{selected.system_code}.md", mime="text/markdown")
    st.caption("No recommendation automatically changes staffing, discharge, procurement or clinical practice. External sustainability context is separately identified and not imputed to fictional regions.")


def main() -> None:
    st.markdown(f"""
    <style>
    .stApp {{ background: {COLORS['background']}; }}
    [data-testid="stSidebar"] {{ background: #ffffff; }}
    .block-container {{ padding-top: 1.35rem; padding-bottom: 2rem; max-width: 1600px; }}
    h1, h2, h3, h4 {{ color: {COLORS['navy']}; letter-spacing: -0.02em; }}
    h1 {{ font-size: clamp(1.8rem, 2vw, 2.35rem); margin-bottom: .35rem; }}
    h2 {{ font-size: 1.45rem; margin-top: .8rem; }}
    [data-testid="stCaptionContainer"] {{ color: #475569; }}
    [data-testid="stMetric"] {{ background: #ffffff; border: 1px solid #D8E3E7; padding: 12px 14px; border-radius: 10px; min-height: 104px; box-shadow: 0 2px 6px rgba(16,58,67,.04); }}
    [data-testid="stMetricLabel"] {{ color: #475569; font-size: .82rem; min-height: 2.2em; }}
    [data-testid="stMetricValue"] {{ color: {COLORS['navy']}; font-size: clamp(1.2rem, 1.45vw, 1.8rem); overflow-wrap: anywhere; }}
    [data-testid="stSidebar"] [data-testid="stRadio"] label {{ border: 1px solid transparent; border-radius: 8px; padding: .35rem .45rem; margin: .08rem 0; }}
    [data-testid="stSidebar"] [data-testid="stRadio"] label:hover {{ background: #F1F5F9; border-color: #D8E3E7; }}
    [data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {{ color: {COLORS['navy']}; font-weight: 600; }}
    .brand-lockup {{ display:flex; align-items:center; gap:10px; padding:.45rem .2rem .1rem; color:{COLORS['navy']}; }}
    .brand-mark {{ display:grid; place-items:center; width:38px; height:38px; border-radius:12px; background:{COLORS['teal']}; color:#fff; font-size:16px; font-weight:800; letter-spacing:-.04em; }}
    .brand-lockup strong {{ display:block; font-size:19px; letter-spacing:-.03em; }}
    .brand-lockup small {{ display:block; margin-top:2px; color:#64748B; font-size:9px; letter-spacing:.13em; font-weight:700; }}
    .brand-tagline {{ color:#475569; font-size:13px; line-height:1.35; margin: .35rem 0 1rem; }}
    .sidebar-section-label, .eyebrow {{ color:{COLORS['teal']}; font-size:10px; letter-spacing:.12em; font-weight:800; margin:.8rem 0 .25rem; }}
    .executive-insight {{ background:#E7F3F1; border-left:5px solid {COLORS['teal']}; border-radius:8px; padding:16px 18px; margin:.8rem 0 1rem; color:{COLORS['navy']}; line-height:1.55; }}
    .region-chip {{ display:inline-block; vertical-align:middle; padding:3px 9px; border-radius:999px; background:#E7F3F1; color:{COLORS['teal']}; font-size:13px; letter-spacing:0; }}
    .status-pill {{ display:inline-block; max-width:100%; overflow-wrap:anywhere; padding:7px 11px; border-radius:999px; border:1px solid var(--status-color); background:#fff; color:var(--status-color); font-weight:750; font-size:13px; }}
    .stButton > button[kind="primary"], .stDownloadButton > button {{ background: {COLORS['teal']}; color: #ffffff; border: 0; border-radius:8px; font-weight:650; }}
    .stButton > button:hover, .stDownloadButton > button:hover {{ background:#0F6D64; color:#fff; }}
    @media (max-width: 900px) {{ [data-testid="stMetric"] {{ min-height: 90px; padding:10px; }} }}
    </style>
    """, unsafe_allow_html=True)
    st.markdown(f"<div style='font-size:13px;color:{COLORS['teal']};font-weight:700;letter-spacing:.08em'>CAPACISUS AI</div>", unsafe_allow_html=True)
    try:
        data = _load_data()
    except ApplicationDataError as exc:
        st.error(str(exc))
        st.stop()
    if data["missing_optional_files"]:
        with st.sidebar.expander("Optional outputs unavailable"):
            st.caption("Some optional external/analysis/model files were not found; affected views show clear unavailable states rather than invented values.")
            st.write("\n".join(f"- `{item}`" for item in data["missing_optional_files"]))
    if data.get("model_artifact_path"):
        data["loaded_model"] = _load_model(str(data["model_artifact_path"]))
    else:
        data["loaded_model"] = None
    page, country, years, region_code = _sidebar(data)
    if page == "Executive Overview":
        _render_overview(data, country, years, region_code)
    elif page == "Healthcare Performance":
        _render_performance(data, country, years, region_code)
    elif page == "Capacity Early Warning":
        _render_forecast(data, country, region_code)
    elif page == "Sustainability Intelligence":
        _render_sustainability(data, country)
    elif page == "Resource & Procurement Planner":
        _render_planner(data, country, region_code)
    elif page == "Action Centre":
        _render_actions(data, country, region_code)


if __name__ == "__main__":
    main()

