"""Focused checks for Stage 3 aggregation and analytical conventions."""

import numpy as np
import pandas as pd

from src.analytics import build_analysis, export_analysis
from src.data_loader import load_raw_tables
from src.feature_engineering import add_capacity_strain_index, calculate_recovery, empirical_percentile


def test_fixed_reference_percentile_handles_ties_and_direction():
    reference = pd.Series([1.0, 2.0, 2.0, 4.0])
    values = pd.Series([2.0, 0.0, 5.0])
    assert empirical_percentile(values, reference).tolist() == [50.0, 0.0, 100.0]
    assert empirical_percentile(values, reference, higher_is_worse=False).tolist() == [50.0, 100.0, 0.0]


def test_recovery_preserves_unusual_and_unstable_denominators():
    data = pd.DataFrame({
        "region": ["negative", "tiny", "usable", "over"],
        "year": [2019, 2019, 2019, 2019], "elective_wait_weeks": [10.0, 10.0, 10.0, 10.0],
    })
    data = pd.concat([data, pd.DataFrame({
        "region": ["negative", "tiny", "usable", "over"],
        "year": [2021] * 4, "elective_wait_weeks": [9.0, 10.05, 20.0, 20.0],
    }), pd.DataFrame({
        "region": ["negative", "tiny", "usable", "over"],
        "year": [2024] * 4, "elective_wait_weeks": [8.0, 9.0, 12.0, 5.0],
    })], ignore_index=True)
    result = calculate_recovery(data, ["region"]).set_index("region")
    assert result.loc["negative", "recovery_denominator_status"] == "no_initial_deterioration"
    assert np.isnan(result.loc["negative", "recovery_pct"])
    assert result.loc["tiny", "recovery_denominator_status"] == "positive_but_small_unstable"
    assert np.isnan(result.loc["tiny", "recovery_pct"])
    assert result.loc["usable", "recovery_pct"] == 80.0
    assert result.loc["over", "recovery_pct"] == 150.0


def test_capacity_index_uses_pre_pandemic_and_requires_all_components():
    frame = pd.DataFrame({
        "pandemic_phase": ["Pre-Pandemic"] * 3 + ["Acute Pandemic"],
        "icu_occupancy_pct": [40, 50, 60, 55], "ed_4hr_pct": [80, 70, 60, 65],
        "elective_wait_weeks": [5, 10, 15, 12],
    })
    scored = add_capacity_strain_index(frame)
    assert np.isclose(scored.loc[3, "capacity_strain_index"], 200 / 3)
    frame.loc[3, "ed_4hr_pct"] = np.nan
    assert np.isnan(add_capacity_strain_index(frame).loc[3, "capacity_strain_index"])


def test_full_analysis_preserves_grains_exports_calculated_values_and_separates_sources(tmp_path):
    raw = load_raw_tables("data/raw")
    result = build_analysis(raw)
    assert len(result["country_quarter"]) == 32 * 28
    assert len(result["region_year_join"]) == len(raw["workforce"]) == 1484
    assert len(result["capacity_index"]) == len(raw["performance"]) == 5936
    assert result["jmp_country_indicators"]["data_class"].eq("Real-world JMP country reference; not synthetic regions").all()
    assert not result["jmp_country_indicators"]["coverage_is_waste_quantity"].any()
    assert result["outlier_audit"]["outliers_removed"].eq(False).all()
    assert len(result["staffing_correlations"]) == 5
    assert len(result["jmp_country_indicator_coverage"]) == 32 * result["jmp_country_indicators"]["indicator"].nunique()
    assert result["jmp_country_indicator_coverage"]["has_estimate"].eq(False).any()
    assert len(result["jmp_raw_extract_coverage"].query("has_any_raw_extract_record == False")) == 4
    assert len(result["capacity_country_phase"].query("pandemic_phase == 'Acute Pandemic'")) == 32
    assert result["capacity_country_phase"].query("pandemic_phase == 'Acute Pandemic'").equals(
        result["capacity_country_phase"].query("pandemic_phase == 'Acute Pandemic'").sort_values("capacity_strain_index", ascending=False)
    )
    summary = export_analysis(result, tmp_path / "processed", tmp_path / "reports")
    saved = pd.read_csv(tmp_path / "processed" / "country_quarter.csv")
    pd.testing.assert_frame_equal(saved, result["country_quarter"], check_dtype=False, check_exact=False, atol=1e-10)
    assert summary["finding_count"] == 15
    assert summary["source_fact_grain"] == {"performance_rows": 5936, "workforce_rows": 1484, "region_year_rows": 1484}


def test_notebook_has_narrative_and_executable_cells(monkeypatch):
    import ast
    import json
    from pathlib import Path
    from plotly.basedatatypes import BaseFigure

    notebook = json.loads(Path("notebooks/healthcare_analysis.ipynb").read_text(encoding="utf-8"))
    assert any(cell["cell_type"] == "markdown" for cell in notebook["cells"])
    assert any(cell["cell_type"] == "code" for cell in notebook["cells"])
    assert any("Synthetic hackathon scenario data" in "".join(cell["source"]) for cell in notebook["cells"])
    monkeypatch.setattr(BaseFigure, "show", lambda self, *args, **kwargs: None)
    namespace = {"display": lambda value: None}
    for cell in notebook["cells"]:
        if cell["cell_type"] == "code":
            source = "".join(cell["source"])
            ast.parse(source)
            exec(compile(source, "healthcare_analysis.ipynb", "exec"), namespace)

