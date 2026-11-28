"""Run Stage 3 exploratory analysis and render reproducible Plotly figures."""

from __future__ import annotations

from pathlib import Path
import sys

import plotly.express as px

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.analytics import SYNTHETIC_NOTICE, build_analysis, export_analysis
from src.data_loader import load_raw_tables


def _save(fig, path: Path, synthetic: bool = True) -> None:
    fig.update_layout(template="plotly_white", margin={"b": 100})
    if synthetic:
        fig.add_annotation(text=SYNTHETIC_NOTICE, xref="paper", yref="paper", x=0, y=-0.2, showarrow=False, xanchor="left", font={"size": 11, "color": "#555"})
    fig.write_html(path, include_plotlyjs="cdn", full_html=True)


def render_figures(t: dict, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    p = t["global_quarter"]
    _save(px.line(p, x="year_quarter", y="icu_occupancy_pct", title="Acute shock: mean ICU occupancy", labels={"icu_occupancy_pct": "% occupancy", "year_quarter": "Quarter"}), folder / "01_icu_quarterly.html")
    _save(px.line(p, x="year_quarter", y="ed_4hr_pct", title="Emergency department four-hour performance", labels={"ed_4hr_pct": "% within four hours", "year_quarter": "Quarter"}), folder / "02_ed_access_quarterly.html")
    _save(px.line(t["respiratory_trend"], x="year_quarter", y="respiratory_illness_pct", title="Respiratory illness indicator and pre-pandemic mean", labels={"respiratory_illness_pct": "Synthetic indicator (%)", "year_quarter": "Quarter"}), folder / "03_respiratory_trend.html")
    _save(px.scatter(t["wait_2019_2021"], x="wait_2019_weeks", y="wait_2021_weeks", hover_name="country_name", title="Elective waits: 2019 vs 2021 country means", labels={"wait_2019_weeks": "2019 weeks", "wait_2021_weeks": "2021 weeks"}), folder / "04_wait_shock_country.html")
    _save(px.bar(t["country_recovery"].sort_values("recovery_pct"), x="country_name", y="recovery_pct", color="recovery_category", title="Elective wait recovery through 2024", labels={"recovery_pct": "Recovery achieved (%)", "country_name": "Country"}), folder / "05_wait_recovery.html")
    _save(px.line(t["uk_eu_trends"], x="year", y="elective_wait_weeks", color="comparison_group", title="UK and EU elective wait scenario trends", labels={"elective_wait_weeks": "Mean regional median wait (weeks)", "year": "Year"}), folder / "06_uk_eu_waits.html")
    _save(px.line(t["uk_eu_trends"], x="year", y="health_spend_per_capita_usd", color="comparison_group", title="UK and EU annualized spending scenario trends", labels={"health_spend_per_capita_usd": "Nominal USD/person/year", "year": "Year"}), folder / "07_uk_eu_spending.html")
    _save(px.line(t["income_benchmarks"], x="year", y="health_spend_per_capita_usd", color="income_group", title="Annualized spending by income group", labels={"health_spend_per_capita_usd": "Nominal USD/person/year", "year": "Year"}), folder / "08_income_spending.html")
    _save(px.scatter(t["spending_access"], x="health_spend_per_capita_usd", y="ed_4hr_pct", color="income_group", animation_frame="year", hover_name="country_name", title="Spending and ED access (descriptive only)", labels={"health_spend_per_capita_usd": "Nominal USD/person/year", "ed_4hr_pct": "% within four hours"}), folder / "09_spending_access.html")
    _save(px.line(t["workforce_global_year"], x="survey_year", y="burnout_index", title="Synthetic workforce burnout index", labels={"burnout_index": "Index", "survey_year": "Survey year"}), folder / "10_burnout_trend.html")
    _save(px.scatter(t["region_year_join"], x="vacancy_rate_pct", y="burnout_index", color="survey_year", title="Vacancy and burnout across region-year records", labels={"vacancy_rate_pct": "Vacancy (%)", "burnout_index": "Burnout index", "survey_year": "Survey year"}), folder / "11_vacancy_burnout.html")
    disease = t["disease_who_region_year"].melt(id_vars=["who_region", "year"], var_name="indicator", value_name="value")
    _save(px.line(disease, x="year", y="value", color="who_region", facet_row="indicator", title="Synthetic disease indicators by WHO grouping", labels={"value": "Synthetic regional mean", "year": "Year"}), folder / "12_disease_trends.html")
    _save(px.line(t["capacity_weight_sensitivity"], x="pandemic_phase", y=["capacity_strain_index", "capacity_strain_icu_emphasis", "capacity_strain_ed_emphasis", "capacity_strain_wait_emphasis"], title="Capacity strain index: weighting sensitivity", labels={"value": "Mean strain percentile index", "pandemic_phase": "Phase", "variable": "Weighting"}), folder / "13_capacity_sensitivity.html")
    _save(px.scatter(t["disease_country_year"].query("year == 2024"), x="cardiovascular_prevalence_pct", y="cancer_incidence_per_100k", color="income_group", hover_name="country_name", title="Disease indicator cross-section (not a burden ranking)"), folder / "14_disease_cross_section.html")
    jmp = t["jmp_latest_country_estimates"]
    if not jmp.empty:
        fig = px.scatter(jmp, x="coverage_pct", y="indicator", color="year", hover_name="country", hover_data=["iso3", "service_level"], title="JMP healthcare-facility service coverage — latest country estimate by indicator")
        fig.add_annotation(text="Source: WHO/UNICEF Joint Monitoring Programme; years shown per country estimate. National service coverage is not fictional-region data or waste quantity.", xref="paper", yref="paper", x=0, y=-0.2, showarrow=False, xanchor="left", font={"size": 10, "color": "#555"})
        _save(fig, folder / "15_jmp_latest_country_coverage.html", synthetic=False)


def main() -> None:
    tables = load_raw_tables(ROOT / "data" / "raw")
    analysis = build_analysis(tables)
    summary = export_analysis(analysis, ROOT / "data" / "processed", ROOT / "reports")
    render_figures(analysis, ROOT / "reports" / "figures")
    print(f"Stage 3 complete: {len(analysis)} tables, {summary['finding_count']} findings, {len(list((ROOT / 'reports' / 'figures').glob('*.html')))} figures")
    print(f"Source-grain checks: {summary['source_fact_grain']}")


if __name__ == "__main__":
    main()
