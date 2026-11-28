"""Stage 6 document provenance and scenario regression checks."""

from pathlib import Path

from pptx import Presentation

from scripts.build_stage6_deliverables import ROOT, load_stage6_evidence


def test_report_headlines_match_verified_outputs():
    evidence = load_stage6_evidence()
    assert round(evidence["icu_delta_pp"], 3) == 10.152
    assert round(evidence["wait_change_weeks"], 3) == 8.277
    assert evidence["strict_recovered"] == 0
    assert evidence["country_count"] == 32
    assert evidence["selected_model"] == "Random Forest"
    assert round(evidence["model_test_improvement_pct"], 3) == 8.043


def test_capacity_example_uses_existing_calculator_with_no_resource_factors():
    result = load_stage6_evidence()["capacity_example"]
    assert result["baseline_occupied_bed_days"] == 2500
    assert result["proposed_occupied_bed_days_fixed_admissions"] == 2250
    assert result["bed_days_released"] == 250
    assert result["resource_factors_user_entered"] is False
    assert result["potential_water_avoided_litres_fixed_admissions"] == 0


def test_inventory_illustrations_compute_low_and_high_review_cases():
    evidence = load_stage6_evidence()
    low, high = evidence["inventory_low"], evidence["inventory_high"]
    assert low["coverage_days"] == 14
    assert low["reorder_review"] is False
    assert high["coverage_days"] == 4.5
    assert high["projected_stock_before_delivery_units"] == -5
    assert high["reorder_point_gap_units"] == 25
    assert high["potential_expiry_exposure_units"] == 10
    assert "Potential stockout" in high["stockout_status"]


def test_external_missing_coverage_is_not_zero_filled():
    evidence = load_stage6_evidence()
    coverage = evidence["external_audit"]["domain_coverage"]
    assert coverage["Water"]["countries_with_basic_service_estimate"] == 14
    assert coverage["Health care waste"]["countries_with_basic_service_estimate"] == 12
    assert evidence["external_audit"]["raw_literal_insufficient_data_rows"] == 3640


def test_generated_stage6_deliverables_exist_and_deck_has_eight_slides():
    reports = ROOT / "reports"
    presentation = ROOT / "presentations"
    assert (reports / "analytical_report.pdf").read_bytes().startswith(b"%PDF")
    assert (reports / "analytical_report.md").stat().st_size > 5000
    deck = Presentation(presentation / "CareOptima_AI_pitch_deck.pptx")
    assert len(deck.slides) == 8
    for filename in [
        "presentation_script.md",
        "demo_walkthrough.md",
        "judge_questions.md",
        "submission_checklist.md",
    ]:
        assert (presentation / filename).is_file()
