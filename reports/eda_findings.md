# Stage 3 — Exploratory analysis findings

> Synthetic hackathon scenario data — not actual country performance.

All numerical findings are generated from the supplied synthetic tables by `src/analytics.py`. Workforce is annual Q4 survey data. Global comparisons first average regions within country and then weight countries equally; population-weighted sensitivity tables are separate. Annualized spending values are means, not sums. Correlations are descriptive, not causal.

## Findings
### 1. Acute-phase ICU occupancy change

- Observed value: 10.152
- Baseline/comparison: Pre-pandemic equal-country/equal-region mean 71.165%
- Geography / period: 32 synthetic challenge countries / Pre-Pandemic vs Acute Pandemic
- Method: Equal region within country then equal country; percentage-point difference
- Interpretation: Mean ICU occupancy changed by 10.152 percentage points.
- Limitation: Synthetic regional values; occupancy is not general inpatient bed occupancy.
- Implication: Descriptive pressure signal only.
- Recommended next action: Use as context for investigating capacity patterns; do not infer causality.

### 2. Emergency department four-hour performance

- Observed value: -3.786
- Baseline/comparison: Pre-pandemic mean 79.579%
- Geography / period: 32 synthetic challenge countries / Pre-Pandemic vs Acute Pandemic
- Method: Equal-country/equal-region means; percentage-point difference
- Interpretation: ED under-four-hour performance changed by -3.786 percentage points.
- Limitation: Scenario data, not measured national outcomes.
- Implication: Compare access trajectories without implying clinical causation.
- Recommended next action: Investigate operational context alongside local data.

### 3. Lowest quarterly ED performance

- Observed value: 2022 Q3: 62.859%
- Baseline/comparison: Equal-country/equal-region quarterly means across 2018 Q1–2024 Q4
- Geography / period: 32 synthetic challenge countries / 2022 Q3
- Method: Minimum of global-quarter equal-country mean ED four-hour performance
- Interpretation: Identifies the lowest-performing quarter in the scenario series.
- Limitation: Not actual national service performance; no causal attribution.
- Implication: A period for exploratory operational review.
- Recommended next action: Inspect country/region dispersion and local drivers before taking action.

### 4. Elective wait shock alignment

- Observed value: 0/32 countries within +/-1 week of the global mean shock
- Baseline/comparison: Mean 2019–2021 change 8.277 weeks
- Geography / period: 32 synthetic challenge countries / 2019 to 2021
- Method: Country means of regional medians; compare change to equal-country mean
- Interpretation: Shows whether country-level average regional median waits had similar shock magnitude.
- Limitation: Not pooled patient-level median waits; heterogeneity within countries hidden.
- Implication: Supports cross-country comparison, not patient-level claims.
- Recommended next action: Inspect country and region variation before prioritizing.

### 5. Elective wait recovery by 2024

- Observed value: 0/32 countries at or below 2019
- Baseline/comparison: 2019 wait baseline; recovery denominator usable for 32/32 countries
- Geography / period: 32 synthetic challenge countries / 2019, 2021, 2024
- Method: (2021−2024)/(2021−2019); <=0.1-week positive shocks unclassified
- Interpretation: Reports scenario wait recovery while preserving negative and >100% values.
- Limitation: Tiny/zero/negative denominator makes percent recovery undefined; regional median averages are not pooled medians.
- Implication: Treat as transparent recovery status, not a clinical threshold.
- Recommended next action: Review absolute weeks and category alongside the percent.

### 6. Vacancy and burnout association

- Observed value: 0.5798
- Baseline/comparison: Pearson correlation; pooled region-year n=1484
- Geography / period: Synthetic fictional regions / 2018–2024 annual Q4 workforce surveys
- Method: Pearson and Spearman; pooled, between-region and within-region forms
- Interpretation: Correlation is descriptive, not causal.
- Limitation: Repeated regions; cross-sectional and within-region results can differ; no staffing intervention design.
- Implication: Useful for identifying candidate associations only.
- Recommended next action: Require local qualitative and operational review before considering actions.

### 7. United Kingdom versus EU elective waits

- Observed value: 4.003
- Baseline/comparison: 2024 EU equal-country mean
- Geography / period: UK and 10 EU member countries / 2018–2024
- Method: Annual mean regional median waits; EU equal-country average
- Interpretation: A scenario-data descriptive comparison; sign indicates UK relative to comparator.
- Limitation: Fictional regional values; EU mix is fixed to dataset labels.
- Implication: Highlights a comparison for further scrutiny.
- Recommended next action: Do not present as actual UK/EU performance.

