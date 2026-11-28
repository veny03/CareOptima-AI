"""Leakage-aware one-quarter-ahead elective wait forecasting for synthetic data."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.data_loader import load_raw_tables


SYNTHETIC_NOTICE = "Synthetic hackathon scenario data — not actual country performance"
NUMERIC_FEATURES = [
    "elective_wait_weeks", "wait_lag_1", "wait_lag_2", "wait_change_1q",
    "wait_mean_4q", "icu_occupancy_pct", "ed_4hr_pct", "beds_per_1000",
    "readmission_30d_pct", "avg_length_of_stay_days", "health_spend_per_capita_usd",
    "respiratory_illness_pct", "cardiovascular_prevalence_pct",
    "diabetes_prevalence_pct", "cancer_incidence_per_100k", "doctors_per_1000",
    "nurses_per_1000", "vacancy_rate_pct", "burnout_index",
    "international_recruit_pct",
]
CATEGORICAL_FEATURES = ["income_group"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
RIDGE_ALPHAS = (0.1, 1.0, 10.0, 100.0)
SEED = 42


def build_forecast_frame(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Build one origin row per system-quarter, with only strictly prior Q4 staff data."""
    perf = tables["performance"].merge(
        tables["date"][["date_id", "year", "quarter", "year_quarter"]],
        on="date_id", how="left", validate="many_to_one",
    ).merge(
        tables["health_system"][["system_id", "system_code", "system_name", "country_id"]],
        on="system_id", how="left", validate="many_to_one", suffixes=("", "_system"),
    ).merge(
        tables["country"][["country_id", "country_name", "iso3", "income_group"]],
        on="country_id", how="left", validate="many_to_one",
    )
    perf = perf.sort_values(["system_id", "date_id"]).reset_index(drop=True)
    groups = perf.groupby("system_id", sort=False)
    perf["target_wait_weeks"] = groups["elective_wait_weeks"].shift(-1)
    perf["target_date_id"] = groups["date_id"].shift(-1)
    perf["target_year"] = groups["year"].shift(-1)
    perf["target_quarter"] = groups["quarter"].shift(-1)
    # Histories use current and prior origin-time observations only.
    perf["wait_lag_1"] = groups["elective_wait_weeks"].shift(1)
    perf["wait_lag_2"] = groups["elective_wait_weeks"].shift(2)
    perf["wait_change_1q"] = perf["elective_wait_weeks"] - perf["wait_lag_1"]
    perf["wait_mean_4q"] = groups["elective_wait_weeks"].transform(
        lambda values: values.rolling(4, min_periods=1).mean()
    )

    if perf["target_date_id"].notna().any():
        gaps = perf.loc[perf["target_date_id"].notna(), "target_date_id"].to_numpy() - perf.loc[
            perf["target_date_id"].notna(), "date_id"
        ].to_numpy()
        if not np.all(gaps == 1):
            raise ValueError("Non-consecutive quarter encountered while aligning one-step target")

    staff = tables["workforce"].rename(columns={"date_id": "staff_date_id"})
    origins = perf[["perf_id", "system_id", "date_id"]]
    prior_staff = origins.merge(staff, on="system_id", how="left", validate="many_to_many")
    prior_staff = prior_staff.loc[prior_staff["staff_date_id"] < prior_staff["date_id"]]
    prior_staff = prior_staff.sort_values(["perf_id", "staff_date_id"]).drop_duplicates("perf_id", keep="last")
    workforce_columns = [
        "perf_id", "staff_date_id", "survey_year", "doctors_per_1000", "nurses_per_1000",
        "vacancy_rate_pct", "burnout_index", "international_recruit_pct",
    ]
    perf = perf.merge(prior_staff[workforce_columns], on="perf_id", how="left", validate="one_to_one")
    perf["origin_quarter"] = perf["year_quarter"]
    perf["target_quarter_label"] = np.where(
        perf["target_date_id"].notna(),
        perf["target_year"].astype("Int64").astype(str) + " Q" + perf["target_quarter"].astype("Int64").astype(str),
        None,
    )
    return perf


