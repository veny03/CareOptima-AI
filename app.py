"""CareOptima AI — local-first Streamlit operations and sustainability app."""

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
from src.recommendations import derive_operational_thresholds, generate_recommendations, render_management_brief
from src.scenarios import calculate_capacity_scenario, calculate_inventory_scenario


ROOT = Path(__file__).resolve().parent
SYNTHETIC_NOTICE = "Synthetic hackathon scenario data — not actual country performance"
EXTERNAL_NOTICE = "Real-world external reference data — country-level service estimates; not fictional-region observations"
SCENARIO_NOTICE = "Hypothetical facility-input scenario — not observed inventory, resource use or savings"
COLORS = {"navy": "#103A43", "teal": "#16877C", "background": "#F1F5F9", "amber": "#D97706", "red": "#DC2626", "slate": "#64748B"}


st.set_page_config(page_title="CareOptima AI", page_icon="CO", layout="wide", initial_sidebar_state="expanded")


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
    fig.update_layout(template="plotly_white", margin={"l": 20, "r": 20, "t": 55, "b": 55}, font={"color": COLORS["navy"]}, legend_title_text="")
    if synthetic:
        fig.add_annotation(text=SYNTHETIC_NOTICE, xref="paper", yref="paper", x=0, y=-0.24, showarrow=False, font={"size": 11, "color": COLORS["slate"]}, align="left")
    st.plotly_chart(fig, use_container_width=True, key=key)


def _caption_synthetic(extra: str = "") -> None:
    st.caption(f"{SYNTHETIC_NOTICE}. {extra}".strip())


def _table(frame: pd.DataFrame, height: int = 340) -> None:
    if frame is None or frame.empty:
        st.info("No observations are available for this selection.")
    else:
        st.dataframe(frame, use_container_width=True, hide_index=True, height=height)


def _safe(frame: pd.DataFrame | None) -> pd.DataFrame:
    return frame if isinstance(frame, pd.DataFrame) else pd.DataFrame()


def _aggregate_time(frame: pd.DataFrame, metrics: list[str], groups: list[str] | None = None) -> pd.DataFrame:
    if frame.empty:
        return pd.DataFrame()
    group_fields = groups or ["year_quarter"]
    columns = [column for column in metrics if column in frame.columns]
    return frame.groupby(group_fields, as_index=False, observed=True)[columns].mean().sort_values(group_fields)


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


def _scope_label(country: str, system_code: str, years: tuple[int, int]) -> str:
    place = "All countries" if country == "All countries" else country
    if system_code != "All regions":
        place += f" · {system_code}"
    return f"{place} · {years[0]}–{years[1]}"