### 8. United Kingdom versus EU spending

- Observed value: -819.74
- Baseline/comparison: 2024 EU equal-country mean; USD/person/year annualized nominal
- Geography / period: UK and 10 EU member countries / 2018–2024
- Method: Equal-region then equal-country mean; annualized value averaged across quarters
- Interpretation: Scenario spending difference in nominal dollars per person.
- Limitation: Not inflation-adjusted or PPP; cannot be summed across years or read as actual budgets.
- Implication: Contextual benchmark only.
- Recommended next action: Avoid rankings and causal spending-efficiency claims.

### 9. Income group spending change

- Observed value: 662.67
- Baseline/comparison: 2019 mean 3484.12 USD/person/year
- Geography / period: 32 synthetic countries; equal-country means / 2019 vs 2024
- Method: Annualized nominal USD/person values; equal countries
- Interpretation: Difference between two scenario cross-country means.
- Limitation: No inflation adjustment/PPP; 2020–2021 shocks and composition not causal.
- Implication: Descriptive only.
- Recommended next action: Use income-group benchmarks with country distributions, not as efficiency scores.

### 10. Workforce strain and access correlation

- Observed value: 0.3412
- Baseline/comparison: Region-year vacancy vs elective wait Pearson r
- Geography / period: Synthetic fictional regions / 2018–2024
- Method: Annual regional mean performance joined 1:1 to annual Q4 workforce surveys
- Interpretation: Association aligns annual survey and annual performance at region-year grain.
- Limitation: No causal identification; annualized performance is a mean; region-year observations repeat over time.
- Implication: Potential descriptive investigation prompt only.
- Recommended next action: Assess local staffing, demand and service context before any operational decisions.

### 11. UK vacancy rate vs EU peer mean

- Observed value: 6.433
- Baseline/comparison: 2024 EU equal-country mean vacancy rate
- Geography / period: United Kingdom vs 10 synthetic EU country series / Annual Q4 workforce surveys, 2018–2024
- Method: Equal region within country, then equal-country EU mean
- Interpretation: Scenario UK vacancy rate differs from the EU peer mean by the reported percentage points.
- Limitation: Simulated vacancies; not actual staffing levels or causal evidence.
- Implication: Supports peer benchmarking only.
- Recommended next action: Use with local staffing data and workforce context.

### 12. UK and other high-income burnout after 2022

- Observed value: 4.551
- Baseline/comparison: Difference in 2022–2024 change: UK change minus other high-income equal-country change
- Geography / period: UK vs other high-income synthetic country groups / 2022 to 2024
- Method: Equal region within country then equal countries; burnout index points
- Interpretation: Compares two scenario changes, not a controlled treatment effect.
- Limitation: Composition, survey reporting and synthetic generation limit interpretation.
- Implication: Descriptive comparator, not an explanation of burnout.
- Recommended next action: Validate with real workforce evidence and staff consultation.

### 13. Respiratory indicator first return quarter

- Observed value: 2023 Q1
- Baseline/comparison: Pre-pandemic mean 8.675%; tolerance +/-0.1 pp
- Geography / period: Equal-country/equal-region synthetic global series / 2021–2024
- Method: Earliest quarterly global mean within 0.1 percentage points of baseline
- Interpretation: 8 quarters meet the analysis tolerance.
- Limitation: Tolerance is an analytical convention; indicator is synthetic.
- Implication: Makes the return timing explicit.
- Recommended next action: Check quarterly and country-level values before interpretation.

### 14. Disease trend—cancer incidence

- Observed value: 13.348
- Baseline/comparison: 2019 equal-country mean 454.830 per 100,000
- Geography / period: 32 synthetic challenge countries / 2019 vs 2024
- Method: Equal regional then equal-country means of synthetic crude incidence values
- Interpretation: Scenario change in crude cancer incidence indicator.
- Limitation: Synthetic; crude rates are age-sensitive and disease values are not true burden estimates.
- Implication: Trajectory prompts further review, not burden ranking.
- Recommended next action: Interpret with age/reporting caveats and do not infer causation.

### 15. Sustainability indicator coverage

