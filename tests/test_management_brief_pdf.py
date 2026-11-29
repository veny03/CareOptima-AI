"""Regression coverage for the in-memory Action Centre management brief PDF."""

from datetime import date
import re

import pandas as pd

from src.app_data import load_app_data
from src.management_brief_pdf import build_management_brief_pdf, management_brief_filename
from src.recommendations import derive_operational_thresholds, generate_recommendations
from src.scenarios import calculate_capacity_scenario, calculate_inventory_scenario


ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]


def _region_context():
    data = load_app_data(ROOT)
    latest = data["performance"].loc[data["performance"].date_id.eq(data["performance"].date_id.max())]
    region = latest.sort_values("capacity_strain_index", ascending=False).iloc[0]
    workforce = data["workforce"].loc[data["workforce"].system_id.eq(region.system_id)].sort_values("survey_year").iloc[-1]
    forecast = data["processed"]["next_quarter_forecasts"]
    forecast = forecast.loc[forecast.system_id.eq(region.system_id)]
    forecast_row = forecast.iloc[0] if not forecast.empty else None
    thresholds = derive_operational_thresholds(data["performance"], data["workforce"])
    recommendations = generate_recommendations(region, thresholds, workforce, pd.Series(forecast_row) if forecast_row is not None else None)
    return data, region, forecast_row, recommendations


def _assert_valid_pdf(pdf: bytes, minimum_pages: int = 1):
    assert pdf.startswith(b"%PDF-")
    assert pdf.rstrip().endswith(b"%%EOF")
    assert len(re.findall(rb"/Type\s*/Page\b", pdf)) >= minimum_pages


def test_management_brief_pdf_default_region_and_filename():
    _, region, forecast, recommendations = _region_context()
    pdf = build_management_brief_pdf(region, recommendations, pd.Series(forecast) if forecast is not None else None)
    _assert_valid_pdf(pdf)
    assert management_brief_filename(region.system_code, date(2026, 11, 29)).endswith("_2026-11-29.pdf")
    assert str(region.system_code) in management_brief_filename(region.system_code, date(2026, 11, 29))


def test_management_brief_pdf_manual_region_without_scenarios_and_missing_optional_data():
    data = load_app_data(ROOT)
    region = data["performance"].loc[data["performance"].system_code.eq("FRA-R01")].sort_values("date_id").iloc[-1]
    pdf = build_management_brief_pdf(region, [], sustainability_estimates=None)
    _assert_valid_pdf(pdf)


def test_management_brief_pdf_includes_capacity_and_inventory_scenarios_and_breaks_pages():
    _, region, _, recommendations = _region_context()
    capacity = calculate_capacity_scenario(500, 5, 4.5, water_litres_per_bed_day=100, waste_kg_per_bed_day=0.3)
    inventory = calculate_inventory_scenario("gauze", 45, 10, 5, 20, 2, 20, 1, 0)
    repeated = (recommendations * 3)[:15]
    pdf = build_management_brief_pdf(region, repeated, capacity_scenario=capacity, inventory_scenario=inventory)
    _assert_valid_pdf(pdf, minimum_pages=2)


def test_management_brief_pdf_does_not_attach_scenario_to_another_region():
    data = load_app_data(ROOT)
    regions = data["performance"].loc[data["performance"].date_id.eq(data["performance"].date_id.max())].sort_values("system_code")
    first, second = regions.iloc[0], regions.iloc[1]
    capacity = calculate_capacity_scenario(500, 5, 4.5)
    first_pdf = build_management_brief_pdf(first, [], capacity_scenario=capacity)
    second_pdf = build_management_brief_pdf(second, [], capacity_scenario=None)
    assert first_pdf != second_pdf
    _assert_valid_pdf(second_pdf)
