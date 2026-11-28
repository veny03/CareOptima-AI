"""Load, validate, audit, and safely join the synthetic challenge datasets."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import json

import pandas as pd


DATASETS = ("country", "date", "health_system", "performance", "workforce")
FILES = {
    "country": "country.csv",
    "date": "date.csv",
    "health_system": "health_system.csv",
    "performance": "fact_health_performance.csv",
    "workforce": "workforce.csv",
}
EXPECTED_ROWS = {"country": 32, "date": 28, "health_system": 212, "performance": 5936, "workforce": 1484}
EXPECTED_COLUMNS = {
    "country": ["country_id", "iso3", "country_name", "who_region", "income_group", "is_oecd_member", "is_eu_member", "healthcare_model", "population_millions"],
    "date": ["date_id", "quarter_start_date", "quarter_end_date", "year", "quarter", "year_quarter", "uk_fiscal_year", "pandemic_phase", "is_acute_pandemic"],
    "health_system": ["system_id", "country_id", "system_code", "system_name", "area_type", "population_thousands", "hospitals_count"],
    "performance": ["perf_id", "system_id", "country_id", "date_id", "beds_per_1000", "icu_occupancy_pct", "ed_4hr_pct", "elective_wait_weeks", "excess_mortality_per_100k", "mortality_per_1000", "readmission_30d_pct", "avg_length_of_stay_days", "cardiovascular_prevalence_pct", "diabetes_prevalence_pct", "cancer_incidence_per_100k", "respiratory_illness_pct", "health_spend_per_capita_usd"],
    "workforce": ["workforce_id", "system_id", "country_id", "date_id", "survey_year", "doctors_per_1000", "nurses_per_1000", "vacancy_rate_pct", "burnout_index", "international_recruit_pct"],
}
PRIMARY_KEYS = {"country": ["country_id"], "date": ["date_id"], "health_system": ["system_id"], "performance": ["perf_id"], "workforce": ["workforce_id"]}
COMPOSITE_KEYS = {"performance": ["system_id", "date_id"], "workforce": ["system_id", "survey_year"]}
FOREIGN_KEYS = {
    "health_system": {"country_id": ("country", "country_id")},
    "performance": {"system_id": ("health_system", "system_id"), "country_id": ("country", "country_id"), "date_id": ("date", "date_id")},
    "workforce": {"system_id": ("health_system", "system_id"), "country_id": ("country", "country_id"), "date_id": ("date", "date_id")},
}
BOOLEAN_COLUMNS = {"is_oecd_member", "is_eu_member", "is_acute_pandemic"}
DATE_COLUMNS = {"quarter_start_date", "quarter_end_date"}


@dataclass(frozen=True)
class DatasetBundle:
    tables: dict[str, pd.DataFrame]
    audit: dict[str, Any]


def _read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, encoding="utf-8-sig", low_memory=False)


def load_raw_tables(raw_dir: str | Path) -> dict[str, pd.DataFrame]:
    raw_path = Path(raw_dir)
    missing = [str(raw_path / FILES[name]) for name in DATASETS if not (raw_path / FILES[name]).is_file()]
    if missing:
        raise FileNotFoundError(f"Missing required raw datasets: {missing}")
    tables = {name: _read_csv(raw_path / FILES[name]) for name in DATASETS}
    for table in tables.values():
        for column in table.columns:
            if column in BOOLEAN_COLUMNS:
                table[column] = table[column].map({"TRUE": True, "FALSE": False, True: True, False: False})
            elif column in DATE_COLUMNS:
                table[column] = pd.to_datetime(table[column], errors="coerce")
    return tables


def _check_key(frame: pd.DataFrame, columns: list[str]) -> dict[str, Any]:
    missing = int(frame[columns].isna().any(axis=1).sum())
    duplicates = int(frame.duplicated(columns, keep=False).sum())
    return {"columns": columns, "missing_rows": missing, "duplicate_rows": duplicates, "unique": missing == 0 and duplicates == 0}


def _range_check(frame: pd.DataFrame) -> dict[str, Any]:
    checks: dict[str, Any] = {}
    bounded = [c for c in frame.columns if c.endswith("_pct") or c in {"burnout_index", "international_recruit_pct"}]
    for column in bounded:
        values = pd.to_numeric(frame[column], errors="coerce")
        checks[column] = {"min": values.min(), "max": values.max(), "outside_0_100": int(((values < 0) | (values > 100)).sum())}
    for column in ["beds_per_1000", "elective_wait_weeks", "avg_length_of_stay_days", "doctors_per_1000", "nurses_per_1000", "population_millions", "population_thousands", "hospitals_count"]:
        if column in frame:
            values = pd.to_numeric(frame[column], errors="coerce")
            checks[column] = {"min": values.min(), "max": values.max(), "negative_count": int((values < 0).sum())}
    return checks


def audit_tables(tables: dict[str, pd.DataFrame]) -> dict[str, Any]:
    audit: dict[str, Any] = {"synthetic_data_notice": "Synthetic hackathon scenario — not actual country performance", "datasets": {}, "relationships": {}, "joins": {}}
    for name in DATASETS:
        frame = tables[name]
        missing_columns = sorted(set(PRIMARY_KEYS[name]) - set(frame.columns))
        audit["datasets"][name] = {
            "file": FILES[name], "rows": len(frame), "columns": list(frame.columns),
            "schema": {"missing_columns": sorted(set(EXPECTED_COLUMNS[name]) - set(frame.columns)), "unexpected_columns": sorted(set(frame.columns) - set(EXPECTED_COLUMNS[name])), "matches_expected": list(frame.columns) == EXPECTED_COLUMNS[name]},
            "expected_rows": EXPECTED_ROWS[name], "row_count_matches": len(frame) == EXPECTED_ROWS[name],
            "missing_values": {str(k): int(v) for k, v in frame.isna().sum().items() if v},
            "total_missing_values": int(frame.isna().sum().sum()),
            "primary_key": _check_key(frame, PRIMARY_KEYS[name]) if not missing_columns else {"columns": PRIMARY_KEYS[name], "missing_definition": missing_columns},
            "composite_keys": [_check_key(frame, COMPOSITE_KEYS[name])] if name in COMPOSITE_KEYS else [],
            "range_checks": _range_check(frame),
        }
    for child, mappings in FOREIGN_KEYS.items():
        for child_col, (parent, parent_col) in mappings.items():
            child_values = set(tables[child][child_col].dropna())
            parent_values = set(tables[parent][parent_col].dropna())
            audit["relationships"][f"{child}.{child_col}->{parent}.{parent_col}"] = {"orphan_count": len(child_values - parent_values), "valid": child_values <= parent_values}
    performance = tables["performance"].merge(tables["health_system"][["system_id", "country_id"]], on="system_id", how="left", suffixes=("", "_system"))
    workforce = tables["workforce"].merge(tables["health_system"][["system_id", "country_id"]], on="system_id", how="left", suffixes=("", "_system"))
    workforce = workforce.merge(tables["date"][["date_id", "year", "quarter"]], on="date_id", how="left", validate="many_to_one")
    audit["relationships"]["performance_country_agreement"] = {"mismatch_count": int((performance["country_id"] != performance["country_id_system"]).sum()), "valid": bool((performance["country_id"] == performance["country_id_system"]).all())}
    audit["relationships"]["workforce_country_agreement"] = {"mismatch_count": int((workforce["country_id"] != workforce["country_id_system"]).sum()), "valid": bool((workforce["country_id"] == workforce["country_id_system"]).all())}
    dates = tables["date"].sort_values("date_id")
    audit["date_coverage"] = {"min_quarter": dates["year_quarter"].iloc[0], "max_quarter": dates["year_quarter"].iloc[-1], "unique_quarters": int(dates["year_quarter"].nunique()), "date_ordered": bool(dates["quarter_start_date"].is_monotonic_increasing), "date_ids_consecutive": bool((dates["date_id"].diff().dropna() == 1).all()), "quarter_values_valid": bool(dates["quarter"].isin([1, 2, 3, 4]).all()), "start_before_end": bool((dates["quarter_start_date"] <= dates["quarter_end_date"]).all())}
    audit["workforce_grain"] = {"all_q4": bool(tables["workforce"]["date_id"].isin(tables["date"].loc[tables["date"]["quarter"] == 4, "date_id"]).all()), "survey_year_matches_date": bool((workforce["survey_year"] == workforce["year"]).all())}
    return audit


def build_joined_tables(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Return validated many-to-one joins without changing fact-table row counts."""
    country = tables["country"]
    system = tables["health_system"].merge(country, on="country_id", how="left", validate="many_to_one", suffixes=("", "_country"))
    performance = tables["performance"].merge(system, on="system_id", how="left", validate="many_to_one", suffixes=("", "_system"))
    performance = performance.merge(tables["date"], on="date_id", how="left", validate="many_to_one", suffixes=("", "_date"))
    workforce = tables["workforce"].merge(system, on="system_id", how="left", validate="many_to_one", suffixes=("", "_system"))
    workforce = workforce.merge(tables["date"], on="date_id", how="left", validate="many_to_one", suffixes=("", "_date"))
    performance_annual = performance.groupby(["system_id", "country_id", "year"], as_index=False).agg({"elective_wait_weeks": "mean", "icu_occupancy_pct": "mean", "ed_4hr_pct": "mean", "health_spend_per_capita_usd": "mean"})
    region_year = performance_annual.merge(workforce, on=["system_id", "country_id", "year"], how="left", validate="one_to_one", suffixes=("_performance", "_workforce"))
    return {"health_system": system, "performance_enriched": performance, "workforce_enriched": workforce, "region_year": region_year}


def run_audit(raw_dir: str | Path, output_path: str | Path) -> DatasetBundle:
    tables = load_raw_tables(raw_dir)
    audit = audit_tables(tables)
    joined = build_joined_tables(tables)
    audit["joins"] = {name: {"rows": len(frame)} for name, frame in joined.items()}
    audit["joins"]["performance_row_count_preserved"] = len(joined["performance_enriched"]) == len(tables["performance"])
    audit["joins"]["workforce_row_count_preserved"] = len(joined["workforce_enriched"]) == len(tables["workforce"])
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(audit, indent=2, default=str), encoding="utf-8")
    return DatasetBundle(tables=tables, audit=audit)