- Observed value: 15
- Baseline/comparison: 32 challenge countries; JMP rows only with basic service classification
- Geography / period: Real-world JMP country references / Varies by service and reference year; source files include through 2025
- Method: Count distinct ISO3 represented in processed basic-service observations
- Interpretation: External service coverage is separate from synthetic scenario analytics.
- Limitation: Incomplete and uneven national coverage; facility-service coverage is not mass of waste generated or fictional-region data.
- Implication: Can contextualize SDG 12 service access where observed.
- Recommended next action: Show indicator, country, reference year, unit and coverage; never impute or join to fictional regions.

## Challenge scope and cautions

Acute shock, elective recovery, spending, workforce, and disease analyses are represented in the exported tables and figures. These are exploratory summaries, not causal findings or clinical recommendations. Disease indicators are synthetic and cannot establish true burden; diabetes is age-adjusted in the source definition while cardiovascular and cancer values are crude/age-sensitive. No admissions, general bed occupancy, inventory, procurement, measured waste mass, energy, or water use are available. JMP/WHO references remain separate from fictional-region analytics; service coverage is not waste quantity.

## Outlier handling

IQR fences flag observations by year for review. Values are retained; no records are removed or winsorized.

## Challenge question coverage

- Acute shock: country-phase ICU comparisons, regional ICU change ranking, ED quarterly minimum/recovery by phase and respiratory trends by phase are in `data/processed/icu_country_change.csv`, `icu_region_change.csv`, `global_quarter.csv`, `ed_phase_comparison.csv`, and `respiratory_phase_summary.csv`. Equal-country mean ICU acute-minus-pre change: 10.152 percentage points. Lowest ED quarter: 2022 Q3 (62.859%). Respiratory return uses a declared ±0.1 percentage-point baseline tolerance; first matching quarter: 2023 Q1.
- Elective recovery: 2019/2021 global and country comparisons, five-country Nordic quarterly trajectories, UK/EU annual series and baseline deltas, and region/country recovery classifications are exported separately. Country categories: partial_recovery=26, substantial_recovery=5, worsened=1. Similar deterioration is defined as within ±1 week of the equal-country mean 2019–2021 change; see `wait_2019_2021.csv`.
- Expenditure and peer benchmarking: UK/EU and income-group comparisons use equal-country means of nominal annualized USD/person. `spending_2019_2024_comparison.csv` reports co-occurring spend/access changes; `spending_access_correlations.csv` gives Pearson/Spearman associations with ED access, waits, length of stay and readmissions. `resource_correlations.csv` and `region_year_correlations.csv` cover bed density and staffing relationships. None prove waste or efficiency.
- Workforce: global and country annual Q4 summaries identify burnout peak at 2022 (mean index 72.137). UK/EU vacancy and UK/other-high-income post-2022 burnout comparisons are in their dedicated outputs. Pooled, between-region, between-country, within-country and within-region vacancy/burnout associations are in `staffing_correlations.csv`.
- Disease: WHO-region trends for cardiovascular, diabetes and cancer indicators and high-/low-income cancer comparisons are exported; `disease_capacity_correlations.csv` assesses associations with the capacity index. Values are simulated recorded indicators, not underlying true burden; age standardisation and detection differ.
- Sustainability: `jmp_latest_country_estimates.csv` retains each country's actual latest reference year; `jmp_country_indicator_coverage.csv` explicitly encodes unavailable combinations as `has_estimate=false`, never zero. Countries without any valid basic-service estimate in the filtered extract: AUS, AUT, CAN, CHE, DEU, DNK, ESP, FIN, FRA, GBR, IRL, KOR, NLD, NOR, NZL, SWE, USA. Countries with no raw extract rows at all: SWE, CAN, AUS, NZL. JMP source records span 2000–2025; the separate global 2025 table is `jmp_global_2025.csv`. WHO statistics are context only.

## Derived indicators

Capacity strain uses fixed pooled pre-pandemic empirical midrank percentiles: ICU occupancy and elective waits are higher-is-worse; ED under-four-hour performance is lower-is-worse. The three component scores receive equal weight, remain visible, and all are required for a composite. Scores saturate at the historical reference range ends; they are descriptive percentiles, not validated clinical thresholds. Alternate 50/25/25 weightings are exported.
Recovery percent uses (2021−2024)/(2021−2019). Non-positive shock denominators and positive denominators ≤0.1 weeks are separately flagged and left undefined; negative and >100% recovery values remain intact. Workforce strain is a separate equal-weight index with 2018–2019 reference distributions.