"""Transparent, reusable derived indicators for the synthetic scenario data."""

from __future__ import annotations

import numpy as np
import pandas as pd


CAPACITY_METRICS = {
    "icu_occupancy_pct": ("icu_strain_score", True),
    "ed_4hr_pct": ("ed_strain_score", False),
    "elective_wait_weeks": ("wait_strain_score", True),
}
CAPACITY_WEIGHTS = {
    "equal": {"icu_strain_score": 1 / 3, "ed_strain_score": 1 / 3, "wait_strain_score": 1 / 3},
    "icu_emphasis": {"icu_strain_score": 0.50, "ed_strain_score": 0.25, "wait_strain_score": 0.25},
    "ed_emphasis": {"icu_strain_score": 0.25, "ed_strain_score": 0.50, "wait_strain_score": 0.25},
    "wait_emphasis": {"icu_strain_score": 0.25, "ed_strain_score": 0.25, "wait_strain_score": 0.50},
}
RECOVERY_CATEGORIES = (
    (100.0, "returned_or_improved"),
    (75.0, "substantial_recovery"),
    (25.0, "partial_recovery"),
    (0.0, "limited_recovery"),
)


def empirical_percentile(values: pd.Series, reference: pd.Series, higher_is_worse: bool = True) -> pd.Series:
    """Return fixed-reference midrank percentiles (0–100), saturating outside range."""
    baseline = pd.to_numeric(reference, errors="coerce").dropna().to_numpy(dtype=float)
    candidates = pd.to_numeric(values, errors="coerce").to_numpy(dtype=float)
    scores = np.full(candidates.shape, np.nan, dtype=float)
    if baseline.size == 0:
        return pd.Series(scores, index=values.index, dtype=float)
    baseline.sort()
    for index, value in enumerate(candidates):
        if np.isnan(value):
            continue
        if value < baseline[0]:
            rank = 0.0
        elif value > baseline[-1]:
            rank = 100.0
        else:
            left = np.searchsorted(baseline, value, side="left")
            right = np.searchsorted(baseline, value, side="right")
            rank = 100.0 * (left + (right - left) / 2) / baseline.size
        scores[index] = rank if higher_is_worse else 100.0 - rank
    return pd.Series(scores, index=values.index, dtype=float)


def add_capacity_strain_index(performance: pd.DataFrame) -> pd.DataFrame:
    """Add a fixed-pre-pandemic equal-weight capacity pressure index.

    The three component distributions are fitted only on pooled 2018 Q1–2020 Q1
    regional-quarter observations. A row with any missing component has no
    composite score; component weights are never silently re-normalized.
    """
    output = performance.copy()
    baseline = output.loc[output["pandemic_phase"].eq("Pre-Pandemic")]
    if baseline.empty:
        raise ValueError("Capacity index requires pre-pandemic reference observations")
    for metric, (score_name, higher_is_worse) in CAPACITY_METRICS.items():
        output[score_name] = empirical_percentile(output[metric], baseline[metric], higher_is_worse)
    score_columns = list(CAPACITY_WEIGHTS["equal"])
    output["capacity_strain_index"] = output[score_columns].mean(axis=1, skipna=False)
    for weight_name, weights in CAPACITY_WEIGHTS.items():
        output[f"capacity_strain_{weight_name}"] = sum(output[column] * weight for column, weight in weights.items())
    output["capacity_strain_method"] = "Fixed pooled pre-pandemic empirical midrank percentiles; equal component weights"
    return output


def calculate_recovery(
    frame: pd.DataFrame,
    group_columns: list[str],
    year_column: str = "year",
    value_column: str = "elective_wait_weeks",
    unstable_denominator_weeks: float = 0.1,
) -> pd.DataFrame:
    """Calculate 2019→2021 deterioration and 2021→2024 elective recovery.

    For shock denominators <=0, recovery percentage is undefined. Positive
    denominators up to 0.1 week are flagged unstable and also left undefined.
    The 0.1-week safeguard is an analytical convention, not a clinical target.
    """
    pivot = frame.pivot_table(index=group_columns, columns=year_column, values=value_column, aggfunc="first")
    for year in (2019, 2021, 2024):
        if year not in pivot.columns:
            pivot[year] = np.nan
    pivot = pivot.reindex(columns=[2019, 2021, 2024])
    result = pivot.reset_index().rename(columns={2019: "wait_2019_weeks", 2021: "wait_2021_weeks", 2024: "wait_2024_weeks"})
    result["initial_deterioration_weeks"] = result["wait_2021_weeks"] - result["wait_2019_weeks"]
    result["recovery_achieved_weeks"] = result["wait_2021_weeks"] - result["wait_2024_weeks"]
    result["remaining_gap_2024_weeks"] = result["wait_2024_weeks"] - result["wait_2019_weeks"]
    shock = result["initial_deterioration_weeks"]
    eligible = shock > unstable_denominator_weeks
    result["recovery_pct"] = np.where(eligible, 100.0 * result["recovery_achieved_weeks"] / shock, np.nan)
    result["recovery_denominator_status"] = np.select(
        [shock.isna(), shock < 0, shock.eq(0), shock.le(unstable_denominator_weeks)],
        ["missing_year", "no_initial_deterioration", "zero_initial_deterioration", "positive_but_small_unstable"],
        default="usable_positive_shock",
    )
    result["recovery_category"] = np.select(
        [
            result["remaining_gap_2024_weeks"].le(0),
            result["recovery_pct"].ge(75),
            result["recovery_pct"].ge(25),
            result["recovery_pct"].ge(0),
            result["recovery_pct"].lt(0),
        ],
        ["returned_or_improved", "substantial_recovery", "partial_recovery", "limited_recovery", "worsened"],
        default="not_classifiable",
    )
    result["strictly_recovered_to_2019"] = result["remaining_gap_2024_weeks"].le(0)
    return result


def add_workforce_strain_index(workforce: pd.DataFrame) -> pd.DataFrame:
    """Add a separate descriptive workforce index, fixed to 2018–2019 surveys."""
    output = workforce.copy()
    baseline = output.loc[output["survey_year"].isin([2018, 2019])]
    dimensions = [
        ("vacancy_rate_pct", "vacancy_strain_score", True),
        ("burnout_index", "burnout_strain_score", True),
        ("doctors_per_1000", "doctor_availability_strain_score", False),
        ("nurses_per_1000", "nurse_availability_strain_score", False),
    ]
    for metric, score_name, higher_is_worse in dimensions:
        output[score_name] = empirical_percentile(output[metric], baseline[metric], higher_is_worse)
    scores = [score_name for _, score_name, _ in dimensions]
    output["workforce_strain_index"] = output[scores].mean(axis=1, skipna=False)
    output["workforce_strain_method"] = "Separate descriptive index; equal fixed 2018–2019 empirical-percentile scores for vacancy, burnout, doctor and nurse availability"
    return output
