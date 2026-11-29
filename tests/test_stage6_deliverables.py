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


def test_generated_report_uses_corrected_recovery_statement():
    report = (ROOT / "reports" / "analytical_report.md").read_text(encoding="utf-8")
    assert "None of the 32 simulated countries returned to or below their 2019 elective waiting-time baseline by 2024." in report
    assert "had not strictly returned" not in report


def test_capacity_example_uses_existing_calculator_with_no_resource_factors():
    result = load_stage6_evidence()["capacity_example"]
    assert result["baseline_occupied_bed_days"] == 2500
    assert result["proposed_occupied_bed_days_fixed_admissions"] == 2250
    assert result["bed_days_released"] == 250
    assert result["resource_factors_user_entered"] is False
    assert result["potential_water_avoided_litres_fixed_admissions"] == 0


def test_similarity_count_uses_documented_distance_from_equal_country_mean():
    evidence = load_stage6_evidence()
    assert evidence["similar_wait_countries"] == 5
    report = (ROOT / "reports" / "analytical_report.md").read_text(encoding="utf-8")
    assert "5/32 countries" in report
    assert "Stage 3 finding of 0/32" in report
    assert "absolute difference" in report


def test_alternative_resource_avoidance_is_calculated_by_existing_function():
    result = load_stage6_evidence()["capacity_avoidance_example"]
    assert result["bed_days_released"] == 250
    assert result["potential_water_avoided_litres_fixed_admissions"] == 25_000
    assert result["potential_waste_avoided_kg_fixed_admissions"] == 75
    assert result["resource_factors_user_entered"] is True


def test_capacity_strain_phase_summary_weights_countries_equally():
    import pandas as pd

    evidence = load_stage6_evidence()
    country_phase = pd.read_csv(ROOT / "data" / "processed" / "capacity_country_phase.csv")
    expected = country_phase.groupby("pandemic_phase")["capacity_strain_index"].mean()
    assert evidence["capacity_phase"].equals(expected.reindex(evidence["capacity_phase"].index))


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
    deck = Presentation(presentation / "CapaciSus_AI_pitch_deck.pptx")
    assert len(deck.slides) == 8
    assert all(slide.notes_slide.notes_text_frame.text.strip() for slide in deck.slides)
    slide4 = " ".join(shape.text for shape in deck.slides[3].shapes if shape.has_text_frame)
    assert "SCREENSHOT INSERTION REQUIRED" not in slide4
    assert "Executive Overview" in slide4
    slide5 = " ".join(shape.text for shape in deck.slides[4].shapes if shape.has_text_frame)
    assert "8.043%" in slide5
    assert "1.094" in slide5 and "1.006" in slide5
    slide6 = " ".join(shape.text for shape in deck.slides[5].shapes if shape.has_text_frame)
    assert "500 admissions" in slide6 and "5.0" in slide6 and "4.5" in slide6
    assert "250 released bed-days" in slide6 and "55 theoretical additional episodes" in slide6
    assert "25,000 litres of water" in slide6 and "75 kg of waste" in slide6
    slide1 = " ".join(shape.text for shape in deck.slides[0].shapes if shape.has_text_frame)
    assert "CapaciSus AI" in slide1 and "Deliver more care." in slide1
    slide7 = " ".join(shape.text for shape in deck.slides[6].shapes if shape.has_text_frame)
    assert "ACTION CENTRE" in slide7
    picture_count = sum(1 for slide in deck.slides for shape in slide.shapes if shape.shape_type == 13)
    assert picture_count >= 2
    assert any(shape.shape_type == 13 for shape in deck.slides[3].shapes)
    assert any(shape.shape_type == 13 for shape in deck.slides[6].shapes)
    deck_pdf = presentation / "CapaciSus_AI_pitch_deck.pdf"
    assert deck_pdf.exists()
    assert deck_pdf.stat().st_size < 5 * 1024 * 1024


    for filename in [
        "presentation_script.md",
        "demo_walkthrough.md",
        "judge_questions.md",
        "submission_checklist.md",
    ]:
        assert (presentation / filename).is_file()
    walkthrough = (presentation / "demo_walkthrough.md").read_text(encoding="utf-8")
    assert "projected stock before delivery **−5**" in walkthrough
    assert "Potential expiry exposure **10 units / $20**" in walkthrough
    assert "Tick **Provide water factor**" in walkthrough
    assert "Download Management Brief (PDF)" in walkthrough


def test_generated_deliverables_use_capacisus_branding():
    report = (ROOT / "reports" / "analytical_report.md").read_text(encoding="utf-8")
    script = (ROOT / "presentations" / "presentation_script.md").read_text(encoding="utf-8")
    assert report.startswith("# CapaciSus AI")
    assert "CapaciSus AI" in script
    assert "CareOptima" not in report
    assert "CareOptima" not in script
