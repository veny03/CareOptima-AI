"""Reproducible Stage 3 descriptive analysis for synthetic challenge data."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import pearsonr, spearmanr

from src.data_loader import load_raw_tables
from src.feature_engineering import add_capacity_strain_index, add_workforce_strain_index, calculate_recovery

SYNTHETIC_NOTICE = "Synthetic hackathon scenario data — not actual country performance."
PERFORMANCE_METRICS = [
    "icu_occupancy_pct", "ed_4hr_pct", "elective_wait_weeks", "beds_per_1000",
    "excess_mortality_per_100k", "mortality_per_1000", "readmission_30d_pct",
    "avg_length_of_stay_days", "cardiovascular_prevalence_pct",
    "diabetes_prevalence_pct", "cancer_incidence_per_100k",
    "respiratory_illness_pct", "health_spend_per_capita_usd",
]


def enrich_tables(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Enrich facts with dimensions without changing either source fact grain."""
    dim = tables["health_system"].merge(tables["country"], on="country_id", validate="many_to_one")
    perf = tables["performance"].merge(
        dim, on=["system_id", "country_id"], validate="many_to_one"
    ).merge(tables["date"], on="date_id", validate="many_to_one")
    workforce = tables["workforce"].merge(
        dim, on=["system_id", "country_id"], validate="many_to_one"
    ).merge(tables["date"], on="date_id", validate="many_to_one")
    if len(perf) != len(tables["performance"]) or len(workforce) != len(tables["workforce"]):
        raise ValueError("Dimension joins changed source fact row counts")
    perf = add_capacity_strain_index(perf)
    workforce = add_workforce_strain_index(workforce)
    return {"performance": perf, "workforce": workforce, "health_system": dim}


def _aggregate(frame: pd.DataFrame, groups: list[str], metrics: list[str], weight: str | None = None) -> pd.DataFrame:
    """Aggregate regions to groups equally, or by explicitly named population weight."""
    if weight is None:
        return frame.groupby(groups, as_index=False, observed=True)[metrics].mean()
    rows = []
    for key, part in frame.groupby(groups, observed=True, sort=False):
        if not isinstance(key, tuple):
            key = (key,)
        valid = part[weight].gt(0) & part[weight].notna()
        row = dict(zip(groups, key))
        row.update({m: np.average(part.loc[valid, m], weights=part.loc[valid, weight]) if valid.any() else np.nan for m in metrics})
        rows.append(row)
    return pd.DataFrame(rows)


def _correlations(frame: pd.DataFrame, x: str, y: str, label: str) -> dict[str, Any]:
    clean = frame[[x, y]].dropna()
    if len(clean) < 3 or clean[x].nunique() < 2 or clean[y].nunique() < 2:
        return {"comparison": label, "x": x, "y": y, "n": len(clean), "pearson_r": None, "pearson_p": None, "spearman_rho": None, "spearman_p": None}
    pr, pp = pearsonr(clean[x], clean[y])
    sr, sp = spearmanr(clean[x], clean[y])
    return {"comparison": label, "x": x, "y": y, "n": len(clean), "pearson_r": float(pr), "pearson_p": float(pp), "spearman_rho": float(sr), "spearman_p": float(sp)}


def _outlier_audit(frame: pd.DataFrame, metrics: list[str], groups: list[str]) -> pd.DataFrame:
    rows = []
    for keys, part in frame.groupby(groups, observed=True, sort=False):
        if not isinstance(keys, tuple):
            keys = (keys,)
        for metric in metrics:
            values = part[metric].dropna()
            if values.empty:
                continue
            q1, q3 = values.quantile([.25, .75])
            iqr = q3 - q1
            low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            rows.append({**dict(zip(groups, keys)), "metric": metric, "n": len(values), "q1": q1, "q3": q3, "lower_fence": low, "upper_fence": high, "flagged_count": int(((values < low) | (values > high)).sum()), "min": values.min(), "max": values.max(), "outliers_removed": False})
    return pd.DataFrame(rows)


