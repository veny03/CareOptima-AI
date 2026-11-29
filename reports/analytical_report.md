# CapaciSus AI — Healthcare capacity, supplies and sustainability

**Board analytical report | 29 November 2026**

*Deliver more care. Waste fewer resources.*

> **Data boundary.** The 2018–2024 performance, workforce and spending values and all named health-system regions are synthetic hackathon scenario data, not actual country or provider outcomes. JMP and WHO figures below are real-world external references and remain separate. Forecasts refer to a synthetic 2025 Q1 target. Calculator examples are hypothetical facility inputs, not observed effects.

### Dataset and analytical design
The synthetic challenge tables follow a star schema: country (32 rows), date (28 quarters), fictional health system (212 regions), quarterly health performance (5,936 region-quarter rows, 2018 Q1–2024 Q4), and workforce (1,484 region-year observations, annual Q4). Both facts link many-to-one to region, country and date. Workforce remains at annual survey grain; it is not replicated as four quarterly measurements. Analysis joins validated facts separately, aggregates quarterly performance to region-year only for matched annual workforce comparisons, and aggregates regions within each country before equal-country comparisons. Elective waits are means of regional medians, not pooled patient medians. No supply, procurement, waste mass, water or energy consumption observations are present.

**Capacity Strain Index (synthetic derived measure).** ICU occupancy, elective wait and ED four-hour performance are each ranked against pooled pre-pandemic region-quarter observations (2018 Q1–2020 Q1) using empirical midrank percentiles; the ED component is reversed so higher scores mean more strain. The three component percentiles are equally weighted and averaged; no weights are renormalized when an input is missing. The phase mean score was 52.3 pre-pandemic, 80.4 acute, 82.0 recovery and 70.9 post-pandemic. Country means first average their regions; the reported phase comparison then weights countries equally. This relative composite is not bed occupancy, an absolute capacity estimate or a clinical threshold.

**How to read key terms.** Capacity strain is a relative index: higher values mean that the selected combination of ICU occupancy, elective waits and ED performance sits under more pressure than the pooled pre-pandemic reference. Persistence forecasting carries the latest observed wait forward as a simple comparator. Recovery percentage describes how much of the 2019-to-2021 deterioration had closed by 2024; it is an analytical comparison, not a service target.

## Executive decision

### Headline recommendation
Use CapaciSus AI as a **human-reviewed investigation and planning aid**. Start with the access and capacity signals, validate them against local operational and safety records, and establish facility baselines for stock, procurement, waste, water and energy before discussing savings. The application does not authorize automatic staffing, discharge or purchasing decisions.

### Executive summary in plain language
Access pressure increased in the simulated scenario, and the selected forecasting model was modestly more accurate than simply carrying the last wait forward. The results help a healthcare team decide what to investigate next; they do not prove causes, clinical effectiveness or national performance. External WHO/UNICEF references provide context only, while facility scenarios depend on user-entered assumptions.

### Four verified findings
1. **ICU occupancy rose by 10.152 percentage points** from the pre-pandemic to acute-pandemic phase. This is an equal-country average of regional means in the synthetic data; ICU occupancy is not general-bed occupancy.
2. **Average regional median elective waits increased by 8.277 weeks** between 2019 and 2021 (9.433 to 17.710 weeks). This is not a pooled patient median.
3. **None of the 32 simulated countries returned to or below their 2019 elective waiting-time baseline by 2024.** The analytical categories were 26 partial, 5 substantial and 1 worsened. These are synthetic comparisons, not actual country outcomes.
4. The validation-selected **Random Forest** reduced held-out 2024 **mean absolute error (MAE)** by **8.043%** versus persistence (1.006 vs 1.094 weeks; n=848). MAE is the average distance between a prediction and the later observed wait; lower is better. The evaluation covers later quarters in known fictional regions, not a live 2026 forecast.

The overview values above are fixed global analytical results. Country/region filters in the application change selected-scope views, but not held-out model metrics or external JMP references.

## Evidence and analysis

