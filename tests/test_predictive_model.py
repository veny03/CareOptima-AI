import numpy as np
import pandas as pd

from src.predictive_model import (
    build_forecast_frame,
    chronological_splits,
    classify_wait_risk,
)


def _minimal_tables():
    dates = pd.DataFrame({
        "date_id": [1, 2, 3, 4], "year": [2020, 2020, 2020, 2020],
        "quarter": [1, 2, 3, 4], "year_quarter": ["2020 Q1", "2020 Q2", "2020 Q3", "2020 Q4"],
    })
    perf = pd.DataFrame({
        "perf_id": [1, 2, 3, 4], "system_id": [1, 1, 1, 1], "country_id": [1] * 4,
        "date_id": [1, 2, 3, 4], "elective_wait_weeks": [10.0, 12.0, 13.0, 11.0],
        "icu_occupancy_pct": [50.0] * 4, "ed_4hr_pct": [70.0] * 4, "beds_per_1000": [2.0] * 4,
        "readmission_30d_pct": [5.0] * 4, "avg_length_of_stay_days": [4.0] * 4,
        "health_spend_per_capita_usd": [1000.0] * 4, "respiratory_illness_pct": [2.0] * 4,
        "cardiovascular_prevalence_pct": [3.0] * 4, "diabetes_prevalence_pct": [4.0] * 4,
        "cancer_incidence_per_100k": [200.0] * 4,
    })
    workforce = pd.DataFrame({
        "workforce_id": [1], "system_id": [1], "country_id": [1], "date_id": [4],
        "survey_year": [2020], "doctors_per_1000": [2.0], "nurses_per_1000": [5.0],
        "vacancy_rate_pct": [8.0], "burnout_index": [40.0], "international_recruit_pct": [15.0],
    })
    return {
        "performance": perf, "date": dates,
        "health_system": pd.DataFrame({"system_id": [1], "system_code": ["AAA-R1"], "system_name": ["Region"], "country_id": [1]}),
        "country": pd.DataFrame({"country_id": [1], "country_name": ["Example"], "iso3": ["AAA"], "income_group": ["High income"]}),
        "workforce": workforce,
    }


def test_grouped_target_and_workforce_strictly_precedes_origin():
    frame = build_forecast_frame(_minimal_tables()).sort_values("date_id")
    assert frame.target_wait_weeks.tolist()[:3] == [12.0, 13.0, 11.0]
    assert pd.isna(frame.iloc[0].survey_year)
    assert pd.isna(frame.iloc[3].survey_year)  # same-quarter Q4 survey excluded
    assert (frame.staff_date_id.dropna() < frame.loc[frame.staff_date_id.notna(), "date_id"]).all()


def test_split_is_chronological_and_uses_target_year():
    rows = []
    for target_year, target_date in [(2022, 20), (2023, 24), (2024, 28)]:
        rows.append({"target_wait_weeks": 1.0, "target_year": target_year, "date_id": target_date - 1, "target_date_id": target_date})
    parts = chronological_splits(pd.DataFrame(rows))
    assert len(parts["train"]) == len(parts["validation"]) == len(parts["test"]) == 1
    assert parts["test"].target_year.iloc[0] == 2024


def test_split_rejects_empty_or_nonconsecutive_data():
    with np.testing.assert_raises(ValueError):
        chronological_splits(pd.DataFrame({"target_wait_weeks": [2.], "target_year": [2023], "date_id": [2], "target_date_id": [3]}))
    frame = pd.DataFrame({
        "target_wait_weeks": [1., 2., 3.], "target_year": [2022, 2023, 2024],
        "date_id": [1, 2, 3], "target_date_id": [2, 3, 5],
    })
    with np.testing.assert_raises(AssertionError):
        chronological_splits(frame)


def test_risk_rule_never_downgrades_high_stable_wait_to_lower_risk():
    assert classify_wait_risk(22, 22, 20) == "Elevated persistent pressure"
    assert classify_wait_risk(15, 17, 20) == "Deteriorating"
    assert classify_wait_risk(22, 24, 20) == "High combined pressure and deterioration"
    assert classify_wait_risk(10, 10.5, 20) == "Lower relative risk"