def build_analysis(tables: dict[str, pd.DataFrame], external_dir: str | Path | None = None) -> dict[str, pd.DataFrame]:
    """Build descriptive tables; workforce joins are region-year one-to-one."""
    enriched = enrich_tables(tables)
    perf, staff = enriched["performance"], enriched["workforce"]
    region_year = perf.groupby(["system_id", "country_id", "year"], as_index=False)[PERFORMANCE_METRICS + ["capacity_strain_index"]].mean()
    region_year = region_year.merge(staff, on=["system_id", "country_id", "year"], how="inner", suffixes=("", "_staff"), validate="one_to_one")
    if len(region_year) != len(staff):
        raise ValueError("Annual performance/workforce region-year join lost rows")

    country_quarter = _aggregate(perf, ["country_id", "iso3", "country_name", "who_region", "income_group", "year", "quarter", "year_quarter", "pandemic_phase"], PERFORMANCE_METRICS + ["capacity_strain_index"])
    country_quarter_pop = _aggregate(perf, ["country_id", "iso3", "country_name", "year", "quarter", "year_quarter", "pandemic_phase"], PERFORMANCE_METRICS, "population_thousands")
    country_quarter_pop["weighting"] = "population_thousands"
    country_year = _aggregate(perf, ["country_id", "iso3", "country_name", "who_region", "income_group", "year"], PERFORMANCE_METRICS + ["capacity_strain_index"])
    country_year_pop = _aggregate(perf, ["country_id", "iso3", "country_name", "year"], PERFORMANCE_METRICS, "population_thousands")
    country_year_pop["weighting"] = "population_thousands"
    phase = _aggregate(perf, ["country_id", "iso3", "country_name", "pandemic_phase"], PERFORMANCE_METRICS + ["capacity_strain_index"])
    global_quarter = _aggregate(country_quarter, ["year", "quarter", "year_quarter", "pandemic_phase"], PERFORMANCE_METRICS + ["capacity_strain_index"])
    global_quarter["weighting"] = "equal_country_after_equal_region"
    global_quarter_pop = _aggregate(country_quarter_pop, ["year", "quarter", "year_quarter", "pandemic_phase"], PERFORMANCE_METRICS)
    global_quarter_pop["weighting"] = "country_population_weighted"
    ed_phase_summary = _aggregate(perf, ["pandemic_phase"], ["ed_4hr_pct"])
    ed_phase_summary["baseline_difference_pp"] = ed_phase_summary["ed_4hr_pct"] - float(ed_phase_summary.loc[ed_phase_summary["pandemic_phase"].eq("Pre-Pandemic"), "ed_4hr_pct"].iloc[0])

    annual_country_workforce = _aggregate(staff, ["country_id", "iso3", "country_name", "who_region", "income_group", "survey_year"], ["doctors_per_1000", "nurses_per_1000", "vacancy_rate_pct", "burnout_index", "international_recruit_pct", "workforce_strain_index"])
    global_workforce = _aggregate(annual_country_workforce, ["survey_year"], ["doctors_per_1000", "nurses_per_1000", "vacancy_rate_pct", "burnout_index", "international_recruit_pct", "workforce_strain_index"])
    # Distinguish pooled association, between-region association and within-region co-movement.
    pooled = _correlations(staff, "vacancy_rate_pct", "burnout_index", "Pooled region-year observations; descriptive, repeated regions")
    between = _correlations(staff.groupby("system_id", as_index=False)[["vacancy_rate_pct", "burnout_index"]].mean(), "vacancy_rate_pct", "burnout_index", "Between-region means")
    demeaned = staff.copy()
    for col in ["vacancy_rate_pct", "burnout_index"]:
        demeaned[col] = demeaned[col] - demeaned.groupby("system_id")[col].transform("mean")
    within = _correlations(demeaned, "vacancy_rate_pct", "burnout_index", "Within-region demeaned observations")
    country_means = staff.groupby(["country_id", "iso3"], as_index=False)[["vacancy_rate_pct", "burnout_index"]].mean()
    between_country = _correlations(country_means, "vacancy_rate_pct", "burnout_index", "Between-country means")
    within_country_frame = staff.copy()
    for col in ["vacancy_rate_pct", "burnout_index"]:
        within_country_frame[col] = within_country_frame[col] - within_country_frame.groupby("country_id")[col].transform("mean")
    within_country = _correlations(within_country_frame, "vacancy_rate_pct", "burnout_index", "Within-country demeaned observations")
    staffing_correlations = pd.DataFrame([pooled, between, between_country, within_country, within])
    region_year_correlations = pd.DataFrame([
        _correlations(region_year, "vacancy_rate_pct", "elective_wait_weeks", "Annual region-year vacancy vs mean elective wait"),
        _correlations(region_year, "burnout_index", "elective_wait_weeks", "Annual region-year burnout vs mean elective wait"),
        _correlations(region_year, "doctors_per_1000", "avg_length_of_stay_days", "Annual region-year doctor density vs mean length of stay"),
        _correlations(region_year, "nurses_per_1000", "avg_length_of_stay_days", "Annual region-year nurse density vs mean length of stay"),
    ])

    country_recovery = calculate_recovery(country_year, ["country_id", "iso3", "country_name"])
    region_year_perf = perf.groupby(["system_id", "country_id", "year"], as_index=False)[["elective_wait_weeks"]].mean()
    region_recovery = calculate_recovery(region_year_perf, ["system_id", "country_id"])
    wait_2019_2021 = country_recovery.copy()
    wait_2019_2021["change_2019_to_2021_weeks"] = wait_2019_2021["initial_deterioration_weeks"]
    resp_base = global_quarter.loc[global_quarter["year"].le(2020) & ((global_quarter["year"] < 2020) | (global_quarter["quarter"] == 1)), "respiratory_illness_pct"].mean()
    respiratory = global_quarter[["year", "quarter", "year_quarter", "respiratory_illness_pct"]].copy()
    respiratory["pre_pandemic_mean_pct"] = resp_base
    respiratory["difference_from_baseline_pp"] = respiratory["respiratory_illness_pct"] - resp_base
    respiratory["within_0_1pp_of_baseline"] = respiratory["difference_from_baseline_pp"].abs().le(.1)
    respiratory_phase = _aggregate(perf, ["pandemic_phase"], ["respiratory_illness_pct"])
    respiratory_return = respiratory.loc[respiratory["within_0_1pp_of_baseline"] & respiratory["year"].ge(2021)].sort_values(["year", "quarter"])
    respiratory_return_summary = pd.DataFrame([{
        "pre_pandemic_baseline_pct": resp_base,
        "tolerance_pp": .1,
        "first_return_quarter": respiratory_return["year_quarter"].iloc[0] if not respiratory_return.empty else None,
        "quarters_within_tolerance_from_2021": len(respiratory_return),
        "returned_at_least_once": not respiratory_return.empty,
    }])

    nordic_codes = ["SWE", "NOR", "DNK", "FIN", "DEU"]
    nordic_waits = country_quarter.loc[country_quarter["iso3"].isin(nordic_codes) & country_quarter["year"].ge(2021), ["iso3", "country_name", "year", "quarter", "year_quarter", "elective_wait_weeks"]].copy()

    icu_period = phase.pivot(index=["country_id", "iso3", "country_name"], columns="pandemic_phase", values="icu_occupancy_pct").reset_index()
    if "Acute Pandemic" in icu_period and "Pre-Pandemic" in icu_period:
        icu_period["acute_minus_pre_pp"] = icu_period["Acute Pandemic"] - icu_period["Pre-Pandemic"]
        icu_period["acute_relative_change_pct"] = 100 * icu_period["acute_minus_pre_pp"] / icu_period["Pre-Pandemic"]
    if "Acute Pandemic" in icu_period and "Post-Pandemic" in icu_period:
        icu_period["acute_to_post_improvement_pp"] = icu_period["Acute Pandemic"] - icu_period["Post-Pandemic"]
    icu_region_phase = _aggregate(perf, ["system_id", "iso3", "country_name", "pandemic_phase"], ["icu_occupancy_pct"])
    icu_region_wide = icu_region_phase.pivot(index=["system_id", "iso3", "country_name"], columns="pandemic_phase", values="icu_occupancy_pct").reset_index()
    if "Acute Pandemic" in icu_region_wide and "Pre-Pandemic" in icu_region_wide:
        icu_region_wide["acute_minus_pre_pp"] = icu_region_wide["Acute Pandemic"] - icu_region_wide["Pre-Pandemic"]
        icu_region_wide = icu_region_wide.sort_values("acute_minus_pre_pp", ascending=False)
    icu_wait = icu_period.merge(country_recovery[["country_id", "recovery_achieved_weeks", "recovery_pct"]], on="country_id", validate="one_to_one")
    icu_wait_correlation = pd.DataFrame([_correlations(icu_wait, "acute_to_post_improvement_pp", "recovery_achieved_weeks", "Country ICU occupancy improvement vs elective wait recovery achieved")])
    waits = country_year[country_year["year"].isin([2019, 2021])].pivot(index=["country_id", "iso3", "country_name"], columns="year", values="elective_wait_weeks").reset_index()
    waits = waits.rename(columns={2019: "wait_2019_weeks", 2021: "wait_2021_weeks"})
    waits["change_2019_to_2021_weeks"] = waits["wait_2021_weeks"] - waits["wait_2019_weeks"]
    waits["percent_change_2019_to_2021"] = 100 * waits["change_2019_to_2021_weeks"] / waits["wait_2019_weeks"]
    global_wait_change = pd.DataFrame([{
        "wait_2019_weeks": float(country_year.loc[country_year.year.eq(2019), "elective_wait_weeks"].mean()),
        "wait_2021_weeks": float(country_year.loc[country_year.year.eq(2021), "elective_wait_weeks"].mean()),
    }])
    global_wait_change["change_2019_to_2021_weeks"] = global_wait_change["wait_2021_weeks"] - global_wait_change["wait_2019_weeks"]
    global_wait_change["percent_change_2019_to_2021"] = 100 * global_wait_change["change_2019_to_2021_weeks"] / global_wait_change["wait_2019_weeks"]

    uk = country_year[country_year["iso3"].eq("GBR")].copy()
    eu = country_year[country_year["iso3"].isin(tables["country"].loc[tables["country"]["is_eu_member"], "iso3"])].groupby("year", as_index=False)[["elective_wait_weeks", "health_spend_per_capita_usd"]].mean()
    eu["comparison_group"] = "EU member countries (equal-country mean)"
    uk["comparison_group"] = "United Kingdom"
    uk_eu = pd.concat([uk[["year", "elective_wait_weeks", "health_spend_per_capita_usd", "comparison_group"]], eu], ignore_index=True)
    uk_baseline = float(uk.loc[uk["year"].eq(2019), "elective_wait_weeks"].iloc[0])
    uk_eu["uk_2019_wait_baseline_weeks"] = uk_baseline
    uk_eu["uk_wait_change_vs_2019_weeks"] = np.where(uk_eu["comparison_group"].eq("United Kingdom"), uk_eu["elective_wait_weeks"] - uk_baseline, np.nan)
    uk_eu_staff_raw = staff.loc[staff["iso3"].eq("GBR") | staff["iso3"].isin(tables["country"].loc[tables["country"]["is_eu_member"], "iso3"])].copy()
    uk_eu_workforce = _aggregate(uk_eu_staff_raw, ["iso3", "country_name", "survey_year"], ["vacancy_rate_pct", "burnout_index"])
    eu_workforce = _aggregate(uk_eu_workforce.loc[uk_eu_workforce.iso3.ne("GBR")], ["survey_year"], ["vacancy_rate_pct", "burnout_index"])
    eu_workforce["comparison_group"] = "EU member countries (equal-country mean)"
    uk_workforce = uk_eu_workforce.loc[uk_eu_workforce.iso3.eq("GBR")].copy()
    uk_workforce["comparison_group"] = "United Kingdom"
    uk_eu_workforce_trends = pd.concat([eu_workforce, uk_workforce], ignore_index=True)
    high_income_other = staff.loc[staff["income_group"].eq("High income") & staff["iso3"].ne("GBR")]
    high_income_other_burnout = _aggregate(high_income_other, ["survey_year"], ["burnout_index"])
    high_income_other_burnout["comparison_group"] = "Other high-income countries"
    uk_burnout = _aggregate(staff.loc[staff["iso3"].eq("GBR")], ["survey_year"], ["burnout_index"])
    uk_burnout["comparison_group"] = "United Kingdom"
    uk_post2022_burnout = pd.concat([uk_burnout, high_income_other_burnout], ignore_index=True).query("survey_year >= 2022")
    income = country_year.groupby(["income_group", "year"], as_index=False)[["health_spend_per_capita_usd", "elective_wait_weeks", "icu_occupancy_pct", "ed_4hr_pct"]].mean()
    income["aggregation"] = "Equal-country mean; nominal USD per capita; not inflation-adjusted or PPP"
    spending_access = country_year[["iso3", "country_name", "year", "health_spend_per_capita_usd", "ed_4hr_pct", "elective_wait_weeks", "income_group"]].copy()
    spend_compare = country_year.loc[country_year.year.isin([2019, 2024])].pivot(index=["country_id", "iso3", "country_name", "income_group"], columns="year", values=["health_spend_per_capita_usd", "ed_4hr_pct", "elective_wait_weeks", "avg_length_of_stay_days", "readmission_30d_pct", "beds_per_1000", "capacity_strain_index"])
    spend_compare.columns = [f"{metric}_{year}" for metric, year in spend_compare.columns]
    spend_compare = spend_compare.reset_index()
    spend_compare["spending_increased"] = spend_compare["health_spend_per_capita_usd_2024"] > spend_compare["health_spend_per_capita_usd_2019"]
    spend_compare["ed_access_deteriorated"] = spend_compare["ed_4hr_pct_2024"] < spend_compare["ed_4hr_pct_2019"]
    spend_compare["waits_increased"] = spend_compare["elective_wait_weeks_2024"] > spend_compare["elective_wait_weeks_2019"]
    spend_access_corr = pd.DataFrame([
        _correlations(country_year, "health_spend_per_capita_usd", metric, f"Country-year spending vs {metric}")
        for metric in ["ed_4hr_pct", "elective_wait_weeks", "avg_length_of_stay_days", "readmission_30d_pct"]
    ])
    resource_correlations = pd.DataFrame([
        _correlations(country_year, "beds_per_1000", "capacity_strain_index", "Country-year beds per 1,000 vs capacity strain"),
        _correlations(country_year, "avg_length_of_stay_days", "readmission_30d_pct", "Country-year length of stay vs readmission"),
    ])

    disease_country = country_year[["iso3", "country_name", "who_region", "income_group", "year", "cardiovascular_prevalence_pct", "diabetes_prevalence_pct", "cancer_incidence_per_100k"]].copy()
    disease_region = disease_country.groupby(["who_region", "year"], as_index=False)[["cardiovascular_prevalence_pct", "diabetes_prevalence_pct", "cancer_incidence_per_100k"]].mean()
    disease_region["aggregation"] = "Equal-country mean; country reporting and age structure differ"
    disease_income = disease_country.groupby(["income_group", "year"], as_index=False)[["cancer_incidence_per_100k"]].mean()
    disease_income["aggregation"] = "Equal-country mean of synthetic crude incidence values"
    disease_capacity_correlations = pd.DataFrame([
        _correlations(region_year, "cardiovascular_prevalence_pct", "capacity_strain_index", "Synthetic cardiovascular indicator vs capacity strain"),
        _correlations(region_year, "diabetes_prevalence_pct", "capacity_strain_index", "Synthetic diabetes indicator vs capacity strain"),
        _correlations(region_year, "cancer_incidence_per_100k", "capacity_strain_index", "Synthetic cancer incidence vs capacity strain"),
    ])
    disease_income["income_band"] = disease_income["income_group"]

    # Outlier fences describe observations only; flagged values are retained.
    outliers = _outlier_audit(perf, PERFORMANCE_METRICS, ["year"])
    numeric_summary_rows = []
    for dataset_name, frame, cols in [
        ("synthetic_performance", perf, PERFORMANCE_METRICS),
        ("synthetic_workforce", staff, ["doctors_per_1000", "nurses_per_1000", "vacancy_rate_pct", "burnout_index", "international_recruit_pct"]),
    ]:
        for metric in cols:
            vals = frame[metric].dropna()
            numeric_summary_rows.append({"dataset": dataset_name, "metric": metric, "n": len(vals), "mean": vals.mean(), "std": vals.std(), "median": vals.median(), "q1": vals.quantile(.25), "q3": vals.quantile(.75), "min": vals.min(), "max": vals.max()})
    summary_statistics = pd.DataFrame(numeric_summary_rows)
    capacity = perf[["perf_id", "system_id", "country_id", "iso3", "country_name", "year", "quarter", "year_quarter", "pandemic_phase", "capacity_strain_index", "capacity_strain_icu_emphasis", "capacity_strain_ed_emphasis", "capacity_strain_wait_emphasis"]].copy()
    capacity_sensitivity = capacity.groupby(["pandemic_phase"], as_index=False)[["capacity_strain_index", "capacity_strain_icu_emphasis", "capacity_strain_ed_emphasis", "capacity_strain_wait_emphasis"]].mean()
    capacity_sensitivity["method"] = "Fixed pre-pandemic reference; equal and alternate component weights"
    capacity_country_phase = phase[["country_id", "iso3", "country_name", "pandemic_phase", "capacity_strain_index"]].sort_values(["pandemic_phase", "capacity_strain_index"], ascending=[True, False])
    capacity_region_2024 = capacity.loc[capacity["year"].eq(2024)].groupby(["system_id", "iso3", "country_name"], as_index=False)[["capacity_strain_index", "capacity_strain_icu_emphasis", "capacity_strain_ed_emphasis", "capacity_strain_wait_emphasis"]].mean().sort_values("capacity_strain_index", ascending=False)
    region_phase = _aggregate(perf, ["system_id", "iso3", "country_name", "pandemic_phase"], ["icu_occupancy_pct", "ed_4hr_pct", "elective_wait_weeks", "capacity_strain_index"])

    # Real-world external sustainability references remain a separate output family.
    external = {}
    external_dir = Path(external_dir) if external_dir is not None else Path(__file__).resolve().parents[1] / "data" / "external"
    for name, filename in [("jmp", "jmp_basic_service_indicators.csv"), ("jmp_raw", "jmp_healthcare_32_country_estimates.csv"), ("jmp_global", "jmp_global_2025_hcf_summary.csv"), ("who_waste", "who_health_care_waste_reference_statistics.csv")]:
        path = external_dir / filename
        external[name] = pd.read_csv(path) if path.exists() else pd.DataFrame()
    sustainability = external["jmp"].copy()
    if not sustainability.empty:
        sustainability["data_class"] = "Real-world JMP country reference; not synthetic regions"
        sustainability["coverage_is_waste_quantity"] = False
        sustainability["country"] = sustainability["iso3"].map(tables["country"].set_index("iso3")["country_name"])
        latest_year = sustainability.groupby(["iso3", "indicator"])["year"].transform("max")
        sustainability_latest = sustainability.loc[sustainability["year"].eq(latest_year)].sort_values(["indicator", "iso3"]).copy()
    else:
        sustainability_latest = sustainability.copy()
    jmp_coverage = sustainability.groupby("indicator", as_index=False).agg(
        countries_with_estimates=("iso3", "nunique"), min_reference_year=("year", "min"), max_reference_year=("year", "max"), rows=("iso3", "size")
    ) if not sustainability.empty else pd.DataFrame()
    if not jmp_coverage.empty:
        jmp_coverage["challenge_countries_total"] = tables["country"]["iso3"].nunique()
        jmp_coverage["countries_without_estimate"] = jmp_coverage["challenge_countries_total"] - jmp_coverage["countries_with_estimates"]
    indicator_values = sorted(sustainability["indicator"].dropna().unique()) if not sustainability.empty else []
    jmp_country_indicator_coverage = tables["country"][["iso3", "country_name"]].assign(_key=1).merge(
        pd.DataFrame({"indicator": indicator_values, "_key": 1}), on="_key", how="inner"
    ).drop(columns="_key")
    observed_jmp = sustainability[["iso3", "indicator"]].drop_duplicates().assign(has_estimate=True)
    jmp_country_indicator_coverage = jmp_country_indicator_coverage.merge(observed_jmp, on=["iso3", "indicator"], how="left", validate="one_to_one")
    jmp_country_indicator_coverage["has_estimate"] = jmp_country_indicator_coverage["has_estimate"].eq(True)
    raw_country_codes = set(external["jmp_raw"]["country"].dropna().astype(str)) if not external["jmp_raw"].empty else set()
    jmp_raw_extract_coverage = tables["country"][["iso3", "country_name"]].copy()
    jmp_raw_extract_coverage["has_any_raw_extract_record"] = jmp_raw_extract_coverage["iso3"].isin(raw_country_codes)

    tables_out = {
        "country_quarter": country_quarter, "country_quarter_population_weighted": country_quarter_pop,
        "country_year": country_year, "country_year_population_weighted": country_year_pop,
        "phase_comparison": phase, "global_quarter": global_quarter,
        "global_quarter_population_weighted": global_quarter_pop, "ed_phase_comparison": ed_phase_summary,
        "wait_2019_2021": waits, "country_recovery": country_recovery,
        "region_recovery": region_recovery, "respiratory_trend": respiratory,
        "region_phase_comparison": region_phase,
        "icu_access_recovery_correlation": icu_wait_correlation,
        "respiratory_phase_summary": respiratory_phase,
        "respiratory_return_summary": respiratory_return_summary,
        "nordic_wait_quarterly": nordic_waits,
        "global_wait_change": global_wait_change,
        "icu_country_change": icu_period, "icu_region_change": icu_region_wide,
        "income_benchmarks": income,
        "uk_eu_trends": uk_eu, "uk_eu_workforce_trends": uk_eu_workforce_trends,
        "uk_vs_high_income_burnout": uk_post2022_burnout,
        "spending_access": spending_access, "spending_2019_2024_comparison": spend_compare,
        "spending_access_correlations": spend_access_corr, "resource_correlations": resource_correlations,
        "workforce_country_year": annual_country_workforce, "workforce_global_year": global_workforce,
        "staffing_correlations": staffing_correlations, "region_year_correlations": region_year_correlations,
        "region_year_join": region_year, "disease_country_year": disease_country,
        "disease_who_region_year": disease_region, "disease_income_year": disease_income,
        "disease_capacity_correlations": disease_capacity_correlations,
        "outlier_audit": outliers, "capacity_index": capacity,
        "summary_statistics": summary_statistics,
        "capacity_weight_sensitivity": capacity_sensitivity,
        "capacity_country_phase": capacity_country_phase,
        "capacity_region_2024": capacity_region_2024,
        "jmp_country_indicators": sustainability, "jmp_latest_country_estimates": sustainability_latest,
        "jmp_indicator_coverage": jmp_coverage, "jmp_global_2025": external["jmp_global"],
        "jmp_country_indicator_coverage": jmp_country_indicator_coverage,
        "jmp_raw_extract_coverage": jmp_raw_extract_coverage,
        "who_waste_reference": external["who_waste"],
    }
    return tables_out