def _sidebar(data: dict[str, Any]) -> tuple[str, str, tuple[int, int], str]:
    with st.sidebar:
        st.markdown("### CareOptima AI")
        st.caption("Deliver more care. Waste fewer resources.")
        st.markdown("---")
        page = st.radio("Navigate", [
            "Executive Overview", "Healthcare Performance", "Capacity Early Warning",
            "Sustainability Intelligence", "Resource & Procurement Planner", "Action Centre",
        ], label_visibility="visible")
        countries = sorted(data["health_system"].country_name.dropna().unique().tolist())
        country = st.selectbox("Country context", ["All countries", *countries], index=0)
        systems = data["health_system"]
        if country != "All countries":
            systems = systems.loc[systems.country_name.eq(country)]
        codes = sorted(systems.system_code.dropna().unique().tolist())
        region_code = st.selectbox("Fictional region", ["All regions", *codes], index=0)
        years = st.slider("Synthetic-data period", 2018, 2024, (2018, 2024), step=1)
        st.markdown("---")
        st.caption("The period selector applies to synthetic performance views. Fixed model test results and external JMP years remain independent and are labelled.")
        with st.expander("About & methodology"):
            st.markdown(
                "**Data layers**\n\n"
                "- Official challenge performance, workforce and spending values describe a simulated scenario and fictional regions.\n"
                "- WHO/UNICEF JMP and WHO statistics are real-world references and are never joined to fictional-region outcomes.\n"
                "- Forecasts are model outputs; planner inputs are hypothetical.\n\n"
                "**Methods**\n\n"
                "Country/quarter summaries use equal regional averages; annual performance uses quarterly means. The capacity strain index uses three equally weighted empirical percentiles fixed to pooled pre-pandemic observations. Recovery percent is (2021 wait − 2024 wait)/(2021 wait − 2019 wait) × 100.\n\n"
                "The forecast predicts the next consecutive quarter for known fictional regions, with chronological target-year splits and a persistence comparator. Annual Q4 workforce values are used only when strictly prior to forecast origin. Model importance is associative, not causal.\n\n"
                "Scenario calculators use user-entered assumptions. Results are not realized savings, optimized orders, clinical targets or automated decisions. Human review and local verification are required."
            )
        return page, country, years, region_code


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
    st.write("Evidence-led healthcare operations and sustainability decision support for regional health authorities.")
    st.info("The challenge performance, workforce and spending data are simulated. Country labels and region names do not make those values actual country outcomes.")
    st.caption(f"Current synthetic-data view: {_scope_label(country, region_code, years)}")
    cols = st.columns(4)
    for col, value, label in zip(cols, ["32", "212", "2018–2024", "5,936"], ["Reference countries", "Fictional regions", "Quarterly scenario span", "Performance rows"]):
        col.metric(label, value)
    findings = data["reports"].get("eda_findings", {}).get("strongest_findings", [])
    st.subheader("Verified global scenario findings")
    st.caption("These computed Stage 3 findings are global and are not narrowed by the selected country or region.")
    if findings:
        cards = st.columns(min(3, len(findings)))
        for i, finding in enumerate(findings):
            with cards[i % len(cards)]:
                st.markdown(f"**{finding.get('title', 'Finding')}**")
                st.metric("Observed value", str(finding.get("actual_value", "Not available")))
                st.caption(f"{finding.get('period', '')} · {finding.get('geography', '')}")
                st.caption(str(finding.get("limitation", "")))
    else:
        st.warning("Computed EDA findings are unavailable. Run the existing Stage 3 analysis before relying on summary findings.")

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
    if country != "All countries" and not recovery.empty:
        recovery = recovery.loc[recovery.country_name.eq(country)]
    if not recovery.empty:
        recovery_plot = _add_recovery_category(recovery)
        st.subheader("Elective recovery status")
        _chart(px.histogram(recovery_plot, x="Recovery status", color="Recovery status", title="Country recovery classifications through 2024", labels={"count": "Countries"}), "overview_recovery")
        st.caption("Recovery categories are analytical summaries of synthetic country-average regional median waits, not clinical targets.")

    latest = perf_scope.sort_values("date_id").groupby("system_id", as_index=False).tail(1)
    top = latest.sort_values("capacity_strain_index", ascending=False).head(8)
    st.subheader("Priority systems for management investigation")
    _table(top[["country_name", "system_code", "year_quarter", "capacity_strain_index", "elective_wait_weeks", "ed_4hr_pct", "icu_occupancy_pct"]].rename(columns={"capacity_strain_index": "Capacity strain (0–100)", "elective_wait_weeks": "Median elective wait (weeks)", "ed_4hr_pct": "ED within 4h (%)", "icu_occupancy_pct": "ICU occupancy (%)"}))
    _caption_synthetic("Priority order is a relative index ranking, not a clinical triage or validated standard.")
    st.markdown("**Board review prompt:** investigate the selected-scope access and capacity signals with local case mix, demand, staffing and patient-safety evidence before changing service plans.")
    with st.expander("How to use this workspace"):
        st.markdown("Start with the global findings, choose a country/region and date window, inspect performance and forecast evidence, then enter facility-specific assumptions in the planner. Review generated prompts in Action Centre. External references and hypothetical inputs remain separated from synthetic performance.")


