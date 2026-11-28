from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data_loader import EXPECTED_ROWS, build_joined_tables, load_raw_tables, audit_tables


@pytest.fixture(scope="module")
def tables():
    return load_raw_tables(ROOT / "data" / "raw")


def test_expected_rows_and_keys(tables):
    audit = audit_tables(tables)
    for name, count in EXPECTED_ROWS.items():
        assert audit["datasets"][name]["rows"] == count
        assert audit["datasets"][name]["schema"]["matches_expected"]
        assert audit["datasets"][name]["primary_key"]["unique"]
    assert audit["datasets"]["performance"]["composite_keys"][0]["unique"]
    assert audit["datasets"]["workforce"]["composite_keys"][0]["unique"]


def test_relationships_and_grain(tables):
    audit = audit_tables(tables)
    assert all(item["valid"] for item in audit["relationships"].values())
    assert audit["date_coverage"]["min_quarter"] == "2018 Q1"
    assert audit["date_coverage"]["max_quarter"] == "2024 Q4"
    assert audit["date_coverage"]["quarter_values_valid"]
    assert audit["date_coverage"]["start_before_end"]
    assert audit["workforce_grain"]["all_q4"]
    assert audit["workforce_grain"]["survey_year_matches_date"]


def test_validated_joins_preserve_fact_grain(tables):
    joined = build_joined_tables(tables)
    assert len(joined["performance_enriched"]) == len(tables["performance"])
    assert len(joined["workforce_enriched"]) == len(tables["workforce"])
    assert len(joined["region_year"]) == len(tables["workforce"])


def test_invalid_missing_file_is_clear(tmp_path):
    with pytest.raises(FileNotFoundError, match="Missing required raw datasets"):
        load_raw_tables(tmp_path)