def chronological_splits(frame: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Split by target year, with no random row assignment."""
    labeled = frame.loc[frame["target_wait_weeks"].notna()].copy()
    splits = {
        "train": labeled.loc[labeled["target_year"].le(2022)].copy(),
        "validation": labeled.loc[labeled["target_year"].eq(2023)].copy(),
        "test": labeled.loc[labeled["target_year"].eq(2024)].copy(),
    }
    if any(part.empty for part in splits.values()):
        raise ValueError("Expected non-empty train (<=2022), validation (2023), and test (2024) splits")
    for name, part in splits.items():
        if not (part["date_id"] < part["target_date_id"]).all():
            raise AssertionError(f"{name} contains an origin at or after its target")
        if not ((part["target_date_id"] - part["date_id"]) == 1).all():
            raise AssertionError(f"{name} contains a non-consecutive one-quarter target")
    if set(splits["train"].target_date_id).intersection(splits["validation"].target_date_id):
        raise AssertionError("Train and validation target dates overlap")
    if set(splits["validation"].target_date_id).intersection(splits["test"].target_date_id):
        raise AssertionError("Validation and test target dates overlap")
    return splits


def classify_wait_risk(current: float, predicted: float, pressure_threshold: float, deterioration_threshold: float = 1.0) -> str:
    """Transparent relative watch labels; thresholds are not clinical standards."""
    pressure = max(current, predicted) >= pressure_threshold
    deterioration = predicted - current >= deterioration_threshold
    if pressure and deterioration:
        return "High combined pressure and deterioration"
    if pressure:
        return "Elevated persistent pressure"
    if deterioration:
        return "Deteriorating"
    return "Lower relative risk"


def _preprocessor(scale_numeric: bool) -> ColumnTransformer:
    numeric_steps: list[tuple[str, Any]] = [("impute", SimpleImputer(strategy="median"))]
    if scale_numeric:
        numeric_steps.append(("scale", StandardScaler()))
    categorical = Pipeline([
        ("impute", SimpleImputer(strategy="most_frequent")),
        ("encode", OneHotEncoder(handle_unknown="ignore")),
    ])
    return ColumnTransformer([
        ("numeric", Pipeline(numeric_steps), NUMERIC_FEATURES),
        ("categorical", categorical, CATEGORICAL_FEATURES),
    ])


def _make_ridge(alpha: float) -> Pipeline:
    return Pipeline([("preprocess", _preprocessor(True)), ("model", Ridge(alpha=alpha))])


def _make_forest() -> Pipeline:
    return Pipeline([
        ("preprocess", _preprocessor(False)),
        ("model", RandomForestRegressor(
            n_estimators=250, max_depth=8, min_samples_leaf=4,
            random_state=SEED, n_jobs=-1,
        )),
    ])


def _predict(model: Any, name: str, frame: pd.DataFrame) -> tuple[np.ndarray, int]:
    raw = frame["elective_wait_weeks"].to_numpy(dtype=float) if name == "Persistence" else model.predict(frame[FEATURES])
    clipped = np.maximum(raw, 0.0)
    return clipped, int(np.sum(raw < 0))


def _metrics(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float | int]:
    return {
        "n": int(len(actual)),
        "mae_weeks": float(mean_absolute_error(actual, predicted)),
        "rmse_weeks": float(np.sqrt(mean_squared_error(actual, predicted))),
        "r2": float(r2_score(actual, predicted)),
        "mean_error_actual_minus_predicted_weeks": float(np.mean(actual - predicted)),
    }


def _model_table(frame: pd.DataFrame, predictions: dict[str, np.ndarray], split: str) -> pd.DataFrame:
    columns = ["system_id", "system_code", "country_name", "iso3", "income_group", "origin_quarter", "target_quarter_label", "elective_wait_weeks", "target_wait_weeks"]
    result = frame[columns].copy().rename(columns={"elective_wait_weeks": "current_wait_weeks", "target_wait_weeks": "actual_wait_weeks"})
    result.insert(0, "split", split)
    for name, values in predictions.items():
        result[f"{name.lower().replace(' ', '_')}_predicted_weeks"] = values
    return result


def _grouped_test_errors(predictions: pd.DataFrame, model_column: str) -> dict[str, list[dict[str, Any]]]:
    data = predictions.copy()
    data["absolute_error_weeks"] = (data["actual_wait_weeks"] - data[model_column]).abs()
    data["actual_wait_band"] = pd.cut(data["actual_wait_weeks"], [-np.inf, 10, 20, np.inf], labels=["<10 weeks", "10–<20 weeks", "20+ weeks"])
    result: dict[str, list[dict[str, Any]]] = {}
    for dim in ["country_name", "income_group", "actual_wait_band"]:
        result[dim] = data.groupby(dim, observed=True).agg(
            n=("absolute_error_weeks", "size"), mae_weeks=("absolute_error_weeks", "mean")
        ).reset_index().to_dict("records")
    return result


def run_forecasting(raw_dir: str | Path, output_dir: str | Path, reports_dir: str | Path, model_dir: str | Path) -> dict[str, Any]:
    """Fit, compare, report and persist the one-step regional wait forecast."""
    tables = load_raw_tables(raw_dir)
    frame = build_forecast_frame(tables)
    splits = chronological_splits(frame)
    train, valid, test = splits["train"], splits["validation"], splits["test"]
    validation_metrics: dict[str, Any] = {}
    validation_predictions: dict[str, np.ndarray] = {"Persistence": _predict(None, "Persistence", valid)[0]}
    validation_predictions["Random Forest"] = np.array([])

    ridge_candidates: list[tuple[float, Pipeline, float]] = []
    for alpha in RIDGE_ALPHAS:
        candidate = _make_ridge(alpha)
        candidate.fit(train[FEATURES], train["target_wait_weeks"])
        pred, _ = _predict(candidate, "Ridge", valid)
        ridge_candidates.append((alpha, candidate, mean_absolute_error(valid["target_wait_weeks"], pred)))
    best_alpha, ridge_train_model, _ = min(ridge_candidates, key=lambda item: (item[2], item[0]))
    validation_models: dict[str, Any] = {"Ridge": ridge_train_model, "Random Forest": _make_forest()}
    validation_models["Random Forest"].fit(train[FEATURES], train["target_wait_weeks"])
    validation_predictions = {"Persistence": validation_predictions["Persistence"]}
    negative_counts: dict[str, dict[str, int]] = {"validation": {"Persistence": 0}}
    for name, model in validation_models.items():
        pred, nnegative = _predict(model, name, valid)
        validation_predictions[name] = pred
        negative_counts["validation"][name] = nnegative
    actual_valid = valid["target_wait_weeks"].to_numpy(float)
    for name, pred in validation_predictions.items():
        validation_metrics[name] = _metrics(actual_valid, pred)
    # Select only from validation MAE; Persistence wins exact ties.
    selected_name = min(validation_metrics, key=lambda name: (validation_metrics[name]["mae_weeks"], name != "Persistence"))
    if selected_name != "Persistence" and validation_metrics[selected_name]["mae_weeks"] >= validation_metrics["Persistence"]["mae_weeks"]:
        selected_name = "Persistence"

    trainval = pd.concat([train, valid], ignore_index=True)
    test_models: dict[str, Any] = {"Ridge": _make_ridge(best_alpha), "Random Forest": _make_forest()}
    for name, model in test_models.items():
        model.fit(trainval[FEATURES], trainval["target_wait_weeks"])
    test_predictions = {"Persistence": _predict(None, "Persistence", test)[0]}
    negative_counts["test"] = {"Persistence": 0}
    for name, model in test_models.items():
        pred, nnegative = _predict(model, name, test)
        test_predictions[name] = pred
        negative_counts["test"][name] = nnegative
    test_metrics = {name: _metrics(test["target_wait_weeks"].to_numpy(float), pred) for name, pred in test_predictions.items()}

    # Training metrics are descriptive fit metrics, not generalization estimates.
    selected_train_model = _make_ridge(best_alpha) if selected_name == "Ridge" else None
    if selected_name == "Ridge":
        selected_train_model.fit(train[FEATURES], train["target_wait_weeks"])
        train_pred, train_negative = _predict(selected_train_model, "Ridge", train)
    elif selected_name == "Random Forest":
        selected_train_model = _make_forest().fit(train[FEATURES], train["target_wait_weeks"])
        train_pred, train_negative = _predict(selected_train_model, "Random Forest", train)
    else:
        train_pred, train_negative = _predict(None, "Persistence", train)
    training_metrics = _metrics(train["target_wait_weeks"].to_numpy(float), train_pred)
    negative_counts["train"] = {selected_name: train_negative}

    # Final artifact is a fresh refit on all labeled history, after test evaluation.
    if selected_name == "Persistence":
        final_model = None
    else:
        final_model = _make_ridge(best_alpha) if selected_name == "Ridge" else _make_forest()
        final_model.fit(frame.loc[frame.target_wait_weeks.notna(), FEATURES], frame.loc[frame.target_wait_weeks.notna(), "target_wait_weeks"])
    latest = frame.loc[frame["date_id"].eq(frame["date_id"].max())].copy()
    latest_predictions, latest_negative = _predict(final_model, selected_name, latest)
    pressure_threshold = float(train["target_wait_weeks"].quantile(.75))
    residuals = valid["target_wait_weeks"].to_numpy(float) - validation_predictions[selected_name]
    residual_bounds = [float(np.quantile(residuals, .1)), float(np.quantile(residuals, .9))]
    forecasts = latest[["system_id", "system_code", "country_name", "iso3", "income_group", "origin_quarter", "elective_wait_weeks", "staff_date_id", "survey_year"]].copy()
    forecasts = forecasts.rename(columns={"elective_wait_weeks": "current_wait_weeks", "origin_quarter": "forecast_origin"})
    forecasts["target_quarter"] = "2025 Q1"
    forecasts["predicted_wait_weeks"] = latest_predictions
    forecasts["expected_change_weeks"] = forecasts["predicted_wait_weeks"] - forecasts["current_wait_weeks"]
    forecasts["validation_residual_p10_heuristic_weeks"] = np.maximum(0.0, forecasts["predicted_wait_weeks"] + residual_bounds[0])
    forecasts["validation_residual_p90_heuristic_weeks"] = np.maximum(0.0, forecasts["predicted_wait_weeks"] + residual_bounds[1])
    forecasts["risk_label"] = forecasts.apply(lambda row: classify_wait_risk(row.current_wait_weeks, row.predicted_wait_weeks, pressure_threshold), axis=1)
    forecasts["risk_pressure_threshold_weeks"] = pressure_threshold
    forecasts["synthetic_data_notice"] = SYNTHETIC_NOTICE
    forecasts["forecast_note"] = "Scenario forecast only; 2025 Q1 actuals are not present in the supplied data."

    all_predictions = pd.concat([
        _model_table(train, {selected_name: train_pred}, "train"),
        _model_table(valid, validation_predictions, "validation"),
        _model_table(test, test_predictions, "test"),
    ], ignore_index=True)
    # Selected prediction column is consistently named for downstream use.
    chosen_column_name = f"{selected_name.lower().replace(' ', '_')}_predicted_weeks"
    all_predictions["selected_model"] = selected_name
    all_predictions["selected_predicted_weeks"] = all_predictions[chosen_column_name]
    all_predictions["residual_actual_minus_predicted_weeks"] = all_predictions["actual_wait_weeks"] - all_predictions["selected_predicted_weeks"]
    test_output = _model_table(test, test_predictions, "test")
    test_output["selected_model"] = selected_name
    test_output["selected_predicted_weeks"] = test_predictions[selected_name]
    test_output["residual_actual_minus_predicted_weeks"] = test_output["actual_wait_weeks"] - test_output["selected_predicted_weeks"]
    error_slices = _grouped_test_errors(test_output, "selected_predicted_weeks")

    output_path, report_path, model_path = Path(output_dir), Path(reports_dir), Path(model_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    report_path.mkdir(parents=True, exist_ok=True)
    model_path.mkdir(parents=True, exist_ok=True)
    all_predictions.to_csv(output_path / "model_predictions.csv", index=False)
    forecasts.to_csv(output_path / "next_quarter_forecasts.csv", index=False)
    model_bundle = {
        "model_name": selected_name, "estimator": final_model, "numeric_features": NUMERIC_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES, "selected_ridge_alpha": best_alpha,
        "risk_pressure_threshold_weeks": pressure_threshold, "deterioration_threshold_weeks": 1.0,
        "validation_residual_10_90_weeks_heuristic": residual_bounds,
        "training_cutoff_target_year": 2024, "synthetic_data_notice": SYNTHETIC_NOTICE,
    }
    joblib.dump(model_bundle, model_path / "waiting_time_model.joblib")
    baseline_mae = validation_metrics["Persistence"]["mae_weeks"]
    metrics = {
        "synthetic_data_notice": SYNTHETIC_NOTICE,
        "target_definition": "Next consecutive quarter's same-system regional median elective wait (weeks)",
        "feature_policy": "Origin-quarter data plus latest Q4 workforce record with staff_date_id strictly less than origin date_id; no future fill.",
        "features": FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "excluded_identifiers": ["system_id", "system_code", "country_id", "country_name", "iso3", "perf_id", "date_id"],
        "split_method": "Chronological by target year: train <=2022, validation 2023, held-out test 2024; no random split.",
        "split_counts": {name: int(len(part)) for name, part in splits.items()},
        "split_target_years": {name: sorted(part.target_year.astype(int).unique().tolist()) for name, part in splits.items()},
        "workforce_missing_feature_rows": int(frame["survey_year"].isna().sum()),
        "workforce_rows_same_quarter_excluded": int((frame["staff_date_id"] == frame["date_id"]).sum()),
        "workforce_policy_check": bool(((frame["staff_date_id"].isna()) | (frame["staff_date_id"] < frame["date_id"])).all()),
        "quarter_alignment_check": bool((frame.loc[frame.target_date_id.notna(), "target_date_id"] - frame.loc[frame.target_date_id.notna(), "date_id"] == 1).all()),
        "train_metrics_selected_model_fit_only": training_metrics,
        "validation_metrics": validation_metrics,
        "test_metrics_refit_train_plus_validation": test_metrics,
        "validation_improvement_vs_persistence_pct": {
            name: float(100 * (baseline_mae - val["mae_weeks"]) / baseline_mae) if baseline_mae > 0 else None
            for name, val in validation_metrics.items()
        },
        "test_improvement_vs_persistence_pct": {
            name: float(100 * (test_metrics["Persistence"]["mae_weeks"] - test_metrics[name]["mae_weeks"]) / test_metrics["Persistence"]["mae_weeks"])
            if test_metrics["Persistence"]["mae_weeks"] > 0 else None
            for name in test_metrics
        },
        "selected_model_by_validation_mae": selected_name,
        "selected_ridge_alpha_by_validation_mae": best_alpha,
        "selection_rule": "Lowest validation MAE; persistence wins a tie and is preferred unless an ML model improves validation MAE.",
        "prediction_clipping": "All negative predicted waits are clipped to zero consistently before metrics and reporting.",
        "negative_prediction_counts_before_clipping": negative_counts,
        "risk_threshold": {"rule": "75th percentile of training target waits", "weeks": pressure_threshold, "deterioration_weeks": 1.0, "clinical_threshold": False},
        "validation_residual_bounds_heuristic_weeks": residual_bounds,
        "residual_bound_limitation": "Validation residual quantiles are heuristic, not calibrated prediction intervals; validation also selects the model. Displayed limits are clipped at zero.",
        "test_error_slices": error_slices,
        "demo_forecasts": {"origin": "2024 Q4", "target": "2025 Q1", "n": int(len(forecasts)), "staff_records_missing_or_excluded_at_origin": int(forecasts.survey_year.isna().sum()), "negative_before_clipping": latest_negative},
        "limitations": [
            "All scenario observations and forecasts are synthetic; no actual country or hospital performance is forecast.",
            "The test evaluates later quarters in known fictional regions, not generalization to unseen regions or countries.",
            "The 2025 Q1 scenario target is outside observed data; no realized outcome comparison is possible.",
            "Workforce survey publication timing is unknown; only strictly earlier Q4 surveys are used, potentially making inputs stale.",
            "Feature coefficients/importances are associations, not causal effects or operational prescriptions.",
        ],
    }
    (report_path / "model_metrics.json").write_text(json.dumps(metrics, indent=2, allow_nan=False), encoding="utf-8")
    _write_interpretation(report_path, selected_name, best_alpha, validation_metrics, test_metrics, ridge_train_model, validation_models["Random Forest"], train, valid, test_output)
    _write_figures(report_path, test_output, validation_metrics, test_metrics, selected_name, ridge_train_model, validation_models["Random Forest"], valid)
    return metrics


def _write_interpretation(reports: Path, selected: str, alpha: float, valid_metrics: dict, test_metrics: dict, ridge: Pipeline, forest: Pipeline, train: pd.DataFrame, valid: pd.DataFrame, test_pred: pd.DataFrame) -> None:
    lines = [
        "# Stage 4 — Predictive intelligence findings", "",
        f"> {SYNTHETIC_NOTICE}.", "",
        "## Design", "",
        "The prediction unit is one fictional health-system region at an origin quarter. The target is that same system's next consecutive quarter regional median elective wait, in weeks. Historical target rows are split chronologically by target year: training through 2022, validation 2023, and held-out test 2024. Preprocessing is contained within sklearn pipelines and fitted only on each model's training partition.", "",
        "The persistence benchmark repeats current-quarter wait. Ridge uses standardized numeric features and validation-only selection from a small alpha grid. Random Forest is a fixed, shallow comparison, not a tuned model. The final saved estimator is refit on all labeled history only after held-out evaluation.", "",
        "Workforce data are annual Q4 surveys. Each origin receives only the latest workforce observation whose date_id is strictly earlier than the origin date_id; same-quarter Q4 observations and future surveys are excluded because publication timing is unknown. Numeric features are imputed inside training-fitted pipelines. Country income group is categorical; fictional region identifiers are excluded from predictors.", "",
        "## Results", "",
        f"Validation selected **{selected}** (Ridge alpha={alpha:g} where applicable). Validation MAE (weeks): " + "; ".join(f"{k}: {v['mae_weeks']:.3f}" for k, v in valid_metrics.items()) + ".",
        "",
        "Held-out 2024 test MAE/RMSE (weeks): " + "; ".join(f"{k}: {v['mae_weeks']:.3f}/{v['rmse_weeks']:.3f}" for k, v in test_metrics.items()) + ".",
        "",
        f"Selected-model test R²: {test_metrics[selected]['r2']:.3f}; test n={test_metrics[selected]['n']}. Error summaries are descriptive for this synthetic scenario and known fictional regions.", "",
        "## Interpretation and responsible use", "",
        "Ridge standardized coefficients and permutation importance for both Ridge and the Random Forest are exported. Permutation importance is computed on validation observations using estimators fitted on training data; these diagnostics are associational, not causal drivers or intervention effects. Error slices by country, income group and actual-wait band are in `model_metrics.json`; small slice sizes limit conclusions.", "",
        "The 2025 Q1 file is a scenario projection from 2024 Q4 inputs, not an observed result or live forecast. Risk labels use the training target 75th percentile as a relative pressure threshold and a configurable +1 week deterioration convention; these are not clinical or service standards. Residual quantiles are heuristic and not calibrated prediction intervals. Negative predicted waits, if any, are clipped at zero consistently.", "",
        "No measured admissions, general bed occupancy, stocks, procurement, waste quantities, water or energy consumption are present. Forecasts must not be used for staffing cuts, discharge decisions, or procurement automation.", "",
    ]
    (reports / "model_findings.md").write_text("\n".join(lines), encoding="utf-8")
    pre = ridge.named_steps["preprocess"]
    names = pre.get_feature_names_out()
    coefficients = ridge.named_steps["model"].coef_
    coef_frame = pd.DataFrame({"feature": names, "standardized_coefficient": coefficients})
    processed_dir = reports.parent / "data" / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)
    coef_frame.reindex(coef_frame.standardized_coefficient.abs().sort_values(ascending=False).index).to_csv(processed_dir / "ridge_coefficients.csv", index=False)
    # Validation-only permutation importance; do not inspect held-out test features for interpretation.
    from sklearn.inspection import permutation_importance
    result = permutation_importance(ridge, valid[FEATURES], valid["target_wait_weeks"], n_repeats=5, random_state=SEED, scoring="neg_mean_absolute_error", n_jobs=-1)
    importance = pd.DataFrame({"feature": FEATURES, "mae_increase_mean": result.importances_mean, "mae_increase_std": result.importances_std}).sort_values("mae_increase_mean", ascending=False)
    importance.to_csv(processed_dir / "ridge_permutation_importance_validation.csv", index=False)
    forest_result = permutation_importance(forest, valid[FEATURES], valid["target_wait_weeks"], n_repeats=3, random_state=SEED, scoring="neg_mean_absolute_error", n_jobs=1)
    forest_importance = pd.DataFrame({"feature": FEATURES, "mae_increase_mean": forest_result.importances_mean, "mae_increase_std": forest_result.importances_std}).sort_values("mae_increase_mean", ascending=False)
    forest_importance.to_csv(processed_dir / "random_forest_permutation_importance_validation.csv", index=False)


def _write_figures(reports: Path, test: pd.DataFrame, valid_metrics: dict, test_metrics: dict, selected: str, ridge: Pipeline, forest: Pipeline, valid: pd.DataFrame) -> None:
    import plotly.express as px
    import plotly.graph_objects as go

    figures = reports / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    fig = px.scatter(test, x="actual_wait_weeks", y="selected_predicted_weeks", color="income_group", hover_name="system_code", labels={"actual_wait_weeks": "Actual next-quarter wait (weeks)", "selected_predicted_weeks": "Selected-model prediction (weeks)"}, title="Held-out 2024 next-quarter wait predictions")
    bound_min = min(test.actual_wait_weeks.min(), test.selected_predicted_weeks.min())
    bound_max = max(test.actual_wait_weeks.max(), test.selected_predicted_weeks.max())
    fig.add_trace(go.Scatter(x=[bound_min, bound_max], y=[bound_min, bound_max], mode="lines", name="Perfect prediction", line={"dash": "dash", "color": "gray"}))
    fig.add_annotation(text=SYNTHETIC_NOTICE, xref="paper", yref="paper", x=0, y=-.2, showarrow=False)
    fig.write_html(figures / "model_test_actual_vs_predicted.html", include_plotlyjs="cdn")
    residual = test.assign(residual=test.actual_wait_weeks - test.selected_predicted_weeks)
    resid_fig = px.scatter(residual, x="selected_predicted_weeks", y="residual", color="income_group", hover_name="system_code", title="Held-out test residuals (actual − predicted)", labels={"selected_predicted_weeks": "Predicted next-quarter wait (weeks)", "residual": "Residual (weeks)"})
    resid_fig.add_hline(y=0, line_dash="dash", line_color="gray")
    resid_fig.add_annotation(text=SYNTHETIC_NOTICE, xref="paper", yref="paper", x=0, y=-.2, showarrow=False)
    resid_fig.write_html(figures / "model_test_residuals.html", include_plotlyjs="cdn")
    metric_rows = [{"model": model, "split": split, **values} for split, source in [("Validation", valid_metrics), ("Test", test_metrics)] for model, values in source.items()]
    metrics_frame = pd.DataFrame(metric_rows)
    metric_fig = px.bar(metrics_frame, x="model", y="mae_weeks", color="split", barmode="group", title="MAE comparison: validation and held-out test", labels={"mae_weeks": "MAE (weeks)"})
    metric_fig.add_annotation(text=SYNTHETIC_NOTICE, xref="paper", yref="paper", x=0, y=-.2, showarrow=False)
    metric_fig.write_html(figures / "model_metrics_comparison.html", include_plotlyjs="cdn")
    names = ridge.named_steps["preprocess"].get_feature_names_out()
    coeffs = pd.DataFrame({"feature": names, "coefficient": ridge.named_steps["model"].coef_})
    coeffs = coeffs.reindex(coeffs.coefficient.abs().sort_values(ascending=False).head(15).index)
    coef_fig = px.bar(coeffs.sort_values("coefficient"), x="coefficient", y="feature", orientation="h", title="Ridge standardized coefficients (associational, not causal)")
    coef_fig.add_annotation(text=SYNTHETIC_NOTICE, xref="paper", yref="paper", x=0, y=-.2, showarrow=False)
    coef_fig.write_html(figures / "model_ridge_coefficients.html", include_plotlyjs="cdn")
    forest_frame = pd.read_csv(reports.parent / "data" / "processed" / "random_forest_permutation_importance_validation.csv").rename(columns={"mae_increase_mean": "importance"})
    forest_frame = forest_frame.nlargest(15, "importance").sort_values("importance")
    forest_fig = px.bar(forest_frame, x="importance", y="feature", orientation="h", title="Random Forest validation permutation importance — MAE increase")
    forest_fig.add_annotation(text=SYNTHETIC_NOTICE, xref="paper", yref="paper", x=0, y=-.2, showarrow=False)
    forest_fig.write_html(figures / "model_random_forest_permutation_importance.html", include_plotlyjs="cdn")