def _render_performance(data: dict[str, Any], country: str, years: tuple[int, int], region_code: str) -> None:
    st.title("Healthcare Performance Intelligence")
    perf = _filter_scope(data, country, years, region_code)
    if perf.empty:
        st.warning("No performance data for the current filters.")
        return
    _caption_synthetic(f"Scope: {_scope_label(country, region_code, years)}. Regional rows remain at region-quarter grain before display aggregation.")
    tab_shock, tab_wait, tab_spend, tab_work, tab_disease, tab_capacity = st.tabs(["Pandemic shock", "Elective recovery", "Spending & peers", "Workforce", "Disease trends", "Capacity strain"])
    with tab_shock:
        st.subheader("Acute-care shock")
        variable = st.selectbox("Quarterly measure", ["icu_occupancy_pct", "ed_4hr_pct", "respiratory_illness_pct"], format_func=lambda k: {"icu_occupancy_pct": "ICU occupancy (%)", "ed_4hr_pct": "ED within four hours (%)", "respiratory_illness_pct": "Recorded respiratory consultations (%)"}[k], key="shock_metric")
        agg = _aggregate_time(perf, [variable])
        _chart(px.line(agg, x="year_quarter", y=variable, markers=True, labels={variable: variable.replace("_", " "), "year_quarter": "Quarter"}, title="Quarterly synthetic scenario trend"), "performance_shock")
        phase = _safe(data["processed"].get("phase_comparison"))
        if country != "All countries" and not phase.empty:
            phase = phase.loc[phase.country_name.eq(country)]
        if not phase.empty:
            st.markdown("Pandemic-phase country summaries (existing Stage 3 aggregation)")
            phase_metrics = [c for c in ["icu_occupancy_pct", "ed_4hr_pct", "elective_wait_weeks", "capacity_strain_index"] if c in phase]
            _table(phase[[c for c in ["country_name", "pandemic_phase", *phase_metrics] if c in phase]])
        st.caption("ICU occupancy refers to ICU beds only. ED four-hour performance is the share admitted, transferred or discharged within four hours.")

    with tab_wait:
        st.subheader("Elective backlog and recovery")
        wait = _aggregate_time(perf, ["elective_wait_weeks"])
        _chart(px.line(wait, x="year_quarter", y="elective_wait_weeks", markers=True, title="Selected-scope quarterly regional median waits", labels={"elective_wait_weeks": "Wait (weeks)", "year_quarter": "Quarter"}), "performance_wait")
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
            _chart(px.line(uk_eu, x="year", y="elective_wait_weeks", color="comparison_group", markers=True, title="UK vs EU annual mean of regional median waits", labels={"elective_wait_weeks": "Wait (weeks)", "comparison_group": "Group"}), "uk_eu_waits")
            st.caption("UK/EU comparison is a fixed Stage 3 global benchmark, independent of sidebar country filters; EU excludes the UK.")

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
            chosen_metric = st.selectbox("Income-group benchmark", ["health_spend_per_capita_usd", "elective_wait_weeks", "ed_4hr_pct", "avg_length_of_stay_days", "readmission_30d_pct", "beds_per_1000"], key="benchmark_metric")
            _chart(px.line(benchmark, x="year", y=chosen_metric, color="income_group", markers=True, title="Equal-country mean by income group", labels={chosen_metric: chosen_metric.replace("_", " ")}), "income_benchmark")
        st.caption("Spending is nominal annualised USD/person, not PPP/inflation adjusted. Lower spending or shorter stay is not proof of efficiency or waste.")

    with tab_work:
        st.subheader("Workforce intelligence")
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
        st.caption("Existing Stage 3 index: equal mean of three fixed pooled pre-pandemic empirical percentile scores. The reference is 2018 Q1–2020 Q1; higher indicates worse relative observed values. This is not a validated clinical standard.")
        comps = [c for c in ["icu_strain_score", "ed_strain_score", "wait_strain_score", "capacity_strain_index"] if c in perf]
        if comps:
            cap = _aggregate_time(perf, comps)
            _chart(px.line(cap, x="year_quarter", y="capacity_strain_index", markers=True, title="Capacity strain index and fixed baseline reference", labels={"capacity_strain_index": "Index (0–100)", "year_quarter": "Quarter"}), "capacity_strain")
            _table(perf[["country_name", "system_code", "year_quarter", "icu_occupancy_pct", "icu_strain_score", "ed_4hr_pct", "ed_strain_score", "elective_wait_weeks", "wait_strain_score", "capacity_strain_index"]].tail(20))
        sens = _safe(data["processed"].get("capacity_weight_sensitivity"))
        if not sens.empty:
            st.caption("Stage 3 alternate weighting sensitivity; the displayed index remains the existing equal-weight measure.")
            _table(sens)


