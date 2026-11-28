"""Validation and preparation helpers for external sustainability references."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import hashlib
import json

import pandas as pd


JMP_COLUMNS = ["country", "year", "residence_type", "service_type", "service_level", "value", "population"]
JMP_DOMAINS = {
    "Water": "basic_water_service_pct",
    "Sanitation": "basic_sanitation_service_pct",
    "Hygiene": "basic_hygiene_service_pct",
    "Environmental cleaning": "basic_environmental_cleaning_service_pct",
    "Health care waste": "basic_health_care_waste_management_service_pct",
}
WHO_REFERENCE_ROWS = [
    {"reference_id": "waste_general_share", "value": 85, "unit": "% of health-care waste generated", "definition": "Approximate share of health-care waste that is general/non-hazardous.", "population_scope": "Health-care activities; global contextual statistic", "publication_date": "2024-10-24", "source_url": "https://www.who.int/news-room/fact-sheets/detail/health-care-waste/"},
    {"reference_id": "waste_hazardous_share", "value": 15, "unit": "% of health-care waste generated", "definition": "Approximate share of health-care waste that is hazardous.", "population_scope": "Health-care activities; global contextual statistic", "publication_date": "2024-10-24", "source_url": "https://www.who.int/news-room/fact-sheets/detail/health-care-waste/"},
    {"reference_id": "hazardous_waste_high_income_upper_average", "value": 0.5, "unit": "kg hazardous waste / hospital bed / day", "definition": "WHO states high-income countries generate on average up to this amount.", "population_scope": "High-income countries; broad average/upper phrasing from fact sheet", "publication_date": "2024-10-24", "source_url": "https://www.who.int/news-room/fact-sheets/detail/health-care-waste/"},
    {"reference_id": "hazardous_waste_low_income_average", "value": 0.2, "unit": "kg hazardous waste / hospital bed / day", "definition": "WHO states low-income countries generate on average this amount; the fact sheet cautions that waste may be poorly segregated.", "population_scope": "Low-income countries; broad average", "publication_date": "2024-10-24", "source_url": "https://www.who.int/news-room/fact-sheets/detail/health-care-waste/"},
]


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_jmp_country_file(path: str | Path) -> pd.DataFrame:
    frame = pd.read_csv(path, encoding="utf-8-sig", low_memory=False)
    missing_columns = sorted(set(JMP_COLUMNS) - set(frame.columns))
    if missing_columns:
        raise ValueError(f"JMP file is missing required columns: {missing_columns}")
    frame = frame[JMP_COLUMNS].copy()
    frame["year"] = pd.to_numeric(frame["year"], errors="coerce")
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    frame["population"] = pd.to_numeric(frame["population"], errors="coerce")
    return frame


def prepare_jmp_basic_indicators(frame: pd.DataFrame) -> pd.DataFrame:
    """Select country-level total-residence basic-service estimates only.

    JMP's literal "Insufficient data" category is excluded regardless of its
    numeric `value`; it is not interpreted as 100% coverage.
    """
    prepared = frame.loc[
        frame["service_type"].isin(JMP_DOMAINS)
        & frame["service_level"].eq("Basic service")
        & frame["residence_type"].eq("total")
    ].copy()
    prepared["indicator"] = prepared["service_type"].map(JMP_DOMAINS)
    prepared = prepared.rename(columns={"country": "iso3", "value": "coverage_pct", "population": "estimate_population"})
    prepared["coverage_pct"] = pd.to_numeric(prepared["coverage_pct"], errors="coerce")
    prepared["year"] = pd.to_numeric(prepared["year"], errors="coerce", downcast="integer")
    return prepared[["iso3", "year", "residence_type", "service_type", "indicator", "service_level", "coverage_pct", "estimate_population"]].sort_values(["iso3", "indicator", "year"]).reset_index(drop=True)


def validate_jmp_file(frame: pd.DataFrame, challenge_iso3: set[str]) -> dict[str, Any]:
    required_ok = set(JMP_COLUMNS).issubset(frame.columns)
    bad_value = int((frame["value"].notna() & ~frame["value"].between(0, 100)).sum())
    basic = prepare_jmp_basic_indicators(frame)
    duplicate_keys = int(basic.duplicated(["iso3", "year", "indicator"], keep=False).sum())
    reported_countries = set(frame["country"].dropna().astype(str))
    domain_rows = {}
    latest = basic.groupby("indicator")["year"].agg(["min", "max", "count"]).to_dict("index")
    for source_domain in JMP_DOMAINS:
        subset = basic.loc[basic["service_type"].eq(source_domain)]
        domain_countries = set(subset["iso3"].astype(str))
        domain_2025_countries = set(subset.loc[subset["year"].eq(2025), "iso3"].astype(str))
        domain_rows[source_domain] = {
            "basic_service_records": int(len(subset)),
            "countries_with_basic_service_estimate": int(len(domain_countries)),
            "countries_with_2025_estimate": int(len(domain_2025_countries)),
            "countries_with_basic_service_estimate_iso3": sorted(domain_countries & challenge_iso3),
            "challenge_countries_missing_basic_service_estimate": sorted(challenge_iso3 - domain_countries),
            "countries_with_2025_estimate_iso3": sorted(domain_2025_countries & challenge_iso3),
            "basic_service_year_min": int(subset["year"].min()) if len(subset) else None,
            "basic_service_year_max": int(subset["year"].max()) if len(subset) else None,
        }
    available_countries = set(basic["iso3"].astype(str))
    country_records = sorted(reported_countries & challenge_iso3)
    return {
        "required_columns_present": required_ok,
        "raw_rows": int(len(frame)),
        "raw_null_counts": {str(column): int(value) for column, value in frame.isna().sum().items()},
        "invalid_numeric_coverage_count": bad_value,
        "raw_literal_insufficient_data_rows": int(frame["service_level"].eq("Insufficient data").sum()),
        "basic_service_rows": int(len(basic)),
        "basic_service_duplicate_country_year_indicator_rows": duplicate_keys,
        "challenge_country_count": len(challenge_iso3),
        "challenge_countries_with_any_raw_records": len(country_records),
        "challenge_countries_without_raw_records": sorted(challenge_iso3 - reported_countries),
        "challenge_countries_with_any_basic_service_estimate": len(available_countries & challenge_iso3),
        "basic_service_year_range_by_indicator": latest,
        "domain_coverage": domain_rows,
        "value_range_valid": bad_value == 0,
        "basic_keys_unique": duplicate_keys == 0,
    }


def build_external_audit(raw_path: Path, jmp_frame: pd.DataFrame, challenge_country_path: Path, retrieved_on: str) -> dict[str, Any]:
    challenge_countries = pd.read_csv(challenge_country_path, encoding="utf-8-sig")
    challenge_iso3 = set(challenge_countries["iso3"].astype(str))
    audit = validate_jmp_file(jmp_frame, challenge_iso3)
    audit.update({
        "retrieval_date": retrieved_on,
        "raw_exact_duplicate_rows": int(jmp_frame.duplicated(keep=False).sum()),
        "negative_population_field_rows": int((jmp_frame["population"] < 0).sum()),
        "sources": {
            "jmp_api": {
                "name": "WHO/UNICEF Joint Monitoring Programme (JMP) healthcare-facility country estimates",
                "source_url": "https://api.washdata.org/v1/healthcare/estimates/country",
                "documentation_url": "https://washdata.org/data/api",
                "associated_2026_report_publication_date": "2026-08-18",
                "downloaded_file": raw_path.name,
                "sha256": sha256_file(raw_path),
                "query_scope": "32 challenge ISO3 codes; residence_type=total; all available years; Water, Sanitation, Hygiene, Environmental cleaning, Health care waste; CSV",
                "unit": "percentage of health-care facilities for service ladder levels; accompanying population field as returned by JMP",
                "data_use": "Country-level context only. Not representative values for fictional health-system regions and not quantity of waste generated.",
            },
            "who_health_care_waste": {
                "name": "WHO Health-care waste fact sheet",
                "source_url": "https://www.who.int/news-room/fact-sheets/detail/health-care-waste/",
                "publication_date": "2024-10-24",
                "downloaded_file": "who_health_care_waste_reference_statistics.csv",
                "retrieval_date": retrieved_on,
                "use_limit": "Global/income-group context only. These statistics are not country-specific data or defensible marginal bed-day factors for the scenario simulator.",
            },
        },
        "synthetic_data_separation": "JMP/WHO records in this audit are real-world external references. The challenge performance/workforce/spending values and regions remain synthetic and are not joined to infer relationships.",
        "limitations": [
            "JMP country-level coverage is incomplete across the 32 challenge countries and varies by indicator and reference year.",
            "JMP service coverage measures facility service availability, not kilograms or total waste generated.",
            "Do not treat country estimates as observations for the challenge's fictional subnational regions.",
            "Rows labelled Insufficient data are unavailable, even where JMP's numeric value field is populated; they are not service coverage estimates.",
            "WHO's broad hazardous-waste averages are contextual benchmarks only and must not be used as a measured waste baseline or marginal avoidable factor.",
        ],
    })
    return audit


def write_json(path: str | Path, payload: dict[str, Any]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
