"""Validated, transparent facility-input calculators; outputs are scenarios only."""

from __future__ import annotations

import math
from typing import Any

import numpy as np


def _nonnegative(name: str, value: float) -> float:
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{name} must be a finite non-negative number")
    return number


def calculate_capacity_scenario(
    annual_admissions: float,
    current_los_days: float,
    proposed_los_days: float,
    water_litres_per_bed_day: float = 0.0,
    electricity_kwh_per_bed_day: float = 0.0,
    waste_kg_per_bed_day: float = 0.0,
    variable_cost_per_bed_day: float = 0.0,
) -> dict[str, float]:
    """Compute fixed-admissions and capacity-redeployment scenarios separately."""
    admissions = _nonnegative("annual_admissions", annual_admissions)
    current_los = float(current_los_days)
    proposed_los = float(proposed_los_days)
    if not math.isfinite(current_los) or current_los <= 0:
        raise ValueError("current_los_days must be finite and greater than zero")
    if not math.isfinite(proposed_los) or proposed_los <= 0 or proposed_los > current_los:
        raise ValueError("proposed_los_days must be greater than zero and no greater than current LOS")
    water = _nonnegative("water_litres_per_bed_day", water_litres_per_bed_day)
    electricity = _nonnegative("electricity_kwh_per_bed_day", electricity_kwh_per_bed_day)
    waste = _nonnegative("waste_kg_per_bed_day", waste_kg_per_bed_day)
    cost = _nonnegative("variable_cost_per_bed_day", variable_cost_per_bed_day)
    baseline = admissions * current_los
    proposed = admissions * proposed_los
    released = baseline - proposed
    return {
        "annual_admissions_scenario": admissions,
        "current_los_days": current_los,
        "proposed_los_days": proposed_los,
        "baseline_occupied_bed_days": baseline,
        "proposed_occupied_bed_days_fixed_admissions": proposed,
        "bed_days_released": released,
        "equivalent_full_year_beds": released / 365,
        "theoretical_additional_episodes": math.floor(released / proposed_los),
        "potential_water_avoided_litres_fixed_admissions": released * water,
        "potential_electricity_avoided_kwh_fixed_admissions": released * electricity,
        "potential_waste_avoided_kg_fixed_admissions": released * waste,
        "potential_variable_cost_avoided_fixed_admissions": released * cost,
        "resource_factors_user_entered": any([water, electricity, waste, cost]),
        "scenario_notice": "Hypothetical facility-input scenario; not an observed saving or discharge recommendation.",
    }


def calculate_inventory_scenario(
    item_name: str,
    usable_stock: float,
    daily_consumption: float,
    lead_time_days: float,
    safety_stock: float,
    unit_cost: float,
    expiring_quantity: float = 0.0,
    days_until_expiry: float = 0.0,
    earlier_expiring_units: float = 0.0,
) -> dict[str, Any]:
    """Apply a constant-demand reorder rule and explicit FEFO expiry assumption."""
    item = str(item_name).strip()
    if not item:
        raise ValueError("item_name is required")
    stock = _nonnegative("usable_stock", usable_stock)
    demand = _nonnegative("daily_consumption", daily_consumption)
    lead = _nonnegative("lead_time_days", lead_time_days)
    buffer = _nonnegative("safety_stock", safety_stock)
    cost = _nonnegative("unit_cost", unit_cost)
    expiry_quantity = _nonnegative("expiring_quantity", expiring_quantity)
    expiry_days = _nonnegative("days_until_expiry", days_until_expiry)
    earlier = _nonnegative("earlier_expiring_units", earlier_expiring_units)
    if expiry_quantity + earlier > stock:
        raise ValueError("Expiring and earlier-expiring quantities cannot exceed usable stock")

    lead_demand = demand * lead
    reorder_point = lead_demand + buffer
    projected_at_lead = stock - lead_demand
    gap = max(0.0, reorder_point - stock)
    if demand == 0:
        coverage: float | None = None
        stockout_status = "No demand entered; coverage is not applicable"
    else:
        coverage = stock / demand
        if stock < lead_demand:
            stockout_status = "Potential stockout before replenishment; investigate urgently"
        elif stock == lead_demand:
            stockout_status = "Zero projected buffer at replenishment; review urgently"
        elif stock <= reorder_point:
            stockout_status = "Reorder review indicated by the configured threshold"
        else:
            stockout_status = "No reorder trigger under this simple rule"

    expiring_lot_consumption = min(expiry_quantity, max(0.0, demand * expiry_days - earlier))
    at_risk = max(0.0, expiry_quantity - expiring_lot_consumption)
    return {
        "item_name": item,
        "usable_stock_units": stock,
        "daily_consumption_units": demand,
        "coverage_days": coverage,
        "lead_time_demand_units": lead_demand,
        "reorder_point_units": reorder_point,
        "projected_stock_before_delivery_units": projected_at_lead,
        "reorder_point_gap_units": gap,
        "illustrative_gap_cost": gap * cost,
        "reorder_review": stock <= reorder_point,
        "stockout_status": stockout_status,
        "expiring_lot_consumption_before_expiry_units": expiring_lot_consumption,
        "potential_expiry_exposure_units": at_risk,
        "potential_expiry_exposure_cost": at_risk * cost,
        "expiry_assumption": "Constant demand, FEFO rotation; entered earlier-expiring units are consumed before this lot; no replenishment assumed in the expiry window.",
        "inventory_assumption": "Constant average demand and lead time; usable stock only; no outstanding orders, backorders, uncertainty, pack sizes or clinical criticality.",
        "scenario_notice": "Hypothetical facility-input scenario; stock gap is not an optimized order quantity or a measured stockout.",
    }

