"""Stage 5 application data, scenario, recommendation and startup tests."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.app_data import filter_performance, latest_country_estimate, load_app_data
from src.recommendations import generate_recommendations, render_management_brief
from src.scenarios import calculate_capacity_scenario, calculate_inventory_scenario


ROOT = Path(__file__).resolve().parents[1]


def test_app_loads_verified_sources_without_changing_fact_grain():
    data = load_app_data(ROOT)
    assert len(data["performance"]) == 5936
    assert len(data["workforce"]) == 1484
    assert data["performance"].perf_id.is_unique
    assert data["workforce"].workforce_id.is_unique
    assert data["processed"]["region_year_join"].shape[0] == 1484
    assert data["model_artifact_available"]
    assert not data["missing_optional_files"]


def test_performance_filter_preserves_region_quarter_rows():
    source = pd.DataFrame({
        "country_name": ["A", "A", "B"], "system_code": ["A1", "A1", "B1"],
        "year": [2020, 2021, 2021], "value": [1, 2, 3],
    })
    result = filter_performance(source, "A", "A1", 2021, 2021)
    assert result.to_dict("records") == [{"country_name": "A", "system_code": "A1", "year": 2021, "value": 2}]
    assert len(source) == 3


def test_external_estimate_lookup_does_not_substitute_missing_year_or_country():
    estimates = pd.DataFrame({"iso3": ["AAA", "AAA"], "indicator": ["water", "water"], "year": [2020, 2022], "value": [40, 50]})
    assert latest_country_estimate(estimates, "AAA", "water", 2021).empty
    assert latest_country_estimate(estimates, "BBB", "water").empty


def test_executive_headlines_are_derived_from_saved_analysis_outputs():
    from app import _executive_metrics

    data = load_app_data(ROOT)
    headlines = _executive_metrics(data)
    phase = data["processed"]["phase_comparison"].groupby("pandemic_phase").icu_occupancy_pct.mean()
    expected_icu = phase["Acute Pandemic"] - phase["Pre-Pandemic"]
    expected_wait = data["processed"]["global_wait_change"].iloc[0]["change_2019_to_2021_weeks"]
    expected_recovered = int(data["processed"]["country_recovery"]["strictly_recovered_to_2019"].sum())
    model = data["reports"]["model_metrics"]["selected_model_by_validation_mae"]
    expected_improvement = data["reports"]["model_metrics"]["test_improvement_vs_persistence_pct"][model]
    assert headlines["icu_delta_pp"] == pytest.approx(expected_icu)
    assert headlines["wait_delta_weeks"] == pytest.approx(expected_wait)
    assert headlines["countries_recovered"] == expected_recovered
    assert headlines["model_test_improvement_pct"] == pytest.approx(expected_improvement)


def test_capacity_scenario_formulas_separate_fixed_admissions_and_redeployment():
    result = calculate_capacity_scenario(100, 5, 4, water_litres_per_bed_day=10, waste_kg_per_bed_day=0.5)
    assert result["baseline_occupied_bed_days"] == 500
    assert result["proposed_occupied_bed_days_fixed_admissions"] == 400
    assert result["bed_days_released"] == 100
    assert result["equivalent_full_year_beds"] == pytest.approx(100 / 365)
    assert result["theoretical_additional_episodes"] == 25
    assert result["potential_water_avoided_litres_fixed_admissions"] == 1000
    assert result["potential_waste_avoided_kg_fixed_admissions"] == 50
    assert result["resource_factors_user_entered"]


def test_capacity_scenario_zero_reduction_is_a_valid_zero_release():
    result = calculate_capacity_scenario(250, 6, 6)
    assert result["baseline_occupied_bed_days"] == result["proposed_occupied_bed_days_fixed_admissions"] == 1500
    assert result["bed_days_released"] == 0
    assert result["theoretical_additional_episodes"] == 0


@pytest.mark.parametrize("args", [
    (10, 0, 1), (10, 2, 3), (-1, 2, 1), (float("inf"), 2, 1), (10, 2, 1, -1),
])
def test_capacity_scenario_rejects_invalid_inputs(args):
    with pytest.raises(ValueError):
        calculate_capacity_scenario(*args)


def test_inventory_scenario_reorder_zero_demand_and_fefo_calculations():
    result = calculate_inventory_scenario("gauze", 100, 10, 5, 20, 2, 30, 2, 5)
    assert result["coverage_days"] == 10
    assert result["lead_time_demand_units"] == 50
    assert result["reorder_point_units"] == 70
    assert result["reorder_point_gap_units"] == 0
    assert result["expiring_lot_consumption_before_expiry_units"] == 15
    assert result["potential_expiry_exposure_units"] == 15
    assert calculate_inventory_scenario("gauze", 0, 0, 5, 0, 2)["coverage_days"] is None
    shortage = calculate_inventory_scenario("gauze", 10, 5, 4, 10, 2)
    assert shortage["reorder_point_gap_units"] == 20
    assert "Potential stockout" in shortage["stockout_status"]
    low_risk = calculate_inventory_scenario("gauze", 300, 2, 5, 5, 2)
    assert low_risk["reorder_point_gap_units"] == 0
    assert not low_risk["reorder_review"]
    assert low_risk["stockout_status"] == "No reorder trigger under this simple rule"


@pytest.mark.parametrize("args", [
    ("", 10, 1, 1, 1, 1), ("item", -1, 1, 1, 1, 1),
    ("item", 1, 1, 1, 1, 1, 1, 1, 1),
    ("item", 1, float("nan"), 1, 1, 1),
])
def test_inventory_scenario_rejects_invalid_inputs(args):
    with pytest.raises(ValueError):
        calculate_inventory_scenario(*args)


def test_recommendations_are_dynamic_and_brief_is_scope_specific():
    region = pd.Series({
        "country_name": "Exampleland", "system_code": "EX-01", "year_quarter": "2024 Q4",
        "elective_wait_weeks": 20, "ed_4hr_pct": 50, "capacity_strain_index": 90,
        "avg_length_of_stay_days": 8, "readmission_30d_pct": 20,
    })
    thresholds = {"wait_q75_weeks": 15, "ed_q25_pct": 60, "capacity_q75": 75,
                 "los_q75_days": 7, "readmission_q75_pct": 15,
                 "vacancy_q75_pct": 10, "burnout_q75": 60}
    actions = generate_recommendations(region, thresholds)
    assert {action["issue"] for action in actions} >= {
        "Relative elective waiting-time pressure", "Relative emergency access pressure",
        "High relative capacity strain index", "Length-of-stay and readmission review",
    }
    brief = render_management_brief(region, actions)
    assert "Exampleland / EX-01" in brief
    assert "Synthetic hackathon scenario data" in brief
    assert "not evidence of absence" not in brief or "absence of a prompt is not evidence" in brief


def test_streamlit_app_starts_and_renders_overview():
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120).run()
    assert not app.exception
    assert any("Executive Overview" in str(element.value) for element in app.title)
    for page in [
        "Healthcare Performance", "Capacity Early Warning", "Sustainability Intelligence",
        "Resource & Procurement Planner", "Action Centre", "Executive Overview",
    ]:
        app.radio[0].set_value(page).run()
        assert not app.exception, f"Streamlit page failed: {page}"
    app.radio[0].set_value("Action Centre").run()
    download_buttons = app.get("download_button")
    assert any("management brief" in str(button.label).lower() for button in download_buttons)
    app.radio[0].set_value("Resource & Procurement Planner").run()
    next(button for button in app.button if button.label == "Calculate scenario").click().run()
    assert not app.exception
    released_metric = next(metric for metric in app.metric if metric.label == "Potential bed-days released")
    assert float(str(released_metric.value).replace(",", "")) > 0
    next(button for button in app.button if button.label == "Calculate inventory scenario").click().run()
    assert not app.exception
    assert any(metric.label == "Stock coverage" for metric in app.metric)