def _render_forecast(data: dict[str, Any], country: str, region_code: str) -> None:
    st.title("Capacity Early Warning")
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
    st.caption("Forecast outputs are fixed to 2024 Q4 origin → 2025 Q1 target and do not change with the synthetic period slider.")
    selected_code = region_code if region_code != "All regions" else st.selectbox("Forecast region", scoped.system_code.tolist(), key="forecast_region")
    selected = scoped.loc[scoped.system_code.eq(selected_code)].iloc[0]
    cards = st.columns(4)
    cards[0].metric("Current median wait", f"{selected.current_wait_weeks:.1f} weeks")
    cards[1].metric("Predicted 2025 Q1", f"{selected.predicted_wait_weeks:.1f} weeks")
    cards[2].metric("Expected change", f"{selected.expected_change_weeks:+.1f} weeks")
    cards[3].metric("Relative risk label", selected.risk_label)
    st.caption(f"Heuristic residual range: {selected.validation_residual_p10_heuristic_weeks:.1f}–{selected.validation_residual_p90_heuristic_weeks:.1f} weeks. It is not a calibrated prediction interval. {SYNTHETIC_NOTICE}.")
    st.subheader("Ranked region forecasts")
    _table(scoped.drop(columns="_risk_order").rename(columns={"system_code": "Fictional region", "forecast_origin": "Origin", "target_quarter": "Target", "current_wait_weeks": "Current wait (weeks)", "predicted_wait_weeks": "Predicted wait (weeks)", "expected_change_weeks": "Change (weeks)", "risk_label": "Relative risk"}))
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
        test_rows = predictions.loc[predictions.split.eq("test")].copy() if not predictions.empty else pd.DataFrame()
        if region_code != "All regions" and not test_rows.empty:
            test_rows = test_rows.loc[test_rows.system_code.eq(region_code)]
        elif country != "All countries" and not test_rows.empty:
            test_rows = test_rows.loc[test_rows.country_name.eq(country)]
        if not test_rows.empty:
            test_rows = test_rows.sort_values("target_quarter_label")
            fig = go.Figure()
            for column, label in [("actual_wait_weeks", "Actual"), ("selected_predicted_weeks", "Selected model"), ("persistence_predicted_weeks", "Persistence")]:
                if column in test_rows:
                    fig.add_trace(go.Scatter(x=test_rows.target_quarter_label, y=test_rows[column], mode="lines+markers", name=label))
            fig.update_layout(title="Historical held-out test 2024 — distinct from 2025 Q1 demo", xaxis_title="Target quarter", yaxis_title="Wait (weeks)")
            _chart(fig, "heldout_predictions")
        else:
            st.info("No historical held-out predictions are available for this selection.")
        _chart(px.bar(pd.DataFrame(metric_rows), x="Model", y="MAE (weeks)", color="Split", barmode="group", title="Persistence, Ridge and Random Forest error comparison"), "forecast_model_comparison")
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
    st.title("Sustainability Intelligence")
    st.info(EXTERNAL_NOTICE)
    st.markdown("JMP basic-service indicators describe availability of services at healthcare facilities. They do **not** measure waste mass, water consumption, energy use, or the fictional regions in the synthetic data.")
    global_2025 = _safe(data["processed"].get("jmp_global_2025"))
    latest = _safe(data["processed"].get("jmp_latest_country_estimates"))
    availability = _safe(data["processed"].get("jmp_country_indicator_coverage"))
    coverage = _safe(data["processed"].get("jmp_indicator_coverage"))
    if not global_2025.empty:
        st.subheader("Global 2025 healthcare-facility basic-service estimates")
        _table(global_2025[[c for c in ["indicator", "value", "unit", "reference_year", "coverage_scope", "source_publication_date", "retrieval_date", "source_url", "interpretation"] if c in global_2025]], 270)
        st.caption("Published JMP global estimates; definitions, facility scope and units are shown with source metadata.")
    if not coverage.empty:
        st.subheader("Country coverage across the 32 challenge-country codes")
        _table(coverage)
    indicators = sorted(latest.indicator.dropna().unique().tolist()) if not latest.empty else []
    if indicators:
        chosen_indicator = st.selectbox("Country indicator", indicators, key="jmp_indicator")
        years = sorted(latest.loc[latest.indicator.eq(chosen_indicator), "year"].dropna().astype(int).unique().tolist())
        chosen_year = st.selectbox("Reference year (exact year only)", years, index=len(years) - 1 if years else 0, key="jmp_year") if years else None
        same_year = latest.loc[latest.indicator.eq(chosen_indicator) & latest.year.eq(chosen_year)].copy() if chosen_year is not None else pd.DataFrame()
        st.subheader("Country comparison — exact selected reference year")
        st.caption("Countries without an estimate in the selected year remain unavailable; values from other years are not substituted.")
        if country != "All countries" and not same_year.empty:
            country_rows = same_year.loc[same_year.country.eq(country)]
            _table(country_rows[[c for c in ["country", "iso3", "year", "service_type", "service_level", "coverage_pct", "data_class"] if c in country_rows]])
            if country_rows.empty:
                st.info(f"No {chosen_indicator} estimate for {country} in {chosen_year}; not interpreted as zero.")
        else:
            if not same_year.empty:
                _chart(px.bar(same_year.sort_values("coverage_pct"), x="country", y="coverage_pct", title=f"{chosen_indicator} · {chosen_year} · basic service", labels={"coverage_pct": "Facility service coverage (%)", "country": "Country"}), "jmp_country_comparison", synthetic=False)
            _table(same_year[[c for c in ["country", "iso3", "year", "service_type", "service_level", "coverage_pct", "data_class"] if c in same_year]])
        if not availability.empty:
            indicator_coverage = availability.loc[availability.indicator.eq(chosen_indicator)]
            _table(indicator_coverage, 240)
    who = _safe(data["processed"].get("who_waste_reference"))
    if not who.empty:
        st.subheader("WHO healthcare-waste reference statistics")
        _table(who, 260)
        st.caption("WHO figures are broad contextual references. They are not national measurements, fictional-region values, or marginal avoidable resource factors.")
    st.markdown("Sources: [WHO/UNICEF JMP healthcare-facility data](https://washdata.org/data/healthcare) · [JMP data API](https://washdata.org/data/api) · [WHO healthcare-waste fact sheet](https://www.who.int/news-room/fact-sheets/detail/health-care-waste/).")
    audit = data["reports"].get("external_audit", {})
    if audit:
        st.caption(f"JMP extract retrieval date: {audit.get('retrieval_date', 'as documented')}; 32 challenge-country coverage varies by indicator. See `docs/SUSTAINABILITY_DATA_SOURCES.md` for provenance and missingness.")
    st.warning("Do not join these country references to fictional health-system regions, infer waste quantities from service coverage, or translate WHO broad averages into automatic savings.")