def _finding(title: str, value: Any, comparison: str, geography: str, period: str, method: str, source: str, interpretation: str, limitation: str, implication: str, action: str) -> dict[str, Any]:
    return {"title": title, "actual_value": value, "comparison_baseline": comparison, "geography": geography, "period": period, "method": method, "source": source, "interpretation": interpretation, "limitations": limitation, "implication": implication, "recommended_action": action}


def generate_findings(t: dict[str, pd.DataFrame]) -> dict[str, Any]:
    """Generate evidence statements from computed analytical tables."""
    phases = t["phase_comparison"]
    icu = phases.groupby("pandemic_phase")["icu_occupancy_pct"].mean()
    pre_icu, acute_icu = float(icu["Pre-Pandemic"]), float(icu["Acute Pandemic"])
    pre_ed = float(phases.loc[phases["pandemic_phase"].eq("Pre-Pandemic"), "ed_4hr_pct"].mean())
    acute_ed = float(phases.loc[phases["pandemic_phase"].eq("Acute Pandemic"), "ed_4hr_pct"].mean())
    wait = t["wait_2019_2021"]
    close = wait["change_2019_to_2021_weeks"].abs().le(1)
    recovery = t["country_recovery"]
    baseline = t["respiratory_trend"]["pre_pandemic_mean_pct"].iloc[0]
    staffcorr = t["staffing_correlations"].iloc[0].to_dict()
    ukwait = t["uk_eu_trends"].pivot(index="year", columns="comparison_group", values="elective_wait_weeks")
    ukspend = t["uk_eu_trends"].pivot(index="year", columns="comparison_group", values="health_spend_per_capita_usd")
    lowest_ed = t["global_quarter"].loc[t["global_quarter"]["ed_4hr_pct"].idxmin()]
    return_row = t["respiratory_return_summary"].iloc[0]
    workforce_uk_eu = t["uk_eu_workforce_trends"].pivot(index="survey_year", columns="comparison_group", values="vacancy_rate_pct")
    burnout_uk_high = t["uk_vs_high_income_burnout"].pivot(index="survey_year", columns="comparison_group", values="burnout_index")
    start_end_spend = t["country_year"].query("year in [2019, 2024]").groupby("year")["health_spend_per_capita_usd"].mean()
    disease = t["disease_country_year"].query("year in [2019, 2024]").groupby("year")["cancer_incidence_per_100k"].mean()
    output = [
        _finding("Acute-phase ICU occupancy change", round(acute_icu-pre_icu, 3), f"Pre-pandemic equal-country/equal-region mean {pre_icu:.3f}%", "32 synthetic challenge countries", "Pre-Pandemic vs Acute Pandemic", "Equal region within country then equal country; percentage-point difference", "Synthetic hackathon performance data", f"Mean ICU occupancy changed by {acute_icu-pre_icu:.3f} percentage points.", "Synthetic regional values; occupancy is not general inpatient bed occupancy.", "Descriptive pressure signal only.", "Use as context for investigating capacity patterns; do not infer causality."),
        _finding("Emergency department four-hour performance", round(acute_ed-pre_ed, 3), f"Pre-pandemic mean {pre_ed:.3f}%", "32 synthetic challenge countries", "Pre-Pandemic vs Acute Pandemic", "Equal-country/equal-region means; percentage-point difference", "Synthetic hackathon performance data", f"ED under-four-hour performance changed by {acute_ed-pre_ed:.3f} percentage points.", "Scenario data, not measured national outcomes.", "Compare access trajectories without implying clinical causation.", "Investigate operational context alongside local data."),
        _finding("Lowest quarterly ED performance", f"{lowest_ed['year_quarter']}: {lowest_ed['ed_4hr_pct']:.3f}%", "Equal-country/equal-region quarterly means across 2018 Q1–2024 Q4", "32 synthetic challenge countries", str(lowest_ed["year_quarter"]), "Minimum of global-quarter equal-country mean ED four-hour performance", "Synthetic hackathon performance data", "Identifies the lowest-performing quarter in the scenario series.", "Not actual national service performance; no causal attribution.", "A period for exploratory operational review.", "Inspect country/region dispersion and local drivers before taking action."),
        _finding("Elective wait shock alignment", f"{int(close.sum())}/{len(wait)} countries within +/-1 week of the global mean shock", f"Mean 2019–2021 change {wait.change_2019_to_2021_weeks.mean():.3f} weeks", "32 synthetic challenge countries", "2019 to 2021", "Country means of regional medians; compare change to equal-country mean", "Synthetic hackathon performance data", "Shows whether country-level average regional median waits had similar shock magnitude.", "Not pooled patient-level median waits; heterogeneity within countries hidden.", "Supports cross-country comparison, not patient-level claims.", "Inspect country and region variation before prioritizing."),
        _finding("Elective wait recovery by 2024", f"{int(recovery.strictly_recovered_to_2019.sum())}/{len(recovery)} countries at or below 2019", f"2019 wait baseline; recovery denominator usable for {int(recovery.recovery_pct.notna().sum())}/{len(recovery)} countries", "32 synthetic challenge countries", "2019, 2021, 2024", "(2021−2024)/(2021−2019); <=0.1-week positive shocks unclassified", "Synthetic hackathon performance data", "Reports scenario wait recovery while preserving negative and >100% values.", "Tiny/zero/negative denominator makes percent recovery undefined; regional median averages are not pooled medians.", "Treat as transparent recovery status, not a clinical threshold.", "Review absolute weeks and category alongside the percent."),
        _finding("Vacancy and burnout association", None if pd.isna(staffcorr.get("pearson_r")) else round(staffcorr["pearson_r"], 4), "Pearson correlation; pooled region-year n="+str(staffcorr.get("n")), "Synthetic fictional regions", "2018–2024 annual Q4 workforce surveys", "Pearson and Spearman; pooled, between-region and within-region forms", "Synthetic hackathon workforce data", "Correlation is descriptive, not causal.", "Repeated regions; cross-sectional and within-region results can differ; no staffing intervention design.", "Useful for identifying candidate associations only.", "Require local qualitative and operational review before considering actions."),
        _finding("United Kingdom versus EU elective waits", round(float(ukwait.loc[2024, "United Kingdom"]-ukwait.loc[2024, "EU member countries (equal-country mean)"]), 3), "2024 EU equal-country mean", "UK and 10 EU member countries", "2018–2024", "Annual mean regional median waits; EU equal-country average", "Synthetic hackathon performance data", "A scenario-data descriptive comparison; sign indicates UK relative to comparator.", "Fictional regional values; EU mix is fixed to dataset labels.", "Highlights a comparison for further scrutiny.", "Do not present as actual UK/EU performance."),
        _finding("United Kingdom versus EU spending", round(float(ukspend.loc[2024, "United Kingdom"]-ukspend.loc[2024, "EU member countries (equal-country mean)"]), 2), "2024 EU equal-country mean; USD/person/year annualized nominal", "UK and 10 EU member countries", "2018–2024", "Equal-region then equal-country mean; annualized value averaged across quarters", "Synthetic hackathon spending data", "Scenario spending difference in nominal dollars per person.", "Not inflation-adjusted or PPP; cannot be summed across years or read as actual budgets.", "Contextual benchmark only.", "Avoid rankings and causal spending-efficiency claims."),
        _finding("Income group spending change", round(float(start_end_spend.loc[2024]-start_end_spend.loc[2019]), 2), f"2019 mean {start_end_spend.loc[2019]:.2f} USD/person/year", "32 synthetic countries; equal-country means", "2019 vs 2024", "Annualized nominal USD/person values; equal countries", "Synthetic hackathon spending data", "Difference between two scenario cross-country means.", "No inflation adjustment/PPP; 2020–2021 shocks and composition not causal.", "Descriptive only.", "Use income-group benchmarks with country distributions, not as efficiency scores."),
        _finding("Workforce strain and access correlation", round(float(t["region_year_correlations"].loc[t["region_year_correlations"].x.eq("vacancy_rate_pct"), "pearson_r"].iloc[0]), 4), "Region-year vacancy vs elective wait Pearson r", "Synthetic fictional regions", "2018–2024", "Annual regional mean performance joined 1:1 to annual Q4 workforce surveys", "Synthetic hackathon data", "Association aligns annual survey and annual performance at region-year grain.", "No causal identification; annualized performance is a mean; region-year observations repeat over time.", "Potential descriptive investigation prompt only.", "Assess local staffing, demand and service context before any operational decisions."),
        _finding("UK vacancy rate vs EU peer mean", round(float(workforce_uk_eu.loc[2024, "United Kingdom"]-workforce_uk_eu.loc[2024, "EU member countries (equal-country mean)"]), 3), "2024 EU equal-country mean vacancy rate", "United Kingdom vs 10 synthetic EU country series", "Annual Q4 workforce surveys, 2018–2024", "Equal region within country, then equal-country EU mean", "Synthetic hackathon workforce data", "Scenario UK vacancy rate differs from the EU peer mean by the reported percentage points.", "Simulated vacancies; not actual staffing levels or causal evidence.", "Supports peer benchmarking only.", "Use with local staffing data and workforce context."),
        _finding("UK and other high-income burnout after 2022", round(float((burnout_uk_high.loc[2024, "United Kingdom"]-burnout_uk_high.loc[2022, "United Kingdom"])-(burnout_uk_high.loc[2024, "Other high-income countries"]-burnout_uk_high.loc[2022, "Other high-income countries"])), 3), "Difference in 2022–2024 change: UK change minus other high-income equal-country change", "UK vs other high-income synthetic country groups", "2022 to 2024", "Equal region within country then equal countries; burnout index points", "Synthetic hackathon workforce data", "Compares two scenario changes, not a controlled treatment effect.", "Composition, survey reporting and synthetic generation limit interpretation.", "Descriptive comparator, not an explanation of burnout.", "Validate with real workforce evidence and staff consultation."),
        _finding("Respiratory indicator first return quarter", return_row["first_return_quarter"] if pd.notna(return_row["first_return_quarter"]) else "No return observed", f"Pre-pandemic mean {baseline:.3f}%; tolerance +/-0.1 pp", "Equal-country/equal-region synthetic global series", "2021–2024", "Earliest quarterly global mean within 0.1 percentage points of baseline", "Synthetic hackathon performance data", f"{return_row['quarters_within_tolerance_from_2021']} quarters meet the analysis tolerance.", "Tolerance is an analytical convention; indicator is synthetic.", "Makes the return timing explicit.", "Check quarterly and country-level values before interpretation."),
        _finding("Disease trend—cancer incidence", round(float(disease.loc[2024]-disease.loc[2019]), 3), f"2019 equal-country mean {disease.loc[2019]:.3f} per 100,000", "32 synthetic challenge countries", "2019 vs 2024", "Equal regional then equal-country means of synthetic crude incidence values", "Synthetic hackathon performance data", "Scenario change in crude cancer incidence indicator.", "Synthetic; crude rates are age-sensitive and disease values are not true burden estimates.", "Trajectory prompts further review, not burden ranking.", "Interpret with age/reporting caveats and do not infer causation."),
        _finding("Sustainability indicator coverage", int(t["jmp_country_indicators"].iso3.nunique()) if not t["jmp_country_indicators"].empty else 0, "32 challenge countries; JMP rows only with basic service classification", "Real-world JMP country references", "Varies by service and reference year; source files include through 2025", "Count distinct ISO3 represented in processed basic-service observations", "WHO/UNICEF JMP; see Stage 2 provenance audit", "External service coverage is separate from synthetic scenario analytics.", "Incomplete and uneven national coverage; facility-service coverage is not mass of waste generated or fictional-region data.", "Can contextualize SDG 12 service access where observed.", "Show indicator, country, reference year, unit and coverage; never impute or join to fictional regions."),
    ]
    strongest_titles = {"Acute-phase ICU occupancy change", "Lowest quarterly ED performance", "Elective wait recovery by 2024", "Vacancy and burnout association", "Sustainability indicator coverage"}
    strongest = [item for item in output if item["title"] in strongest_titles]
    return {"synthetic_data_notice": SYNTHETIC_NOTICE, "strongest_findings": strongest, "findings": output, "data_limitations": ["No actual admissions, general bed occupancy, stocks, procurement transactions, waste quantities, energy or water consumption are present.", "The fictional region-level performance, workforce and spending variables are simulated.", "All associations are descriptive; correlation is not causation.", "External country indicators are real-world context and are not joined to synthetic fictional regions."]}


