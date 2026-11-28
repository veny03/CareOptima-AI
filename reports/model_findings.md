# Stage 4 — Predictive intelligence findings

> Synthetic hackathon scenario data — not actual country performance.

## Design

The prediction unit is one fictional health-system region at an origin quarter. The target is that same system's next consecutive quarter regional median elective wait, in weeks. Historical target rows are split chronologically by target year: training through 2022, validation 2023, and held-out test 2024. Preprocessing is contained within sklearn pipelines and fitted only on each model's training partition.

The persistence benchmark repeats current-quarter wait. Ridge uses standardized numeric features and validation-only selection from a small alpha grid. Random Forest is a fixed, shallow comparison, not a tuned model. The final saved estimator is refit on all labeled history only after held-out evaluation.

Workforce data are annual Q4 surveys. Each origin receives only the latest workforce observation whose date_id is strictly earlier than the origin date_id; same-quarter Q4 observations and future surveys are excluded because publication timing is unknown. Numeric features are imputed inside training-fitted pipelines. Country income group is categorical; fictional region identifiers are excluded from predictors.

## Results

Validation selected **Random Forest** (Ridge alpha=100 where applicable). Validation MAE (weeks): Persistence: 1.203; Ridge: 1.185; Random Forest: 1.120.

Held-out 2024 test MAE/RMSE (weeks): Persistence: 1.094/1.442; Ridge: 1.016/1.331; Random Forest: 1.006/1.303.

Selected-model test R²: 0.849; test n=848. Error summaries are descriptive for this synthetic scenario and known fictional regions.

## Interpretation and responsible use

Ridge standardized coefficients and permutation importance for both Ridge and the Random Forest are exported. Permutation importance is computed on validation observations using estimators fitted on training data; these diagnostics are associational, not causal drivers or intervention effects. Error slices by country, income group and actual-wait band are in `model_metrics.json`; small slice sizes limit conclusions.

The 2025 Q1 file is a scenario projection from 2024 Q4 inputs, not an observed result or live forecast. Risk labels use the training target 75th percentile as a relative pressure threshold and a configurable +1 week deterioration convention; these are not clinical or service standards. Residual quantiles are heuristic and not calibrated prediction intervals. Negative predicted waits, if any, are clipped at zero consistently.

No measured admissions, general bed occupancy, stocks, procurement, waste quantities, water or energy consumption are present. Forecasts must not be used for staffing cuts, discharge decisions, or procurement automation.