def _render_planner(data: dict[str, Any], country: str, region_code: str) -> None:
    st.title("Resource & Procurement Planner")
    st.caption("Both tools use hypothetical facility inputs. No measured admissions, general bed occupancy, inventory, waste, water use, energy use or procurement transactions are present in the challenge dataset.")
    try:
        selected, _, _ = _selected_region(data, country, region_code)
        los_reference = float(selected.avg_length_of_stay_days)
        reference_note = f"Starting LOS reference from selected synthetic region at {selected.year_quarter}: {los_reference:.1f} days; admissions remain user-entered."
    except (ApplicationDataError, TypeError, ValueError):
        los_reference = 5.0
        reference_note = "No selected regional LOS available; 5 days is an illustrative starting input."
    tab_capacity, tab_inventory = st.tabs(["Capacity & sustainable resource scenario", "Smart procurement & inventory"])
    with tab_capacity:
        st.subheader("Bed-day capacity scenario")
        st.caption(reference_note)
        st.info("The starting length of stay may come from the selected synthetic region; all admissions and resource factors below are hypothetical user inputs, not measured facility data.")
        with st.form("capacity_scenario_form"):
            admissions = st.number_input("Annual inpatient admissions (hypothetical)", min_value=0, value=1000, step=100)
            current_los = st.number_input("Current average length of stay (days)", min_value=0.1, max_value=365.0, value=max(0.1, min(365.0, los_reference)), step=0.1)
            proposed_los = st.number_input("Hypothetical clinically appropriate proposed LOS (days)", min_value=0.1, max_value=float(max(current_los, 0.1)), value=float(max(0.1, round(current_los * .9, 1))), step=0.1)
            st.markdown("**Optional marginal avoidable factors — enter facility-specific values; zero means not supplied.**")
            c1, c2 = st.columns(2)
            water = c1.number_input("Water (litres / avoidable bed-day)", min_value=0.0, value=0.0, step=1.0)
            electricity = c2.number_input("Electricity (kWh / avoidable bed-day)", min_value=0.0, value=0.0, step=1.0)
            waste = c1.number_input("Waste (kg / avoidable bed-day)", min_value=0.0, value=0.0, step=0.1)
            cost = c2.number_input("Variable operating cost (USD / avoidable bed-day)", min_value=0.0, value=0.0, step=1.0)
            submitted = st.form_submit_button("Calculate scenario", type="primary")
        if submitted:
            try:
                scenario = calculate_capacity_scenario(admissions, current_los, proposed_los, water, electricity, waste, cost)
                st.session_state["capacity_scenario"] = scenario
                st.session_state["capacity_inputs"] = {"annual_admissions": admissions, "current_los_days": current_los, "proposed_los_days": proposed_los, "water_litres_per_bed_day": water, "electricity_kwh_per_bed_day": electricity, "waste_kg_per_bed_day": waste, "variable_cost_per_bed_day": cost}
            except ValueError as exc:
                st.error(str(exc))
        scenario = st.session_state.get("capacity_scenario")
        if scenario:
            _caption_synthetic(SCENARIO_NOTICE)
            metrics_cols = st.columns(4)
            metrics_cols[0].metric("Baseline bed-days", f"{scenario['baseline_occupied_bed_days']:,.0f}")
            metrics_cols[1].metric("Proposed bed-days", f"{scenario['proposed_occupied_bed_days_fixed_admissions']:,.0f}")
            metrics_cols[2].metric("Bed-days released", f"{scenario['bed_days_released']:,.0f}")
            metrics_cols[3].metric("Full-year bed equivalent", f"{scenario['equivalent_full_year_beds']:.1f}")
            comparison = pd.DataFrame([
                {"Use of released capacity": "Fixed admissions; potential marginal resource reduction", "Illustrative result": f"{scenario['potential_water_avoided_litres_fixed_admissions']:,.1f} L · {scenario['potential_electricity_avoided_kwh_fixed_admissions']:,.1f} kWh · {scenario['potential_waste_avoided_kg_fixed_admissions']:,.1f} kg · ${scenario['potential_variable_cost_avoided_fixed_admissions']:,.2f}"},
                {"Use of released capacity": "Redeployed to additional episodes (if demand, safe care, staffing and supplies exist)", "Illustrative result": f"Up to {scenario['theoretical_additional_episodes']:,} theoretical episodes using proposed LOS"},
            ])
            _table(comparison, 150)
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
                st.session_state["inventory_inputs"] = {"item_name": item, "usable_stock": stock, "daily_consumption": demand, "lead_time_days": lead, "safety_stock": safety, "unit_cost": unit_cost, "expiring_quantity": expiring, "days_until_expiry": expiry_days, "earlier_expiring_units": earlier}
            except ValueError as exc:
                st.error(str(exc))
        result = st.session_state.get("inventory_scenario")
        if result:
            _caption_synthetic(SCENARIO_NOTICE)
            cols = st.columns(4)
            cols[0].metric("Stock coverage", "N/A" if result["coverage_days"] is None else f"{result['coverage_days']:.1f} days")
            cols[1].metric("Lead-time demand", f"{result['lead_time_demand_units']:,.1f} units")
            cols[2].metric("Reorder point", f"{result['reorder_point_units']:,.1f} units")
            cols[3].metric("Projected at lead time", f"{result['projected_stock_before_delivery_units']:,.1f} units")
            st.write(f"**Stock screen:** {result['stockout_status']}")
            st.write(f"**Gap to reorder threshold:** {result['reorder_point_gap_units']:,.1f} units · illustrative gap cost **${result['illustrative_gap_cost']:,.2f}** (not an optimized order quantity).")
            st.write(f"**Potential expiry exposure:** {result['potential_expiry_exposure_units']:,.1f} units · illustrative value ${result['potential_expiry_exposure_cost']:,.2f}.")
            st.caption(result["inventory_assumption"] + " " + result["expiry_assumption"])
            if demand == 0:
                st.info("Zero demand: stock coverage is not applicable; review expiry or excess stock instead of dividing by zero.")
            csv = pd.DataFrame([result]).to_csv(index=False)
            st.download_button("Download inventory scenario CSV", csv, file_name="careoptima_hypothetical_inventory_scenario.csv", mime="text/csv", key="inventory_download")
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
    recs = generate_recommendations(
        selected, thresholds, workforce,
        pd.Series(forecast) if forecast is not None else None,
        compare, external,
        st.session_state.get("capacity_scenario"), st.session_state.get("inventory_scenario"),
    )
    st.caption(f"Evidence focus: {selected.country_name} · fictional region {selected.system_code} · {selected.year_quarter}. If ‘All regions’ is selected, the app focuses the highest latest-Q4 capacity-index region in the selected scope.")
    st.caption("Rules use latest-Q4 2024 cross-region quartiles as relative alert cutoffs, plus explicit model/scenario rules. These are not clinical standards or causal explanations.")
    if not recs:
        st.success("No configured review rule was triggered for this selected region. This is not evidence that the system has no operational risks.")
    for item in recs:
        with st.container(border=True):
            st.markdown(f"**{item['priority']} · {item['issue']}**")
            st.write(item["evidence"])
            st.write("**Suggested review:** " + item["suggested_action"])
            st.caption(f"Rationale: {item['rationale']} · Owner: {item['responsible_stakeholder']} · Monitor: {item['monitoring_indicator']}")
            st.caption("Limitation: " + item["limitation"])
    brief = render_management_brief(selected, recs, pd.Series(forecast) if forecast is not None else None, st.session_state.get("capacity_scenario"), st.session_state.get("inventory_scenario"))
    st.download_button("Download selected-scope management brief (Markdown)", brief, file_name=f"careoptima_brief_{selected.system_code}.md", mime="text/markdown", type="primary")
    st.caption("No recommendation automatically changes staffing, discharge, procurement or clinical practice. External sustainability context is separately identified and not imputed to fictional regions.")


def main() -> None:
    st.markdown(f"""
    <style>
    .stApp {{ background: {COLORS['background']}; }}
    [data-testid="stSidebar"] {{ background: #ffffff; }}
    h1, h2, h3 {{ color: {COLORS['navy']}; }}
    div[data-testid="stMetric"] {{ background: #ffffff; border: 1px solid #dbe4e8; padding: 12px 14px; border-radius: 8px; }}
    .stButton > button[kind="primary"], .stDownloadButton > button {{ background: {COLORS['teal']}; color: #ffffff; border: 0; }}
    </style>
    """, unsafe_allow_html=True)
    st.markdown(f"<div style='font-size:13px;color:{COLORS['teal']};font-weight:700;letter-spacing:.08em'>CAREOPTIMA AI</div>", unsafe_allow_html=True)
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
    st.markdown(f"<hr><div style='color:{COLORS['slate']};font-size:12px'>{SYNTHETIC_NOTICE}. Real-world external reference data and hypothetical facility scenarios are labelled separately.</div>", unsafe_allow_html=True)


if __name__ == "__main__":
    main()