### 1. Acute capacity and emergency access
During the acute-pandemic phase, mean synthetic ICU occupancy was 81.32% vs 71.16% pre-pandemic (+10.152 pp). Emergency department four-hour disposition performance (admitted, transferred or discharged within four hours) reached its series minimum at **2022 Q3 (62.859%)**. Recorded respiratory-consultation indicator averaged 8.883% pre-pandemic, 10.690% acute and 8.858% post-pandemic; the declared ±0.1 pp return convention first matched in 2023 Q1. These are descriptive scenario trajectories; the data do not identify causes or provide general inpatient occupancy/admissions.

**Operational interpretation:** use the app’s ICU, ED and elective signals to focus local review—not to infer ward capacity, clinical harm or causal pandemic effects. Confirm demand, case mix, staffing and safe capacity using provider records.

### 2. Elective access and recovery
The global equal-country mean of country-level regional median waits increased from **9.433 weeks (2019)** to **17.710 weeks (2021)**, then the country recovery file records 0/32 countries returned to or below the 2019 mean in 2024. Recovery is calculated as (2021–2024)/(2021–2019); categories are analytical conventions, not service standards. The UK synthetic 2024 wait mean is 7.696 weeks above its own 2019 baseline. Germany is 0.122 weeks above baseline, still not meeting the strict ≤2019 test. Neither represents a real national waiting list.

**Similarity convention reconciliation.** The official challenge asks how many countries moved by a similar amount without prescribing a numerical tolerance. We use the transparent convention proposed in `METHODOLOGY.md`: absolute difference between a country’s 2019–2021 change and the equal-country mean change is no more than one week. Recomputed from `wait_2019_2021.csv`, this is **5/32 countries**. The Stage 3 finding of 0/32 instead counted countries whose absolute change itself was ≤1 week, a different comparator; it did not implement the documented similarity question. This report corrects that interpretation and keeps the original Stage 3 artifact intact.

**Operational interpretation:** use country/region trajectories to select questions for local waiting-list validation and pathway review. The average of regional medians is not a pooled patient median and has no patient-level denominator.

### 3. Spending, workforce and peer context
The synthetic workforce survey series (annual Q4) peaks at **72.137 index points in 2022**. Pooled vacancy–burnout Pearson r is 0.5798 across 1,484 repeated region-year observations; the association is not causal and repeated regions are not independent. Synthetic expenditure is nominal annualized USD per person, not inflation- or PPP-adjusted. App comparisons use equal region means within country and equal-country comparisons for UK/EU; they are not budgets or efficiency scores. No single low-spend/high-access ratio establishes efficiency or waste.

**Operational interpretation:** validate locally with staffing rosters, workload, prices, case mix and service volumes. Do not infer that reducing staff or spending improves performance.

### 4. Long-running recorded disease indicators
The analysis includes WHO-region time series for synthetic recorded cardiovascular prevalence and age-adjusted diabetes prevalence, plus crude recorded cancer incidence comparisons by income group. These are generated scenario values. Cardiovascular and cancer indicators are crude and age-sensitive; recorded diagnoses depend on detection and reporting. Diabetes is defined for adults aged 20–79 and age-adjusted in the source. They do not establish true disease burden, causal drivers or service demand. The app retains the breakdowns for context rather than country league tables.

### 5. Forecast evidence
Prediction unit: one fictional region-quarter, predicting that same region’s next consecutive quarter median elective wait. Split chronologically by target year: train through 2022 (n=4028), validation 2023 (n=848) and held-out test 2024 (n=848). Features use only values available at origin; workforce observations are strictly earlier than the origin. Random Forest was selected using validation MAE, then evaluated after refit on train + validation. Test MAE/RMSE are **1.006/1.303 weeks**, versus persistence **1.094/1.442 weeks** (test R² 0.849). Capacity Early Warning uses a complete held-out actual-versus-predicted scatter and a chronological actual/predicted line for one selected region, avoiding connections across regions within a quarter. The 2025 Q1 demonstration forecast has no realized target for comparison. Risk cutoffs are relative training-distribution rules, not clinical standards; residual bounds are heuristic, not calibrated intervals.