def export_analysis(tables: dict[str, pd.DataFrame], output_dir: str | Path, reports_dir: str | Path) -> dict[str, Any]:
    """Write processed tables and machine-readable findings/audit; return summary."""
    t = tables
    out, reports = Path(output_dir), Path(reports_dir)
    out.mkdir(parents=True, exist_ok=True)
    reports.mkdir(parents=True, exist_ok=True)
    for name, frame in tables.items():
        frame.to_csv(out / f"{name}.csv", index=False)
    findings = generate_findings(tables)
    (reports / "eda_findings.json").write_text(json.dumps(findings, indent=2, default=str), encoding="utf-8")
    summary = {"synthetic_data_notice": SYNTHETIC_NOTICE, "table_rows": {name: len(frame) for name, frame in tables.items()}, "table_columns": {name: list(frame.columns) for name, frame in tables.items()}, "finding_count": len(findings["findings"]), "correlations": {"staffing": tables["staffing_correlations"].to_dict("records"), "region_year": tables["region_year_correlations"].to_dict("records")}, "population_weighting_outputs_present": all(name in tables for name in ["country_quarter_population_weighted", "global_quarter_population_weighted"]), "source_fact_grain": {"performance_rows": len(tables["capacity_index"]), "workforce_rows": len(tables["region_year_join"]), "region_year_rows": len(tables["region_year_join"])}, "outlier_flags_retained": True, "sustainability_separated_from_synthetic": True}
    (reports / "eda_summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    md = ["# Stage 3 — Exploratory analysis findings", "", f"> {SYNTHETIC_NOTICE}", "", "All numerical findings are generated from the supplied synthetic tables by `src/analytics.py`. Workforce is annual Q4 survey data. Global comparisons first average regions within country and then weight countries equally; population-weighted sensitivity tables are separate. Annualized spending values are means, not sums. Correlations are descriptive, not causal.", "", "## Findings"]
    for i, finding in enumerate(findings["findings"], 1):
        md += [f"### {i}. {finding['title']}", "", f"- Observed value: {finding['actual_value']}", f"- Baseline/comparison: {finding['comparison_baseline']}", f"- Geography / period: {finding['geography']} / {finding['period']}", f"- Method: {finding['method']}", f"- Interpretation: {finding['interpretation']}", f"- Limitation: {finding['limitations']}", f"- Implication: {finding['implication']}", f"- Recommended next action: {finding['recommended_action']}", ""]
    md += ["## Challenge scope and cautions", "", "Acute shock, elective recovery, spending, workforce, and disease analyses are represented in the exported tables and figures. These are exploratory summaries, not causal findings or clinical recommendations. Disease indicators are synthetic and cannot establish true burden; diabetes is age-adjusted in the source definition while cardiovascular and cancer values are crude/age-sensitive. No admissions, general bed occupancy, inventory, procurement, measured waste mass, energy, or water use are available. JMP/WHO references remain separate from fictional-region analytics; service coverage is not waste quantity.", "", "## Outlier handling", "", "IQR fences flag observations by year for review. Values are retained; no records are removed or winsorized."]
    acute_delta = float(t["icu_country_change"]["acute_minus_pre_pp"].mean())
    lowest_ed = t["global_quarter"].loc[t["global_quarter"]["ed_4hr_pct"].idxmin()]
    recovery_counts = t["country_recovery"]["recovery_category"].value_counts().to_dict()
    burnout_peak = t["workforce_global_year"].loc[t["workforce_global_year"]["burnout_index"].idxmax()]
    all_missing = t["jmp_country_indicator_coverage"].groupby(["iso3", "country_name"])["has_estimate"].any()
    all_missing_codes = all_missing.index[~all_missing].get_level_values("iso3").tolist()
    raw_missing_codes = t["jmp_raw_extract_coverage"].loc[~t["jmp_raw_extract_coverage"]["has_any_raw_extract_record"], "iso3"].tolist()
    md += [
        "", "## Challenge question coverage", "",
        "- Acute shock: country-phase ICU comparisons, regional ICU change ranking, ED quarterly minimum/recovery by phase and respiratory trends by phase are in `data/processed/icu_country_change.csv`, `icu_region_change.csv`, `global_quarter.csv`, `ed_phase_comparison.csv`, and `respiratory_phase_summary.csv`. Equal-country mean ICU acute-minus-pre change: " + f"{acute_delta:.3f} percentage points. Lowest ED quarter: {lowest_ed['year_quarter']} ({lowest_ed['ed_4hr_pct']:.3f}%). Respiratory return uses a declared ±0.1 percentage-point baseline tolerance; first matching quarter: " + f"{t['respiratory_return_summary'].iloc[0]['first_return_quarter']}.",
        "- Elective recovery: 2019/2021 global and country comparisons, five-country Nordic quarterly trajectories, UK/EU annual series and baseline deltas, and region/country recovery classifications are exported separately. Country categories: " + ", ".join(f"{key}={value}" for key, value in sorted(recovery_counts.items())) + ". Similar deterioration is defined as within ±1 week of the equal-country mean 2019–2021 change; see `wait_2019_2021.csv`.",
        "- Expenditure and peer benchmarking: UK/EU and income-group comparisons use equal-country means of nominal annualized USD/person. `spending_2019_2024_comparison.csv` reports co-occurring spend/access changes; `spending_access_correlations.csv` gives Pearson/Spearman associations with ED access, waits, length of stay and readmissions. `resource_correlations.csv` and `region_year_correlations.csv` cover bed density and staffing relationships. None prove waste or efficiency.",
        "- Workforce: global and country annual Q4 summaries identify burnout peak at " + f"{int(burnout_peak['survey_year'])} (mean index {burnout_peak['burnout_index']:.3f}). UK/EU vacancy and UK/other-high-income post-2022 burnout comparisons are in their dedicated outputs. Pooled, between-region, between-country, within-country and within-region vacancy/burnout associations are in `staffing_correlations.csv`.",
        "- Disease: WHO-region trends for cardiovascular, diabetes and cancer indicators and high-/low-income cancer comparisons are exported; `disease_capacity_correlations.csv` assesses associations with the capacity index. Values are simulated recorded indicators, not underlying true burden; age standardisation and detection differ.",
        "- Sustainability: `jmp_latest_country_estimates.csv` retains each country's actual latest reference year; `jmp_country_indicator_coverage.csv` explicitly encodes unavailable combinations as `has_estimate=false`, never zero. Countries without any valid basic-service estimate in the filtered extract: " + (", ".join(all_missing_codes) if all_missing_codes else "none") + ". Countries with no raw extract rows at all: " + (", ".join(raw_missing_codes) if raw_missing_codes else "none") + f". JMP source records span {t['jmp_country_indicators']['year'].min()}–{t['jmp_country_indicators']['year'].max()}; the separate global 2025 table is `jmp_global_2025.csv`. WHO statistics are context only.",
        "", "## Derived indicators", "",
        "Capacity strain uses fixed pooled pre-pandemic empirical midrank percentiles: ICU occupancy and elective waits are higher-is-worse; ED under-four-hour performance is lower-is-worse. The three component scores receive equal weight, remain visible, and all are required for a composite. Scores saturate at the historical reference range ends; they are descriptive percentiles, not validated clinical thresholds. Alternate 50/25/25 weightings are exported.",
        "Recovery percent uses (2021−2024)/(2021−2019). Non-positive shock denominators and positive denominators ≤0.1 weeks are separately flagged and left undefined; negative and >100% recovery values remain intact. Workforce strain is a separate equal-weight index with 2018–2019 reference distributions.",
    ]
    (reports / "eda_findings.md").write_text("\n".join(md), encoding="utf-8")
    return summary
