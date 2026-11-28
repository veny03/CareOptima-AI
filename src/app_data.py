"""Portable local data access and filter helpers for the Streamlit application."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from src.analytics import enrich_tables
from src.data_loader import load_raw_tables


PROCESSED_TABLES = (
    "global_quarter", "country_quarter", "country_year", "phase_comparison",
    "country_recovery", "region_recovery", "global_wait_change", "nordic_wait_quarterly", "uk_eu_trends",
    "spending_2019_2024_comparison", "income_benchmarks", "workforce_country_year",
    "workforce_global_year", "uk_eu_workforce_trends", "uk_vs_high_income_burnout",
    "disease_who_region_year", "disease_income_year", "spending_access",
    "staffing_correlations", "region_year_correlations", "region_year_join", "capacity_weight_sensitivity",
    "capacity_index", "jmp_latest_country_estimates", "jmp_country_indicator_coverage",
    "jmp_raw_extract_coverage", "jmp_global_2025", "who_waste_reference",
    "model_predictions", "next_quarter_forecasts", "ridge_coefficients",
    "ridge_permutation_importance_validation", "random_forest_permutation_importance_validation",
)


class ApplicationDataError(RuntimeError):
    """Raised when required local challenge tables are unavailable or malformed."""


def _read_csv_if_present(path: Path, missing: list[str]) -> pd.DataFrame:
    if not path.is_file():
        missing.append(str(path.relative_to(path.parents[2])))
        return pd.DataFrame()
    return pd.read_csv(path, encoding="utf-8-sig", low_memory=False)


def _read_json_if_present(path: Path, missing: list[str]) -> dict[str, Any]:
    if not path.is_file():
        missing.append(str(path.relative_to(path.parents[2])))
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ApplicationDataError(f"Could not read {path.name}: {exc}") from exc


def load_app_data(project_root: str | Path) -> dict[str, Any]:
    """Load verified local data; optional Stage 3/4 outputs can be absent safely."""
    root = Path(project_root).resolve()
    try:
        raw = load_raw_tables(root / "data" / "raw")
        enriched = enrich_tables(raw)
    except (OSError, ValueError, KeyError) as exc:
        raise ApplicationDataError(
            f"Required raw data could not be loaded from {root / 'data' / 'raw'}: {exc}"
        ) from exc

    missing: list[str] = []
    processed = {
        name: _read_csv_if_present(root / "data" / "processed" / f"{name}.csv", missing)
        for name in PROCESSED_TABLES
    }
    for name in ["jmp_basic_service_indicators", "jmp_healthcare_32_country_estimates", "jmp_global_2025_hcf_summary", "who_health_care_waste_reference_statistics"]:
        processed[f"external_{name}"] = _read_csv_if_present(root / "data" / "external" / f"{name}.csv", missing)

    reports = {
        "eda_findings": _read_json_if_present(root / "reports" / "eda_findings.json", missing),
        "model_metrics": _read_json_if_present(root / "reports" / "model_metrics.json", missing),
        "external_audit": _read_json_if_present(root / "reports" / "external_data_audit.json", missing),
    }
    artifact_path = root / "models" / "waiting_time_model.joblib"
    artifact_available = artifact_path.is_file()
    return {
        "root": root,
        "raw": raw,
        "performance": enriched["performance"],
        "workforce": enriched["workforce"],
        "health_system": enriched["health_system"],
        "processed": processed,
        "reports": reports,
        "model_artifact_path": artifact_path if artifact_available else None,
        "model_artifact_available": artifact_available,
        "missing_optional_files": sorted(set(missing)),
    }


def filter_performance(
    frame: pd.DataFrame,
    country_name: str | None = None,
    system_code: str | None = None,
    start_year: int | None = None,
    end_year: int | None = None,
) -> pd.DataFrame:
    """Filter performance rows without changing their system-quarter grain."""
    selected = frame.copy()
    if selected.empty:
        return selected
    if country_name and country_name != "All countries":
        selected = selected.loc[selected.country_name.eq(country_name)]
    if system_code and system_code != "All regions":
        selected = selected.loc[selected.system_code.eq(system_code)]
    if start_year is not None:
        selected = selected.loc[selected.year.ge(start_year)]
    if end_year is not None:
        selected = selected.loc[selected.year.le(end_year)]
    return selected.copy()


def latest_country_estimate(
    estimates: pd.DataFrame, iso3: str, indicator: str, year: int | None = None
) -> pd.DataFrame:
    """Return only the requested source year; never silently substitute another year."""
    if estimates.empty:
        return estimates.copy()
    result = estimates.loc[
        estimates.iso3.eq(iso3) & estimates.indicator.eq(indicator)
    ].copy()
    if year is not None:
        result = result.loc[result.year.eq(year)]
    return result.sort_values("year")