Validation permutation importance ranked current-quarter elective wait, recent wait history and rolling wait mean as the strongest Random Forest predictors. These are model diagnostics on synthetic validation data, not causal drivers or levers; feature importance can reflect correlation, and the model’s known-region test does not establish transfer to new providers or countries.

### 6. SDG 12: real-world sustainability context and data gaps
The JMP 2025 global healthcare-facility estimates are **service availability**, not waste generated, resource consumption or environmental impact:

| JMP global indicator | Facilities with basic service | Reference year |
|---|---:|---:|
| Basic water services | 85% | 2025 |
| Basic sanitation services | 40% | 2025 |
| Basic hygiene services | 72% | 2025 |
| Basic environmental cleaning services | 59% | 2025 |
| Basic health care waste management services | 71% | 2025 |

For the 32 hackathon-country codes, any-year country-estimate coverage in the extract is uneven:

| Indicator | Countries with a basic-service estimate | Available reference years |
|---|---:|---:|
| Water | 14/32 | 2000–2025 |
| Sanitation | 9/32 | 2006–2025 |
| Hygiene | 8/32 | 2000–2025 |
| Environmental cleaning | 6/32 | 2013–2025 |
| Health care waste | 12/32 | 2000–2025 |

Missing values mean unavailable, never zero. JMP country records span 2000–2025, but country/indicator/year combinations vary; no estimate is assigned to fictional regions. Source: [WHO/UNICEF JMP healthcare-facility data](https://washdata.org/data/healthcare) and [2026 global report](https://data.unicef.org/resources/jmp-wash-in-health-care-facilities-2026/) (published 2026-08-18; retrieved 2026-11-28). The inspected material did not establish a reuse license; confirm terms before redistribution.

WHO’s 2024-10-24 fact sheet gives approximately 85% general/non-hazardous and 15% hazardous shares of health-care waste generated. It reports broad averages of up to 0.5 kg hazardous waste/bed/day in high-income countries and 0.2 kg/bed/day in low-income countries, with segregation caveats. These are contextual references—not national or facility measurements and not marginal savings factors. Source: [WHO health-care waste fact sheet](https://www.who.int/news-room/fact-sheets/detail/health-care-waste/) (retrieved 2026-11-28).

**Essential supply availability, procurement, wastage and environmental impact:** the challenge dataset contains no inventory balances, daily consumption, lead times, orders, expiry records, actual waste quantities, water use, electricity use, emissions or procurement transactions. These outcomes are therefore not measured. The app’s tested planners accept facility-entered hypothetical/local values and transparently calculate review signals; they do not establish actual availability, waste or savings. No emission factor or environmental-savings claim is supported.

### 7. Tested scenario illustrations (not empirical findings)

**Capacity calculator example.** The tested calculator receives hypothetical inputs of 500 annual admissions, current stay 5.0 days and proposed stay 4.5 days. It computes 2,500 baseline bed-days, 2,250 proposed fixed-admission bed-days, **250 bed-days released** (0.685 bed-years), and a theoretical 55 additional episodes if released capacity is redeployed at 4.5 days each. No bed-day release is a safe discharge recommendation. The optional water, energy, waste and variable-cost factors were not supplied; their zero defaults are **not** measured zero use/savings. Fixed-admission avoided consumption and redeployed capacity are distinct alternatives.

**Alternative resource-avoidance illustration (hypothetical user-entered marginal factors).** Keeping the same 500 admissions and 5.0-to-4.5-day LOS scenario, applying 100 litres of potentially avoidable water and 0.3 kg of potentially avoidable waste per released bed-day yields **25,000 litres and 75.0 kg**, respectively, through the existing tested calculator. These are not WHO measurements or actual facility rates. This fixed-admission resource-avoidance case is an alternative to reusing 250 bed-days for 55 additional theoretical episodes; do not add both benefits or treat either as measured.

**Inventory calculator examples.** Both illustrative cases use constant demand of 10 units/day, 5-day lead time, 20-unit safety stock and $2/unit. In a low-risk hypothetical input (stock 140), coverage is 14.0 days; projected stock before delivery is 90; the configured 70-unit reorder point does not trigger. In a high-risk input (stock 45), coverage is 4.5 days against 5 lead-time days, demand before replenishment is 50 units, and **projected stock before delivery is −5 units**; the threshold is 70 units, 25 above current stock. This is a potential shortage before replenishment under the entered assumptions, not an observed stockout. Expiry calculation inputs are a 20-unit lot expiring in 1 day, zero earlier-expiring units, demand 10/day, $2/unit and FEFO with no replenishment. The calculator therefore returns 10 units ($20) of potential expiry exposure. This is not measured waste or an optimized order quantity; uncertainty, open orders, pack sizes and clinical criticality are omitted.

### Recommended management actions
1. **Validate the signal before acting:** link selected synthetic performance views to local wait-list, activity, staffing, case-mix and safety measures.
2. **Protect patients:** treat LOS scenarios only as questions for multidisciplinary pathway review; monitor readmissions and outcomes; no target or discharge action follows from this analysis.
3. **Build an operational inventory baseline:** record usable stock, demand, supplier lead-time variability, outstanding orders, expiry, pack sizes and item criticality. Use pharmacist/procurement review and FEFO; do not make an automatic order from the calculator.
4. **Measure sustainability at source:** capture waste by stream and mass, segregation, water and energy consumption, and procurement/expiry losses at facility level before estimating footprint or savings. Use JMP service coverage only as external context.
5. **Keep humans accountable:** Action Centre cards expose priority, detected issue, evidence, action, owner, monitoring measure and limitation; recommendations are investigation prompts.

| Priority | Accountable owner | Evidence-led next action | Monitoring indicator |
|---|---|---|---|
| 1 · Validate access and capacity signals | Regional operations lead + clinical governance | Reconcile local waits, activity, case mix and safe capacity; no discharge target | Wait distribution, activity, readmissions and safety outcomes |
| 2 · Verify supply and expiry risk | Pharmacy / procurement lead | Check usable stock, open orders, supplier variability, pack sizes and FEFO lots | Days of cover, fill rate, stockout and expiry events |
| 3 · Establish environmental baseline | Facility sustainability + estates | Measure waste by stream/mass, water and energy at facility level | kg waste and L/kWh per defined activity denominator |
| 4 · Validate model locally | Analytics lead + service owner | Shadow-test across periods/sites against persistence; review subgroup errors | MAE, bias, subgroup error, calibration and override rate |

**Scalability and local validation pathway:** map local definitions and governance; validate completeness and safety; shadow-test across multiple periods and sites; review subgroup errors and workflow fit with clinical, procurement and sustainability teams; only then consider a monitored pilot with human override, audit trail and stop criteria. No transfer beyond known synthetic regions has been established.

## Methods, reproducibility and limitations
Data grain and definitions follow `docs/DATA_DICTIONARY.md`; all five challenge analysis areas follow `METHODOLOGY.md`. Country comparison convention is equal regional observations within country then equal-country weighting unless specified. Performance is quarterly; workforce is annual Q4. Waits are means of regional medians. Nominal annualized spend is neither inflation adjusted nor PPP. No records are invented or imputed for missing JMP estimates. Source audit and detailed outputs remain in `reports/`, `data/processed/` and `data/external/`.

Rebuild report, PDF, deck and materials: `.venv/Scripts/python.exe scripts/build_stage6_deliverables.py`. Run automated checks: `.venv/Scripts/python.exe -m pytest -q`. Launch locally: `.venv/Scripts/python.exe -m streamlit run app.py`.

**Scope limitation:** Results are descriptive and synthetic, model generalization beyond known fictional regions is not established, service-volume denominators are absent, and facility scenario results depend entirely on entered assumptions. The actual submission portal cutoff, AI-use rules, eligibility and data redistribution permission require developer confirmation.
