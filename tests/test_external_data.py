from pathlib import Path
import sys

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.external_data import JMP_COLUMNS, load_jmp_country_file, prepare_jmp_basic_indicators, validate_jmp_file


@pytest.fixture(scope="module")
def real_jmp():
    return load_jmp_country_file(ROOT / "data" / "external" / "jmp_healthcare_32_country_estimates.csv")


def test_jmp_raw_extract_schema_and_values(real_jmp):
    audit = validate_jmp_file(real_jmp, set(pd.read_csv(ROOT / "data" / "raw" / "country.csv").iso3))
    assert audit["required_columns_present"]
    assert audit["value_range_valid"]
    assert audit["basic_keys_unique"]
    assert audit["raw_null_counts"] == {column: 0 for column in JMP_COLUMNS}


def test_insufficient_data_is_not_misread_as_coverage():
    sample = pd.DataFrame([
        {"country": "AAA", "year": 2025, "residence_type": "total", "service_type": "Water", "service_level": "Insufficient data", "value": 100, "population": 1000},
        {"country": "AAA", "year": 2024, "residence_type": "total", "service_type": "Water", "service_level": "Basic service", "value": 75, "population": 1000},
    ])
    prepared = prepare_jmp_basic_indicators(sample)
    assert len(prepared) == 1
    assert prepared.iloc[0]["year"] == 2024
    assert prepared.iloc[0]["coverage_pct"] == 75


def test_country_and_indicator_coverage_is_actual(real_jmp):
    audit = validate_jmp_file(real_jmp, set(pd.read_csv(ROOT / "data" / "raw" / "country.csv").iso3))
    assert audit["challenge_country_count"] == 32
    assert audit["challenge_countries_with_any_raw_records"] == 28
    assert audit["challenge_countries_without_raw_records"] == ["AUS", "CAN", "NZL", "SWE"]
    assert set(audit["domain_coverage"]) == {"Water", "Sanitation", "Hygiene", "Environmental cleaning", "Health care waste"}


def test_invalid_percentages_and_duplicate_basic_keys_are_detected():
    sample = pd.DataFrame([
        {"country": "AAA", "year": 2025, "residence_type": "total", "service_type": "Water", "service_level": "Basic service", "value": 101, "population": 100},
        {"country": "AAA", "year": 2025, "residence_type": "total", "service_type": "Water", "service_level": "Basic service", "value": 80, "population": 100},
    ])
    audit = validate_jmp_file(sample, {"AAA"})
    assert not audit["value_range_valid"]
    assert not audit["basic_keys_unique"]


def test_curated_who_reference_statistics_are_separate_and_sourced():
    who = pd.read_csv(ROOT / "data" / "external" / "who_health_care_waste_reference_statistics.csv")
    jmp_global = pd.read_csv(ROOT / "data" / "external" / "jmp_global_2025_hcf_summary.csv")
    assert set(who["reference_id"]) == {
        "waste_general_share",
        "waste_hazardous_share",
        "hazardous_waste_high_income_upper_average",
        "hazardous_waste_low_income_average",
    }
    assert who["source_url"].str.startswith("https://www.who.int/").all()
    assert set(who["publication_date"]) == {"2024-10-24"}
    assert len(jmp_global) == 5
    assert set(jmp_global["reference_year"]) == {2025}
    assert jmp_global["source_url"].str.startswith("https://data.unicef.org/").all()
