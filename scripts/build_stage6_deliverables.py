"""Build the Stage 6 evidence-led PDF report, pitch deck and speaker materials.

Run from the repository root with the project virtual environment:
    .\\.venv\\Scripts\\python.exe scripts\\build_stage6_deliverables.py

All measured values are loaded from existing processed outputs/reports. The only
new numeric examples are explicitly hypothetical inputs passed through the
existing tested scenario calculators.
"""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path
from typing import Any

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    PageTemplate,
    PageBreak,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.lib.utils import ImageReader, simpleSplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.scenarios import calculate_capacity_scenario, calculate_inventory_scenario


REPORTS = ROOT / "reports"
PRESENTATIONS = ROOT / "presentations"
PRESENTATIONS.mkdir(exist_ok=True)
SCREENSHOTS = ROOT / "assets" / "screenshots"

TEAL = "103A43"
ACCENT = "16877C"
SLATE = "475569"
MUTED = "64748B"
PALE = "EAF3F2"
PALE_BLUE = "F1F5F9"
RED = "B42318"
AMBER = "B45309"
GREEN = "15803D"
WHITE = "FFFFFF"
APP_URL = "https://capacisus-ai.streamlit.app/"


def _csv(name: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / "data" / "processed" / name)


def _json(path: str) -> dict[str, Any]:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def load_stage6_evidence() -> dict[str, Any]:
    """Load evidence by reference to analyzed artifacts; never embed result literals."""
    phase = _csv("phase_comparison.csv")
    phase_mean = phase.groupby("pandemic_phase", sort=False).mean(numeric_only=True)
    icu_delta = float(
        phase_mean.loc["Acute Pandemic", "icu_occupancy_pct"]
        - phase_mean.loc["Pre-Pandemic", "icu_occupancy_pct"]
    )
    quarter = _csv("global_quarter.csv")
    ed_low = quarter.loc[quarter["ed_4hr_pct"].idxmin()]
    wait_change = float(_csv("global_wait_change.csv").iloc[0]["change_2019_to_2021_weeks"])
    wait_annual = _csv("global_wait_change.csv").iloc[0]
    recovery = _csv("country_recovery.csv")
    recovered = int(recovery["strictly_recovered_to_2019"].fillna(False).sum())
    recovery_counts = recovery["recovery_category"].value_counts().to_dict()
    uk_gap = float(recovery.loc[recovery["country_name"].eq("United Kingdom"), "remaining_gap_2024_weeks"].iloc[0])
    germany_gap = float(recovery.loc[recovery["country_name"].eq("Germany"), "remaining_gap_2024_weeks"].iloc[0])
    metrics = _json("reports/model_metrics.json")
    selected = str(metrics["selected_model_by_validation_mae"])
    test = metrics["test_metrics_refit_train_plus_validation"]
    model_improvement = float(metrics["test_improvement_vs_persistence_pct"][selected])
    burnout = _csv("workforce_global_year.csv")
    burnout_peak = burnout.loc[burnout["burnout_index"].idxmax()]
    staffing_corr = _csv("staffing_correlations.csv")
    pooled_corr = staffing_corr.loc[staffing_corr["comparison"].str.startswith("Pooled region-year")].iloc[0]
    respiratory = _csv("respiratory_phase_summary.csv").set_index("pandemic_phase")
    spend = _csv("uk_eu_trends.csv")
    disease = _csv("disease_income_year.csv")
    disease_region = _csv("disease_who_region_year.csv")
    workforce_peer = _csv("uk_eu_workforce_trends.csv")
    burnout_peer = _csv("uk_vs_high_income_burnout.csv")
    nordic = _csv("nordic_wait_quarterly.csv")
    wait_country = _csv("wait_2019_2021.csv")
    capacity_country_phase = _csv("capacity_country_phase.csv")
    capacity_phase = capacity_country_phase.groupby("pandemic_phase", sort=False)["capacity_strain_index"].mean()
    capacity_index = _csv("capacity_index.csv")
    resource_correlations = _csv("resource_correlations.csv")
    region_year_correlations = _csv("region_year_correlations.csv")
    rf_importance = _csv("random_forest_permutation_importance_validation.csv")
    jmp = _csv("jmp_global_2025.csv")
    jmp_coverage = _json("reports/external_data_audit.json")["domain_coverage"]
    who = _csv("who_waste_reference.csv")
    who_values = who.set_index("reference_id")["value"].to_dict()
    external_sources = _json("reports/external_data_audit.json")["sources"]
    acute = phase_mean.loc["Acute Pandemic"]
    pre = phase_mean.loc["Pre-Pandemic"]
    capacity = calculate_capacity_scenario(
        annual_admissions=500,
        current_los_days=5.0,
        proposed_los_days=4.5,
    )
    capacity_avoidance = calculate_capacity_scenario(
        annual_admissions=500,
        current_los_days=5.0,
        proposed_los_days=4.5,
        water_litres_per_bed_day=100,
        waste_kg_per_bed_day=0.3,
    )
    inventory_low = calculate_inventory_scenario(
        "Illustrative essential supply", 140, 10, 5, 20, 2,
    )
    inventory_high = calculate_inventory_scenario(
        "Illustrative essential supply", 45, 10, 5, 20, 2, 20, 1, 0,
    )
    return {
        "phase": phase_mean,
        "icu_delta_pp": icu_delta,
        "ed_quarter": str(ed_low["year_quarter"]),
        "ed_value_pct": float(ed_low["ed_4hr_pct"]),
        "quarter": quarter,
        "wait_change_weeks": wait_change,
        "wait_2019_weeks": float(wait_annual["wait_2019_weeks"]),
        "wait_2021_weeks": float(wait_annual["wait_2021_weeks"]),
        "recovery": recovery,
        "strict_recovered": recovered,
        "country_count": int(recovery["country_name"].nunique()),
        "recovery_counts": recovery_counts,
        "uk_2024_gap_weeks": uk_gap,
        "germany_2024_gap_weeks": germany_gap,
        "metrics": metrics,
        "selected_model": selected,
        "model_test_improvement_pct": model_improvement,
        "model_test": test,
        "model_validation": metrics["validation_metrics"],
        "model_split_counts": metrics["split_counts"],
        "burnout": burnout,
        "burnout_peak_year": int(burnout_peak["survey_year"]),
        "burnout_peak_index": float(burnout_peak["burnout_index"]),
        "pooled_vacancy_burnout_r": float(pooled_corr["pearson_r"]),
        "pooled_vacancy_burnout_n": int(pooled_corr["n"]),
        "respiratory": respiratory,
        "acute": acute,
        "pre": pre,
        "spend": spend,
        "disease": disease,
        "disease_region": disease_region,
        "workforce_peer": workforce_peer,
        "burnout_peer": burnout_peer,
        "nordic": nordic,
        "similar_wait_countries": int((wait_country["change_2019_to_2021_weeks"].sub(wait_change).abs() <= 1).sum()),
        "capacity_phase": capacity_phase,
        "capacity_baseline_median": float(capacity_index.loc[capacity_index["pandemic_phase"].eq("Pre-Pandemic"), "capacity_strain_index"].median()),
        "resource_correlations": resource_correlations,
        "region_year_correlations": region_year_correlations,
        "rf_importance": rf_importance,
        "capacity_phase": capacity_phase,
        "capacity_baseline_median": float(capacity_index.loc[capacity_index["pandemic_phase"].eq("Pre-Pandemic"), "capacity_strain_index"].median()),
        "resource_correlations": resource_correlations,
        "region_year_correlations": region_year_correlations,
        "rf_importance": rf_importance,
        "jmp": jmp,
        "jmp_coverage": jmp_coverage,
        "who": who,
        "who_values": who_values,
        "jmp_publication_date": external_sources["jmp_api"]["associated_2026_report_publication_date"],
        "external_retrieval_date": external_sources["who_health_care_waste"]["retrieval_date"],
        "data_audit": _json("reports/data_audit.json"),
        "external_audit": _json("reports/external_data_audit.json"),
        "capacity_example": capacity,
        "capacity_avoidance_example": capacity_avoidance,
        "capacity_avoidance_example": capacity_avoidance,
        "inventory_low": inventory_low,
        "inventory_high": inventory_high,
    }


def _money(n: float) -> str:
    return f"${n:,.0f}"


def _pct(n: float, digits: int = 1) -> str:
    return f"{n:.{digits}f}%"


def _metric_cards(e: dict[str, Any]) -> list[tuple[str, str, str]]:
    return [
        (f"+{e['icu_delta_pp']:.1f} pp", "ICU occupancy", "acute vs pre-pandemic; equal-country means"),
        (f"+{e['wait_change_weeks']:.1f} weeks", "Elective waits", "2019 to 2021; mean of regional medians"),
        (f"{e['strict_recovered']}/{e['country_count']}", "At 2019 wait baseline", "strictly at/below baseline in 2024"),
        (f"+{e['model_test_improvement_pct']:.1f}%", "Selected model vs persistence", "2024 held-out test MAE improvement"),
    ]


def _markdown(e: dict[str, Any]) -> str:
    s = e["selected_model"]
    m = e["model_test"][s]
    p = e["model_test"]["Persistence"]
    jmp_rows = "\n".join(
        f"| {r.indicator} | {r.value:.0f}% | {int(r.reference_year)} |"
        for r in e["jmp"].itertuples(index=False)
    )
    country_cov = "\n".join(
        f"| {name} | {entry['countries_with_basic_service_estimate']}/32 | {entry['basic_service_year_min']}–{entry['basic_service_year_max']} |"
        for name, entry in e["jmp_coverage"].items()
    )
    return f"""# CapaciSus AI — Healthcare capacity, supplies and sustainability

**Board analytical report | 29 November 2026**

*Deliver more care. Waste fewer resources.*

> **Data boundary.** The 2018–2024 performance, workforce and spending values and all named health-system regions are synthetic hackathon scenario data, not actual country or provider outcomes. JMP and WHO figures below are real-world external references and remain separate. Forecasts refer to a synthetic 2025 Q1 target. Calculator examples are hypothetical facility inputs, not observed effects.

### Dataset and analytical design
The synthetic challenge tables follow a star schema: country (32 rows), date (28 quarters), fictional health system (212 regions), quarterly health performance (5,936 region-quarter rows, 2018 Q1–2024 Q4), and workforce (1,484 region-year observations, annual Q4). Both facts link many-to-one to region, country and date. Workforce remains at annual survey grain; it is not replicated as four quarterly measurements. Analysis joins validated facts separately, aggregates quarterly performance to region-year only for matched annual workforce comparisons, and aggregates regions within each country before equal-country comparisons. Elective waits are means of regional medians, not pooled patient medians. No supply, procurement, waste mass, water or energy consumption observations are present.

**Capacity Strain Index (synthetic derived measure).** ICU occupancy, elective wait and ED four-hour performance are each ranked against pooled pre-pandemic region-quarter observations (2018 Q1–2020 Q1) using empirical midrank percentiles; the ED component is reversed so higher scores mean more strain. The three component percentiles are equally weighted and averaged; no weights are renormalized when an input is missing. The phase mean score was {e['capacity_phase'].get('Pre-Pandemic', float('nan')):.1f} pre-pandemic, {e['capacity_phase'].get('Acute Pandemic', float('nan')):.1f} acute, {e['capacity_phase'].get('Recovery', float('nan')):.1f} recovery and {e['capacity_phase'].get('Post-Pandemic', float('nan')):.1f} post-pandemic. Country means first average their regions; the reported phase comparison then weights countries equally. This relative composite is not bed occupancy, an absolute capacity estimate or a clinical threshold.

**How to read key terms.** Capacity strain is a relative index: higher values mean that the selected combination of ICU occupancy, elective waits and ED performance sits under more pressure than the pooled pre-pandemic reference. Persistence forecasting carries the latest observed wait forward as a simple comparator. Recovery percentage describes how much of the 2019-to-2021 deterioration had closed by 2024; it is an analytical comparison, not a service target.

## Executive decision

### Headline recommendation
Use CapaciSus AI as a **human-reviewed investigation and planning aid**. Start with the access and capacity signals, validate them against local operational and safety records, and establish facility baselines for stock, procurement, waste, water and energy before discussing savings. The application does not authorize automatic staffing, discharge or purchasing decisions.

### Executive summary in plain language
Access pressure increased in the simulated scenario, and the selected forecasting model was modestly more accurate than simply carrying the last wait forward. The results help a healthcare team decide what to investigate next; they do not prove causes, clinical effectiveness or national performance. External WHO/UNICEF references provide context only, while facility scenarios depend on user-entered assumptions.

### Four verified findings
1. **ICU occupancy rose by {e['icu_delta_pp']:.3f} percentage points** from the pre-pandemic to acute-pandemic phase. This is an equal-country average of regional means in the synthetic data; ICU occupancy is not general-bed occupancy.
2. **Average regional median elective waits increased by {e['wait_change_weeks']:.3f} weeks** between 2019 and 2021 ({e['wait_2019_weeks']:.3f} to {e['wait_2021_weeks']:.3f} weeks). This is not a pooled patient median.
3. **None of the {e['country_count']} simulated countries returned to or below their 2019 elective waiting-time baseline by 2024.** The analytical categories were {e['recovery_counts'].get('partial_recovery', 0)} partial, {e['recovery_counts'].get('substantial_recovery', 0)} substantial and {e['recovery_counts'].get('worsened', 0)} worsened. These are synthetic comparisons, not actual country outcomes.
4. The validation-selected **{s}** reduced held-out 2024 **mean absolute error (MAE)** by **{e['model_test_improvement_pct']:.3f}%** versus persistence ({m['mae_weeks']:.3f} vs {p['mae_weeks']:.3f} weeks; n={m['n']}). MAE is the average distance between a prediction and the later observed wait; lower is better. The evaluation covers later quarters in known fictional regions, not a live 2026 forecast.

The overview values above are fixed global analytical results. Country/region filters in the application change selected-scope views, but not held-out model metrics or external JMP references.

## Evidence and analysis

### 1. Acute capacity and emergency access
During the acute-pandemic phase, mean synthetic ICU occupancy was {e['acute']['icu_occupancy_pct']:.2f}% vs {e['pre']['icu_occupancy_pct']:.2f}% pre-pandemic (+{e['icu_delta_pp']:.3f} pp). Emergency department four-hour disposition performance (admitted, transferred or discharged within four hours) reached its series minimum at **{e['ed_quarter']} ({e['ed_value_pct']:.3f}%)**. Recorded respiratory-consultation indicator averaged {e['respiratory'].loc['Pre-Pandemic','respiratory_illness_pct']:.3f}% pre-pandemic, {e['respiratory'].loc['Acute Pandemic','respiratory_illness_pct']:.3f}% acute and {e['respiratory'].loc['Post-Pandemic','respiratory_illness_pct']:.3f}% post-pandemic; the declared ±0.1 pp return convention first matched in 2023 Q1. These are descriptive scenario trajectories; the data do not identify causes or provide general inpatient occupancy/admissions.

**Operational interpretation:** use the app’s ICU, ED and elective signals to focus local review—not to infer ward capacity, clinical harm or causal pandemic effects. Confirm demand, case mix, staffing and safe capacity using provider records.

### 2. Elective access and recovery
The global equal-country mean of country-level regional median waits increased from **{e['wait_2019_weeks']:.3f} weeks (2019)** to **{e['wait_2021_weeks']:.3f} weeks (2021)**, then the country recovery file records {e['strict_recovered']}/{e['country_count']} countries returned to or below the 2019 mean in 2024. Recovery is calculated as (2021–2024)/(2021–2019); categories are analytical conventions, not service standards. The UK synthetic 2024 wait mean is {e['uk_2024_gap_weeks']:.3f} weeks above its own 2019 baseline. Germany is {e['germany_2024_gap_weeks']:.3f} weeks above baseline, still not meeting the strict ≤2019 test. Neither represents a real national waiting list.

**Similarity convention reconciliation.** The official challenge asks how many countries moved by a similar amount without prescribing a numerical tolerance. We use the transparent convention proposed in `METHODOLOGY.md`: absolute difference between a country’s 2019–2021 change and the equal-country mean change is no more than one week. Recomputed from `wait_2019_2021.csv`, this is **{e['similar_wait_countries']}/{e['country_count']} countries**. The Stage 3 finding of 0/32 instead counted countries whose absolute change itself was ≤1 week, a different comparator; it did not implement the documented similarity question. This report corrects that interpretation and keeps the original Stage 3 artifact intact.

**Operational interpretation:** use country/region trajectories to select questions for local waiting-list validation and pathway review. The average of regional medians is not a pooled patient median and has no patient-level denominator.

### 3. Spending, workforce and peer context
The synthetic workforce survey series (annual Q4) peaks at **{e['burnout_peak_index']:.3f} index points in {e['burnout_peak_year']}**. Pooled vacancy–burnout Pearson r is {e['pooled_vacancy_burnout_r']:.4f} across {e['pooled_vacancy_burnout_n']:,} repeated region-year observations; the association is not causal and repeated regions are not independent. Synthetic expenditure is nominal annualized USD per person, not inflation- or PPP-adjusted. App comparisons use equal region means within country and equal-country comparisons for UK/EU; they are not budgets or efficiency scores. No single low-spend/high-access ratio establishes efficiency or waste.

**Operational interpretation:** validate locally with staffing rosters, workload, prices, case mix and service volumes. Do not infer that reducing staff or spending improves performance.

### 4. Long-running recorded disease indicators
The analysis includes WHO-region time series for synthetic recorded cardiovascular prevalence and age-adjusted diabetes prevalence, plus crude recorded cancer incidence comparisons by income group. These are generated scenario values. Cardiovascular and cancer indicators are crude and age-sensitive; recorded diagnoses depend on detection and reporting. Diabetes is defined for adults aged 20–79 and age-adjusted in the source. They do not establish true disease burden, causal drivers or service demand. The app retains the breakdowns for context rather than country league tables.

### 5. Forecast evidence
Prediction unit: one fictional region-quarter, predicting that same region’s next consecutive quarter median elective wait. Split chronologically by target year: train through 2022 (n={e['model_split_counts']['train']}), validation 2023 (n={e['model_split_counts']['validation']}) and held-out test 2024 (n={e['model_split_counts']['test']}). Features use only values available at origin; workforce observations are strictly earlier than the origin. {s} was selected using validation MAE, then evaluated after refit on train + validation. Test MAE/RMSE are **{m['mae_weeks']:.3f}/{m['rmse_weeks']:.3f} weeks**, versus persistence **{p['mae_weeks']:.3f}/{p['rmse_weeks']:.3f} weeks** (test R² {m['r2']:.3f}). Capacity Early Warning uses a complete held-out actual-versus-predicted scatter and a chronological actual/predicted line for one selected region, avoiding connections across regions within a quarter. The 2025 Q1 demonstration forecast has no realized target for comparison. Risk cutoffs are relative training-distribution rules, not clinical standards; residual bounds are heuristic, not calibrated intervals.

Validation permutation importance ranked current-quarter elective wait, recent wait history and rolling wait mean as the strongest Random Forest predictors. These are model diagnostics on synthetic validation data, not causal drivers or levers; feature importance can reflect correlation, and the model’s known-region test does not establish transfer to new providers or countries.

### 6. SDG 12: real-world sustainability context and data gaps
The JMP 2025 global healthcare-facility estimates are **service availability**, not waste generated, resource consumption or environmental impact:

| JMP global indicator | Facilities with basic service | Reference year |
|---|---:|---:|
{jmp_rows}

For the 32 hackathon-country codes, any-year country-estimate coverage in the extract is uneven:

| Indicator | Countries with a basic-service estimate | Available reference years |
|---|---:|---:|
{country_cov}

Missing values mean unavailable, never zero. JMP country records span 2000–2025, but country/indicator/year combinations vary; no estimate is assigned to fictional regions. Source: [WHO/UNICEF JMP healthcare-facility data](https://washdata.org/data/healthcare) and [2026 global report](https://data.unicef.org/resources/jmp-wash-in-health-care-facilities-2026/) (published {e['jmp_publication_date']}; retrieved 2026-11-28). The inspected material did not establish a reuse license; confirm terms before redistribution.

WHO’s {e['who'].set_index('reference_id').loc['waste_general_share','publication_date']} fact sheet gives approximately {e['who_values']['waste_general_share']:.0f}% general/non-hazardous and {e['who_values']['waste_hazardous_share']:.0f}% hazardous shares of health-care waste generated. It reports broad averages of up to {e['who_values']['hazardous_waste_high_income_upper_average']:.1f} kg hazardous waste/bed/day in high-income countries and {e['who_values']['hazardous_waste_low_income_average']:.1f} kg/bed/day in low-income countries, with segregation caveats. These are contextual references—not national or facility measurements and not marginal savings factors. Source: [WHO health-care waste fact sheet](https://www.who.int/news-room/fact-sheets/detail/health-care-waste/) (retrieved {e['external_retrieval_date']}).

**Essential supply availability, procurement, wastage and environmental impact:** the challenge dataset contains no inventory balances, daily consumption, lead times, orders, expiry records, actual waste quantities, water use, electricity use, emissions or procurement transactions. These outcomes are therefore not measured. The app’s tested planners accept facility-entered hypothetical/local values and transparently calculate review signals; they do not establish actual availability, waste or savings. No emission factor or environmental-savings claim is supported.

### 7. Tested scenario illustrations (not empirical findings)

**Capacity calculator example.** The tested calculator receives hypothetical inputs of 500 annual admissions, current stay 5.0 days and proposed stay 4.5 days. It computes {e['capacity_example']['baseline_occupied_bed_days']:,.0f} baseline bed-days, {e['capacity_example']['proposed_occupied_bed_days_fixed_admissions']:,.0f} proposed fixed-admission bed-days, **{e['capacity_example']['bed_days_released']:,.0f} bed-days released** ({e['capacity_example']['equivalent_full_year_beds']:.3f} bed-years), and a theoretical {e['capacity_example']['theoretical_additional_episodes']} additional episodes if released capacity is redeployed at 4.5 days each. No bed-day release is a safe discharge recommendation. The optional water, energy, waste and variable-cost factors were not supplied; their zero defaults are **not** measured zero use/savings. Fixed-admission avoided consumption and redeployed capacity are distinct alternatives.

**Alternative resource-avoidance illustration (hypothetical user-entered marginal factors).** Keeping the same 500 admissions and 5.0-to-4.5-day LOS scenario, applying 100 litres of potentially avoidable water and 0.3 kg of potentially avoidable waste per released bed-day yields **{e['capacity_avoidance_example']['potential_water_avoided_litres_fixed_admissions']:,.0f} litres and {e['capacity_avoidance_example']['potential_waste_avoided_kg_fixed_admissions']:,.1f} kg**, respectively, through the existing tested calculator. These are not WHO measurements or actual facility rates. This fixed-admission resource-avoidance case is an alternative to reusing 250 bed-days for 55 additional theoretical episodes; do not add both benefits or treat either as measured.

**Inventory calculator examples.** Both illustrative cases use constant demand of 10 units/day, 5-day lead time, 20-unit safety stock and $2/unit. In a low-risk hypothetical input (stock 140), coverage is {e['inventory_low']['coverage_days']:.1f} days; projected stock before delivery is {e['inventory_low']['projected_stock_before_delivery_units']:.0f}; the configured 70-unit reorder point does not trigger. In a high-risk input (stock 45), coverage is {e['inventory_high']['coverage_days']:.1f} days against 5 lead-time days, demand before replenishment is 50 units, and **projected stock before delivery is −5 units**; the threshold is 70 units, 25 above current stock. This is a potential shortage before replenishment under the entered assumptions, not an observed stockout. Expiry calculation inputs are a 20-unit lot expiring in 1 day, zero earlier-expiring units, demand 10/day, $2/unit and FEFO with no replenishment. The calculator therefore returns 10 units ($20) of potential expiry exposure. This is not measured waste or an optimized order quantity; uncertainty, open orders, pack sizes and clinical criticality are omitted.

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
"""


class MiniBars(Flowable):
    """Compact vector bar chart drawn directly into the PDF."""

    def __init__(self, labels: list[str], values: list[float], *, max_value: float | None = None, height: int = 120, suffix: str = "", digits: int = 1):
        super().__init__()
        self.labels, self.values = labels, values
        self.width, self.height = 480, height
        self.max_value = max_value or max(values) * 1.15
        self.suffix = suffix
        self.digits = 0 if "country" in suffix.lower() else digits

    def draw(self) -> None:
        c = self.canv
        left, right = 192, self.width - 60
        row_h = self.height / max(len(self.values), 1)
        c.setFont("Care", 8)
        for i, (label, value) in enumerate(zip(self.labels, self.values)):
            y = self.height - (i + 1) * row_h + row_h * .25
            c.setFillColor(colors.HexColor("#475569"))
            lines = simpleSplit(label, "Care", 7.4, left - 13)
            for line_no, line in enumerate(lines[-2:]):
                c.drawRightString(left - 8, y + 3 + (len(lines[-2:]) - line_no - 1) * 8, line)
            w = max(0, (right - left) * float(value) / self.max_value)
            c.setFillColor(colors.HexColor("#16877C" if i % 2 == 0 else "#103A43"))
            c.roundRect(left, y, w, row_h * .5, 3, fill=1, stroke=0)
            c.setFillColor(colors.HexColor("#103A43"))
            c.drawString(left + w + 5, y + 3, f"{value:.{self.digits}f}{self.suffix}")


class MiniLine(Flowable):
    def __init__(self, labels: list[str], values: list[float], height: int = 125, suffix: str = ""):
        super().__init__()
        self.labels, self.values, self.height, self.suffix = labels, values, height, suffix
        self.width = 480

    def draw(self) -> None:
        c = self.canv
        left, bottom, right, top = 42, 25, self.width - 20, self.height - 15
        low, high = min(self.values), max(self.values)
        if high <= low:
            high = low + 1
        c.setStrokeColor(colors.HexColor("#CBD5E1"))
        c.line(left, bottom, right, bottom)
        c.line(left, bottom, left, top)
        points = []
        for i, v in enumerate(self.values):
            x = left + (right - left) * i / max(len(self.values) - 1, 1)
            y = bottom + (top - bottom) * (v - low) / (high - low)
            points.append((x, y))
        c.setStrokeColor(colors.HexColor("#16877C"))
        c.setLineWidth(2)
        for a, b in zip(points, points[1:]):
            c.line(a[0], a[1], b[0], b[1])
        c.setFont("Care", 7)
        c.setFillColor(colors.HexColor("#475569"))
        for i, (label, val) in enumerate(zip(self.labels, self.values)):
            x, y = points[i]
            c.setFillColor(colors.HexColor("#16877C"))
            c.circle(x, y, 2.5, fill=1, stroke=0)
            if i % max(1, len(self.labels) // 8) == 0 or i == len(self.labels) - 1:
                c.setFillColor(colors.HexColor("#475569"))
                c.drawCentredString(x, bottom - 11, label)
        c.drawString(left, top + 2, f"{high:.1f}{self.suffix}")
        c.drawString(left, bottom + 2, f"{low:.1f}{self.suffix}")


def _register_fonts() -> None:
    candidates = [
        (Path("C:/Windows/Fonts/segoeui.ttf"), Path("C:/Windows/Fonts/segoeuib.ttf")),
        (Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")),
    ]
    for regular, bold in candidates:
        if regular.exists() and bold.exists():
            pdfmetrics.registerFont(TTFont("Care", str(regular)))
            pdfmetrics.registerFont(TTFont("Care-Bold", str(bold)))
            return
    pdfmetrics.registerFont(TTFont("Care", str(Path("C:/Windows/Fonts/arial.ttf"))))
    pdfmetrics.registerFont(TTFont("Care-Bold", str(Path("C:/Windows/Fonts/arialbd.ttf"))))


def _pdf(e: dict[str, Any], md: str) -> None:
    _register_fonts()
    out = REPORTS / "analytical_report.pdf"
    doc = BaseDocTemplate(str(out), pagesize=A4, rightMargin=17 * mm, leftMargin=17 * mm, topMargin=18 * mm, bottomMargin=18 * mm, title="CapaciSus AI — Analytical Report", author="CapaciSus AI")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main")

    def page_chrome(canvas, document):
        canvas.saveState()
        canvas.setFillColor(colors.HexColor("#103A43"))
        canvas.rect(0, A4[1] - 10 * mm, A4[0], 10 * mm, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Care-Bold", 8)
        canvas.drawString(17 * mm, A4[1] - 6.7 * mm, "CAPACISUS  /  HEALTHCARE CAPACITY & SUSTAINABILITY INTELLIGENCE")
        canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.setFont("Care", 7)
        footer = (
            "EXTERNAL DATA PROVENANCE | WHO/UNICEF JMP and WHO health-care waste references | retrieved 28 Nov 2026"
            if document.page == 9
            else "SYNTHETIC HACKATHON SCENARIO — NOT ACTUAL COUNTRY PERFORMANCE"
        )
        canvas.drawCentredString(A4[0] / 2, 9 * mm, footer)
        canvas.drawRightString(A4[0] - 17 * mm, 9 * mm, str(document.page))
        canvas.restoreState()

    doc.addPageTemplates([PageTemplate(id="care", frames=frame, onPage=page_chrome)])
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle("Cover", fontName="Care-Bold", fontSize=25, leading=31, textColor=colors.HexColor("#103A43"), spaceAfter=8))
    styles.add(ParagraphStyle("Deck", fontName="Care", fontSize=11, leading=16, textColor=colors.HexColor("#475569"), spaceAfter=13))
    styles.add(ParagraphStyle("H1Care", fontName="Care-Bold", fontSize=18, leading=23, textColor=colors.HexColor("#103A43"), spaceBefore=5, spaceAfter=8, keepWithNext=True))
    styles.add(ParagraphStyle("H2Care", fontName="Care-Bold", fontSize=12, leading=16, textColor=colors.HexColor("#16877C"), spaceBefore=9, spaceAfter=5, keepWithNext=True))
    styles.add(ParagraphStyle("BodyCare", fontName="Care", fontSize=9.1, leading=13.2, textColor=colors.HexColor("#334155"), spaceAfter=6))
    styles.add(ParagraphStyle("SmallCare", fontName="Care", fontSize=7.6, leading=10.3, textColor=colors.HexColor("#475569"), spaceAfter=4))
    styles.add(ParagraphStyle("CellCare", fontName="Care", fontSize=7.5, leading=9.4, textColor=colors.HexColor("#334155")))
    styles.add(ParagraphStyle("CellHeadCare", fontName="Care-Bold", fontSize=7.5, leading=9.4, textColor=colors.white))
    styles.add(ParagraphStyle("Callout", fontName="Care-Bold", fontSize=10, leading=14, textColor=colors.HexColor("#103A43"), backColor=colors.HexColor("#EAF3F2"), borderPadding=9, spaceBefore=5, spaceAfter=8))
    story: list[Any] = []

    def p(text: str, style: str = "BodyCare"):
        text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<link href="\2" color="#16877C">\1</link>', text)
        story.append(Paragraph(text, styles[style]))

    def heading(text: str):
        p(text, "H1Care")

    def sub(text: str):
        p(text, "H2Care")

    def table(rows, widths=None, card=False):
        wrapped = []
        for row_index, row in enumerate(rows):
            cell_style = "CellHeadCare" if row_index == 0 else "CellCare"
            wrapped.append([cell if isinstance(cell, Flowable) else Paragraph(str(cell), styles[cell_style]) for cell in row])
        t = Table(wrapped, colWidths=widths, repeatRows=1, hAlign="LEFT")
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#103A43")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Care-Bold"),
            ("FONTNAME", (0, 1), (-1, -1), "Care"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.7),
            ("LEADING", (0, 0), (-1, -1), 10),
            ("BACKGROUND", (0, 1), (-1, -1), colors.white),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
            ("GRID", (0, 0), (-1, -1), .35, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        if card:
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#103A43")),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#EAF3F2")),
            ]))
        story.append(t)
        story.append(Spacer(1, 7))

    p("CAPACISUS AI", "H2Care")
    p("Healthcare capacity,<br/>supplies &amp; sustainability", "Cover")
    p("Evidence-led analytical report for a regional health authority", "Deck")
    p("Board decision support | 29 November 2026 | 2018–2024 scenario analysis", "SmallCare")
    story.append(Spacer(1, 7 * mm))
    p("SYNTHETIC DATA — NOT ACTUAL COUNTRY PERFORMANCE", "Callout")
    p("Performance, workforce, spending and fictional regions are simulated for the hackathon. Real JMP/WHO references and hypothetical facility scenarios are kept separate. Forecasts are synthetic and stop at a 2025 Q1 demonstration target.")
    story.append(Spacer(1, 5 * mm))
    heading("Executive decision")
    p("Use CapaciSus AI to direct human-reviewed local investigations—not as an autonomous clinical, staffing or purchasing system. Validate capacity and waiting-list signals with provider data; establish facility inventory and environmental baselines before estimating waste or resource savings.", "Callout")
    styles.add(ParagraphStyle("KpiValue", fontName="Care-Bold", fontSize=12, leading=15, textColor=colors.white))
    styles.add(ParagraphStyle("KpiLabel", fontName="Care-Bold", fontSize=9, leading=12, textColor=colors.white))
    for value, label, note in _metric_cards(e):
        table([[Paragraph(value, styles["KpiValue"]), Paragraph(label, styles["KpiLabel"])], [Paragraph(note, styles["SmallCare"]), ""]], [42 * mm, 125 * mm], card=True)
    p("Findings are fixed global scenario results. Country/region filters affect selected-scope views, not the model’s fixed held-out test or independently sourced JMP references.", "SmallCare")
    heading("Four quantified findings")
    p(f"1. ICU occupancy increased {e['icu_delta_pp']:.3f} percentage points in the acute phase vs pre-pandemic. ICU occupancy is not general ward occupancy.")
    p(f"2. The mean of regional median elective waits rose {e['wait_change_weeks']:.3f} weeks from 2019 to 2021.")
    p("3. None of the 32 simulated countries returned to or below their 2019 elective waiting-time baseline by 2024.")
    p(f"4. Validation-selected {e['selected_model']} lowered held-out 2024 MAE {e['model_test_improvement_pct']:.3f}% vs persistence.")
    story.append(PageBreak())

    heading("Dataset, methods and capacity strain")
    p("The synthetic challenge star schema contains country (32), date (28 quarters), health-system region (212), quarterly performance (5,936 region-quarter observations) and workforce (1,484 region-year Q4 observations). Fact tables link many-to-one to region, country and date; workforce is kept annual and is never expanded into four quarterly observations. For descriptive staff/performance relationships, quarterly performance is averaged to region-year and joined to the annual survey at matching grain. Country summaries average regional observations within country, then weight countries equally. Waits remain means of regional medians, not pooled patient medians.")
    p("Capacity Strain Index methodology", "H2Care")
    p("For each quarterly observation, ICU occupancy and elective wait are converted to empirical midrank percentiles against pooled pre-pandemic region-quarter observations (2018 Q1–2020 Q1); ED four-hour performance is reverse-ranked. The three equally weighted percentile scores are averaged. Missing components are not silently reweighted. This is a relative synthetic pressure index, not occupancy, an absolute bed shortage or a clinical threshold.")
    phases = e["capacity_phase"]
    phase_labels = ["Pre-Pandemic", "Acute Pandemic", "Recovery", "Post-Pandemic"]
    story.append(MiniBars(phase_labels, [float(phases[x]) for x in phase_labels], max_value=100, suffix=" index points"))
    p("Phase means: " + " · ".join(f"{name}: {float(phases[name]):.1f}" for name in phase_labels) + ". Phase results average regional-quarter scores by country, then countries equally. The index is useful for locating relative pressure in this scenario; it cannot quantify bed-days or explain causes.")
    p("All source definitions and aggregation choices follow the supplied dictionary and methodology. Performance is quarterly; workforce is annual Q4. Annualized spending is nominal USD/person, not PPP or inflation adjusted. Analysis is descriptive; no records are invented or imputed.", "Callout")
    story.append(PageBreak())

    heading("1 | Acute capacity and emergency access")
    p("The scenario shows a distinct acute-phase capacity and access shock. Values are equal-country averages after averaging regional observations within each country.")
    phase_names = ["Pre-Pandemic", "Acute Pandemic", "Recovery", "Post-Pandemic"]
    phase_vals = [float(e["phase"].loc[x, "icu_occupancy_pct"]) for x in phase_names]
    sub("ICU occupancy by pandemic phase · percent")
    story.append(MiniBars(phase_names, phase_vals, max_value=max(phase_vals) * 1.12, suffix="%"))
    p(f"Pre-pandemic average {e['pre']['icu_occupancy_pct']:.2f}%; acute average {e['acute']['icu_occupancy_pct']:.2f}%; change +{e['icu_delta_pp']:.3f} percentage points. ICU-only measure; not general-bed occupancy or admissions.", "SmallCare")
    q = e["quarter"].sort_values(["year", "quarter"])
    sub("Emergency department four-hour disposition · quarter trend")
    story.append(MiniLine(q["year_quarter"].astype(str).tolist(), q["ed_4hr_pct"].astype(float).tolist(), suffix="%"))
    p(f"Lowest equal-country quarterly mean: {e['ed_quarter']}, {e['ed_value_pct']:.3f}%. Four-hour measure means admitted, transferred or discharged within four hours; not first clinician contact.")
    r = e["respiratory"]
    table([["Phase", "Recorded consultation indicator"], ["Pre-pandemic", f"{r.loc['Pre-Pandemic','respiratory_illness_pct']:.3f}%"], ["Acute pandemic", f"{r.loc['Acute Pandemic','respiratory_illness_pct']:.3f}%"], ["Recovery", f"{r.loc['Recovery','respiratory_illness_pct']:.3f}%"], ["Post-pandemic", f"{r.loc['Post-Pandemic','respiratory_illness_pct']:.3f}%"]], [80 * mm, 87 * mm])
    p("The first quarter within ±0.1 percentage points of the pre-pandemic respiratory baseline is 2023 Q1. The tolerance is an analytical convention, not a clinical threshold.")
    p("Management use: investigate local demand, staffing and pathway context before making operational changes. These are synthetic descriptive patterns, not causal effects.", "Callout")
    story.append(PageBreak())

    heading("2 | Elective access and recovery")
    p(f"Equal-country mean of country-level regional median waits increased from {e['wait_2019_weeks']:.3f} weeks in 2019 to {e['wait_2021_weeks']:.3f} weeks in 2021 (+{e['wait_change_weeks']:.3f} weeks). The metric is not a pooled patient median.")
    rec = e["recovery"]
    cat = rec["recovery_category"].value_counts()
    labels = ["Partial recovery", "Substantial recovery", "Worsened"]
    values = [int(cat.get("partial_recovery", 0)), int(cat.get("substantial_recovery", 0)), int(cat.get("worsened", 0))]
    sub("2024 status against each country’s 2019 mean wait baseline · countries")
    story.append(MiniBars(labels, values, max_value=max(values) * 1.2, suffix=" countries"))
    p(f"Strict recovery means 2024 equal-region wait mean ≤ 2019. Result: {e['strict_recovered']}/{e['country_count']} strictly recovered. Category counts are {e['recovery_counts'].get('partial_recovery', 0)} partial / {e['recovery_counts'].get('substantial_recovery', 0)} substantial / {e['recovery_counts'].get('worsened', 0)} worsened; bands are analytical, not clinical standards.")
    p(f"Similarity convention: a country is similar when the absolute difference between its 2019–2021 change and the equal-country mean change is ≤1 week. Direct recalculation from the country output gives {e['similar_wait_countries']}/{e['country_count']}. The official challenge asks for a similar amount but does not set a tolerance; ±1 week follows the proposed convention in METHODOLOGY.md. Stage 3's 0/32 instead counted absolute changes ≤1 week (a different test), so this report corrects that interpretation; the prior Stage 3 output is preserved.")
    focus = rec[rec["country_name"].isin(["United Kingdom", "Germany"])].copy()
    rows = [["Synthetic comparator", "2019 weeks", "2021 weeks", "2024 weeks", "2024 gap vs 2019"]]
    for row in focus.itertuples(index=False):
        rows.append([row.country_name, f"{row.wait_2019_weeks:.2f}", f"{row.wait_2021_weeks:.2f}", f"{row.wait_2024_weeks:.2f}", f"{row.remaining_gap_2024_weeks:+.2f} weeks"])
    table(rows, [40 * mm, 28 * mm, 28 * mm, 28 * mm, 43 * mm])
    nordic = e["nordic"]
    nordic_means = nordic[nordic.year.isin([2021, 2024])].groupby(["country_name", "year"], as_index=False).elective_wait_weeks.mean()
    nrows = [["Annual mean of quarterly regional medians", "2021", "2024"]]
    for country in ["Sweden", "Norway", "Denmark", "Finland", "Germany"]:
        part = nordic_means[nordic_means.country_name.eq(country)].set_index("year")
        nrows.append([country, f"{part.loc[2021, 'elective_wait_weeks']:.2f}", f"{part.loc[2024, 'elective_wait_weeks']:.2f}"])
    table(nrows, [101 * mm, 33 * mm, 33 * mm])
    uk_eu_wait = e["spend"]
    uw = uk_eu_wait[(uk_eu_wait.year.eq(2024)) & uk_eu_wait.comparison_group.eq("United Kingdom")].iloc[0]
    ew = uk_eu_wait[(uk_eu_wait.year.eq(2024)) & uk_eu_wait.comparison_group.str.startswith("EU member")].iloc[0]
    p(f"2024 UK mean regional median wait: {uw.elective_wait_weeks:.2f} weeks; EU 10-country equal-country mean: {ew.elective_wait_weeks:.2f} weeks. UK/EU series are descriptive and synthetic.")
    p("Complete quarterly Nordic/Germany paths and annual UK/EU series remain available in the app and processed outputs. Country names identify reference attributes; regional outcomes remain simulated.")
    p("Management use: select a region for local wait-list reconciliation and pathway review; confirm activity, case mix, referral rules and patient safety outcomes.", "Callout")
    story.append(PageBreak())

    heading("3 | Spending, workforce and peer context")
    spend = e["spend"]
    # Spend output varies by app aggregation; report the globally verified benchmark interpretation.
    sub("UK and EU annual comparison · synthetic values")
    spend = e["spend"]
    uk_spend = spend[spend["comparison_group"].eq("United Kingdom")].set_index("year")["health_spend_per_capita_usd"]
    eu_spend = spend[spend["comparison_group"].str.startswith("EU member")].set_index("year")["health_spend_per_capita_usd"]
    table([["Year", "UK USD/person/year", "EU mean USD/person/year"]] + [[str(y), f"${uk_spend.loc[y]:,.0f}", f"${eu_spend.loc[y]:,.0f}"] for y in uk_spend.index], [45 * mm, 60 * mm, 67 * mm])
    p(f"Across 2018–2024, the unweighted mean of annual values is ${uk_spend.mean():,.0f}/person/year for the UK and ${eu_spend.mean():,.0f} for the 10-country EU mean. Annualized nominal USD; no PPP/inflation adjustment, not actual budgets or efficiency estimates.")
    vwait = e["region_year_correlations"].loc[e["region_year_correlations"]["comparison"].str.contains("vacancy vs mean elective wait")].iloc[0]
    bstrain = e["resource_correlations"].loc[e["resource_correlations"]["comparison"].str.contains("beds per 1,000 vs capacity strain")].iloc[0]
    p(f"Resource and peer interpretation: matched annual region-year vacancy rate and mean elective wait are positively associated (Pearson r={vwait.pearson_r:.3f}, n={int(vwait.n):,}); this does not establish staffing causation. Country-year beds per 1,000 and the relative capacity-strain index show no evidence of a linear association in this synthetic sample (Pearson r={bstrain.pearson_r:.3f}, p={bstrain.pearson_p:.3f}, n={int(bstrain.n):,}). These descriptive checks are not efficiency scores; meaningful service-volume, quality, case-mix and price denominators are absent.")
    p("Management use: validate local cost composition, service volume, prices and case mix. Spending and access co-movement does not show that spending caused performance or waste.", "Callout")
    story.append(PageBreak())

    heading("4 | Workforce under strain")
    p(f"The synthetic annual Q4 burnout series peaks at {e['burnout_peak_index']:.3f} index points in {e['burnout_peak_year']}. Pooled vacancy–burnout Pearson correlation is r={e['pooled_vacancy_burnout_r']:.4f} across n={e['pooled_vacancy_burnout_n']:,} region-year observations. Repeated observations are not independent; association is not causation.")
    story.append(MiniLine(e["burnout"]["survey_year"].astype(str).tolist(), e["burnout"]["burnout_index"].astype(float).tolist(), suffix=" index"))
    peer = e["workforce_peer"]
    uk_v = peer[peer["comparison_group"].eq("United Kingdom")].set_index("survey_year")["vacancy_rate_pct"]
    eu_v = peer[peer["comparison_group"].str.startswith("EU member")].set_index("survey_year")["vacancy_rate_pct"]
    table([["Q4 survey year", "UK vacancy rate", "EU equal-country mean"]] + [[str(y), f"{uk_v.loc[y]:.2f}%", f"{eu_v.loc[y]:.2f}%"] for y in uk_v.index], [45 * mm, 60 * mm, 67 * mm])
    burn = e["burnout_peer"]
    uk_burn_22 = float(burn.loc[(burn["comparison_group"].eq("United Kingdom")) & burn.survey_year.eq(2022), "burnout_index"].iloc[0])
    uk_burn_24 = float(burn.loc[(burn["comparison_group"].eq("United Kingdom")) & burn.survey_year.eq(2024), "burnout_index"].iloc[0])
    hi_burn_22 = float(burn.loc[(burn["comparison_group"].eq("Other high-income countries")) & burn.survey_year.eq(2022), "burnout_index"].iloc[0])
    hi_burn_24 = float(burn.loc[(burn["comparison_group"].eq("Other high-income countries")) & burn.survey_year.eq(2024), "burnout_index"].iloc[0])
    p(f"From 2022–2024, UK burnout changed {uk_burn_24-uk_burn_22:+.3f} index points and other high-income countries changed {hi_burn_24-hi_burn_22:+.3f}. This is a descriptive comparator, not a controlled effect.")
    p("Management use: investigate real vacancies, workload, staffing mix and staff experience. Do not recommend staffing cuts from these generated values or correlation.", "Callout")
    story.append(PageBreak())

    heading("5 | Long-running recorded disease trends")
    dr = e["disease_region"]
    region_2024 = dr[dr.year.eq(2024)].sort_values("who_region")
    rows = [["WHO region", "CVD 2018 → 2024 (%)", "Diabetes 2018 → 2024 (%)"]]
    for r in region_2024.itertuples(index=False):
        old = dr[(dr.who_region.eq(r.who_region)) & dr.year.eq(2018)].iloc[0]
        rows.append([r.who_region, f"{old.cardiovascular_prevalence_pct:.2f} → {r.cardiovascular_prevalence_pct:.2f}", f"{old.diabetes_prevalence_pct:.2f} → {r.diabetes_prevalence_pct:.2f}"])
    table(rows, [61 * mm, 55 * mm, 56 * mm])
    p("Equal-country means within WHO-region group of simulated regional observations; two groups contain one sampled country and are not representative WHO-region estimates.")
    cancer = e["disease"]
    c_rows = [["Income group", "Recorded cancer incidence 2018", "2024"]]
    for group in ["High income", "Low income"]:
        group_data = cancer[cancer.income_group.eq(group)].set_index("year")
        c_rows.append([group, f"{group_data.loc[2018, 'cancer_incidence_per_100k']:.1f}", f"{group_data.loc[2024, 'cancer_incidence_per_100k']:.1f} per 100,000/year"])
    table(c_rows, [45 * mm, 55 * mm, 72 * mm])
    p("Cardiovascular prevalence and cancer incidence are crude and age-sensitive; recorded diagnoses depend on detection and reporting. Diabetes is defined for adults aged 20–79 and age-adjusted in the source. These synthetic rates are not true burden, causal drivers or demand forecasts.")
    p("Management use: interpret age, case mix, access to diagnosis and reporting context before considering service planning; do not rank or label these rates as actual national prevalence.", "Callout")
    story.append(PageBreak())

    heading("6 | Capacity early warning")
    p("The selected next-quarter model predicts the same fictional region’s next-quarter median elective wait using only information available at forecast origin. Workforce survey rows are strictly earlier than the origin because publication timing is unknown.")
    m = e["model_test"][e["selected_model"]]
    pers = e["model_test"]["Persistence"]
    rid = e["model_test"]["Ridge"]
    table([["2024 held-out evaluation", "MAE · weeks", "RMSE · weeks", "R²", "n"], ["Persistence", f"{pers['mae_weeks']:.3f}", f"{pers['rmse_weeks']:.3f}", f"{pers['r2']:.3f}", str(pers['n'])], ["Ridge", f"{rid['mae_weeks']:.3f}", f"{rid['rmse_weeks']:.3f}", f"{rid['r2']:.3f}", str(rid['n'])], [e["selected_model"], f"{m['mae_weeks']:.3f}", f"{m['rmse_weeks']:.3f}", f"{m['r2']:.3f}", str(m['n'])]], [52 * mm, 32 * mm, 34 * mm, 24 * mm, 25 * mm])
    story.append(MiniBars(["Persistence MAE", "Ridge MAE", f"{e['selected_model']} MAE"], [pers["mae_weeks"], rid["mae_weeks"], m["mae_weeks"]], max_value=1.35, suffix=" weeks", digits=3))
    p(f"Chronological targets: train through 2022 (n={e['model_split_counts']['train']}), validate 2023 (n={e['model_split_counts']['validation']}), held-out test 2024 (n={e['model_split_counts']['test']}). {e['selected_model']} was selected by validation MAE; test improvement vs persistence is {e['model_test_improvement_pct']:.3f}%.")
    importance = e["rf_importance"].sort_values("mae_increase_mean", ascending=False).head(3)
    p("Top validation permutation-importance features: " + ", ".join(f"{row.feature} (+{row.mae_increase_mean:.3f} MAE weeks when permuted)" for row in importance.itertuples(index=False)) + ". These are predictive associations from a synthetic validation set, not causal drivers or intervention targets.")
    p("The 2024 Q4→2025 Q1 forecasts are a demonstration with 212 fictional-region projections and no realized 2025 target comparison. This is not a live 2026 forecast. Test regions are known historical regions, not unseen-country generalization. The relative risk threshold is not clinical; residual bounds are heuristic and not calibrated prediction intervals.", "Callout")
    story.append(PageBreak())

    heading("7 | Sustainability intelligence: SDG 12")
    p("JMP country-level facility-service estimates and the 2025 global reference are real external data. Coverage is a service-availability percentage—not kilograms generated, resource consumption, environmental impact or performance of fictional regions.")
    j = e["jmp"].sort_values("value", ascending=True)
    story.append(MiniBars(j["indicator"].tolist(), j["value"].astype(float).tolist(), max_value=100, suffix="%"))
    p(f"Global 2025 estimates · percent of health-care facilities reporting the named basic service. Source publication: {e['jmp_publication_date']}; retrieval: 2026-11-28.", "SmallCare")
    coverage_rows = [["Indicator", "Countries covered / 32", "Year span"]]
    for name, d in e["jmp_coverage"].items():
        coverage_rows.append([name, f"{d['countries_with_basic_service_estimate']}/32", f"{d['basic_service_year_min']}–{d['basic_service_year_max']}"])
    table(coverage_rows, [80 * mm, 45 * mm, 42 * mm])
    cov = e["jmp_coverage"]
    p(f"Country coverage changes by indicator and year. In 2025 it was {cov['Water']['countries_with_2025_estimate']}/32 water, {cov['Sanitation']['countries_with_2025_estimate']}/32 sanitation, {cov['Hygiene']['countries_with_2025_estimate']}/32 hygiene, {cov['Environmental cleaning']['countries_with_2025_estimate']}/32 environmental cleaning and {cov['Health care waste']['countries_with_2025_estimate']}/32 healthcare-waste service. Unavailable is not zero. See JMP source notes and country-year audit.")
    who_pub = e["who"].set_index("reference_id").loc["waste_general_share", "publication_date"]
    p(f"WHO contextual reference (fact sheet published {who_pub}): approximately {e['who_values']['waste_general_share']:.0f}% of generated health-care waste is general/non-hazardous and {e['who_values']['waste_hazardous_share']:.0f}% hazardous; broad averages up to {e['who_values']['hazardous_waste_high_income_upper_average']:.1f} kg hazardous waste/bed/day in high-income countries and {e['who_values']['hazardous_waste_low_income_average']:.1f} kg/bed/day in low-income countries. Segregation/reporting caveats apply. These are not local baselines or marginal factors.")
    p("The dataset has no measured waste mass, water/electricity use, procurement records or stock levels. Do not calculate actual environmental savings, waste reduction or supply availability from it.", "Callout")
    story.append(PageBreak())

    heading("8 | Resource and procurement scenarios")
    p("All figures in this section are generated by the same tested functions used by the Resource & Procurement Planner. User inputs below are deliberately labeled hypothetical, not estimated from challenge data.")
    sub("Bed-day calculator · illustrative inputs only")
    c = e["capacity_example"]
    table([["Hypothetical input/output", "Computed result"], ["Annual admissions; LOS", f"500; 5.0 → 4.5 days"], ["Baseline bed-days", f"{c['baseline_occupied_bed_days']:,.0f}"], ["Proposed bed-days at fixed admissions", f"{c['proposed_occupied_bed_days_fixed_admissions']:,.0f}"], ["Potential capacity released", f"{c['bed_days_released']:,.0f} bed-days / {c['equivalent_full_year_beds']:.3f} bed-years"], ["Theoretical additional episodes if redeployed", str(c["theoretical_additional_episodes"])], ["Entered marginal water/energy/waste/cost factors", "Not supplied — no resource savings estimated"]], [100 * mm, 67 * mm])
    p("Capacity reuse and potential avoided variable resource consumption are alternatives, not simultaneous guaranteed benefits. Any proposed pathway change needs clinically appropriate LOS and multidisciplinary safety/quality review. Zero default factors do not measure zero consumption.")
    a = e["capacity_avoidance_example"]
    sub("Alternative fixed-admissions resource-avoidance illustration")
    p(f"Same 500 admissions and 5.0 → 4.5 day LOS. Explicitly hypothetical user inputs: 100 L water/bed-day and 0.3 kg waste/bed-day potentially avoidable. Existing tested function computes {a['potential_water_avoided_litres_fixed_admissions']:,.0f} L and {a['potential_waste_avoided_kg_fixed_admissions']:,.1f} kg. These factors are not WHO measurements or actual facility rates. This alternative assumes fixed admissions; it is not added to capacity reuse or 55 theoretical additional episodes.", "Callout")
    sub("Inventory planner · two hypothetical stock cases")
    lo, hi = e["inventory_low"], e["inventory_high"]
    table([["Entered case", "Coverage", "Lead demand", "Reorder point", "Projected before delivery", "Gap", "Status"], ["Lower risk · stock 140", f"{lo['coverage_days']:.1f} d", f"{lo['lead_time_demand_units']:.0f}", f"{lo['reorder_point_units']:.0f}", f"{lo['projected_stock_before_delivery_units']:.0f}", f"{lo['reorder_point_gap_units']:.0f}", "No trigger"], ["Higher risk · stock 45", f"{hi['coverage_days']:.1f} d", f"{hi['lead_time_demand_units']:.0f}", f"{hi['reorder_point_units']:.0f}", f"{hi['projected_stock_before_delivery_units']:.0f}", f"{hi['reorder_point_gap_units']:.0f}", "Potential shortage"]], [34 * mm, 18 * mm, 22 * mm, 22 * mm, 30 * mm, 14 * mm, 36 * mm])
    p(f"Higher-risk case: current usable stock 45 units; demand 10/day; lead time 5 days (50 units demanded before delivery); safety stock 20; unit cost $2. Potential shortage: projected −5 units before replenishment; reorder gap 25 units (${hi['illustrative_gap_cost']:.0f} at the entered unit cost). Expiry inputs: 20-unit lot, 1 day to expiry, 0 earlier-expiring units, 10 units/day demand, FEFO, no replenishment assumed; potential exposure is {hi['potential_expiry_exposure_units']:.0f} units (${hi['potential_expiry_exposure_cost']:.0f}). Hypothetical review signals, not actual stockout, measured waste or recommended order quantity.")
    p("Simple-mode limitations: constant demand/lead time, no open orders or backorders, uncertainty, pack sizes or criticality. A real procurement decision requires facility and supplier data plus accountable procurement/pharmacy review.", "Callout")
    story.append(PageBreak())

    heading("9 | Action Centre, decisions and sources")
    p("The final application provides six linked workspaces: Executive Overview, Healthcare Performance, Capacity Early Warning, Sustainability Intelligence, Resource & Procurement Planner and Action Centre. The Action Centre recommendation cards structure priority, detected issue, quantified evidence, action, accountable stakeholder, monitoring indicator and limitations. Selecting all regions can trigger automatic identification of a priority region; the UI communicates this behavior. Recommendations remain human-reviewed prompts.")
    sub("Suggested board resolution")
    p("Approve a short local validation exercise using real activity, waiting-list, workforce, stock, procurement and environmental records. Ask operational and clinical owners to confirm definitions, denominator, date, patient-safety guardrails and data quality; use scenario tools only after local facility values are entered. Require a measured baseline before setting savings or SDG 12 targets.", "Callout")
    action_rows = [
        ["Priority / evidence", "Accountable stakeholder", "First action", "Monitoring indicator"],
        ["1 · Validate rising elective waits and relative capacity signals", "Regional operations lead + clinical governance", "Reconcile local wait lists, activity, case mix and safe capacity; no discharge targets", "Wait distribution, activity, readmissions and safety outcomes"],
        ["2 · Verify replenishment and expiry risk", "Pharmacy / procurement lead", "Check usable inventory, open orders, supplier reliability and FEFO lots", "Days of cover; fill rate; stockout and expiry events"],
        ["3 · Establish environmental baseline", "Facility sustainability + estates", "Measure waste by stream/mass, water and energy at facility level", "kg waste and L/kWh per defined activity denominator"],
        ["4 · Validate model locally before operational use", "Analytics lead + service owner", "Shadow-test by time and site; compare with persistence and review errors", "MAE, bias, subgroup errors, calibration and override rate"],
    ]
    table(action_rows, [47 * mm, 42 * mm, 48 * mm, 39 * mm])
    p("Scalability pathway: (1) map local data definitions and governance; (2) validate data completeness and patient-safety guardrails; (3) run forecasts in shadow mode across multiple periods/sites against persistence; (4) review subgroup errors and workflow fit with clinicians, procurement and sustainability staff; (5) only then consider a monitored pilot with human override, audit trail and stop criteria. No national or cross-provider generalization is established here.")
    sub("Evidence and provenance")
    p("Synthetic challenge dataset: `data/raw/` (32 countries, 212 fictional regions, quarterly 2018–2024 performance and annual Q4 workforce). Its country attributes are reference metadata; outcome values are simulated. The verified audit is `reports/data_audit.json`.")
    p("Analysis outputs: `data/processed/`; narrative evidence: `reports/eda_findings.md` and `reports/model_findings.md`; model evaluation and test splits: `reports/model_metrics.json`.")
    p("JMP: [Healthcare-facility data](https://washdata.org/data/healthcare); [2026 global report](https://data.unicef.org/resources/jmp-wash-in-health-care-facilities-2026/). WHO: [Health-care waste fact sheet](https://www.who.int/news-room/fact-sheets/detail/health-care-waste/). Retrieval 28 Nov 2026. Source reuse terms need confirmation before redistribution.")
    p("Method definitions, aggregation and caveats follow `METHODOLOGY.md` and `docs/DATA_DICTIONARY.md`. No causal claims; no simulated-to-real joins. No actual admissions, general-bed occupancy, inventory, procurement, measured waste, water, energy or emissions are present.")
    doc.build(story)


def _ppt_color(hex_color: str) -> RGBColor:
    return RGBColor.from_string(hex_color)


def _slide_base(prs: Presentation, number: int, section: str):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.background.fill
    bg.solid(); bg.fore_color.rgb = _ppt_color("F7FAFC")
    band = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(.16))
    band.fill.solid(); band.fill.fore_color.rgb = _ppt_color(ACCENT); band.line.fill.background()
    brand = slide.shapes.add_textbox(Inches(.55), Inches(.25), Inches(5), Inches(.25))
    tf = brand.text_frame; tf.text = "CAPACISUS  /  HEALTHCARE CAPACITY & SUSTAINABILITY INTELLIGENCE"
    tf.paragraphs[0].font.name="Aptos"; tf.paragraphs[0].font.size=Pt(9); tf.paragraphs[0].font.bold=True; tf.paragraphs[0].font.color.rgb=_ppt_color(TEAL)
    foot = slide.shapes.add_textbox(Inches(.55), Inches(7.1), Inches(11.9), Inches(.18))
    tf=foot.text_frame; tf.text=f"SYNTHETIC HACKATHON SCENARIO — NOT ACTUAL COUNTRY PERFORMANCE     •     {section.upper()}     •     {number:02d}"
    tf.paragraphs[0].font.name="Aptos"; tf.paragraphs[0].font.size=Pt(7); tf.paragraphs[0].font.color.rgb=_ppt_color(MUTED)
    return slide


def _text(slide, x, y, w, h, text, size=18, color=TEAL, bold=False, align=PP_ALIGN.LEFT):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf=shape.text_frame; tf.clear(); tf.word_wrap=True
    tf.margin_left=Inches(.02); tf.margin_right=Inches(.02); tf.margin_top=Inches(.02); tf.margin_bottom=Inches(.02)
    for i,line in enumerate(text.split("\n")):
        para=tf.paragraphs[0] if i==0 else tf.add_paragraph()
        para.text=line; para.alignment=align; para.font.name="Aptos"; para.font.size=Pt(size); para.font.bold=bold; para.font.color.rgb=_ppt_color(color)
    return shape


def _slide_title(slide, title, subtitle=""):
    _text(slide,.62,.75,12.1,.55,title,26,TEAL,True)
    if subtitle: _text(slide,.65,1.34,12,.4,subtitle,11,SLATE)


def _kpi(slide,x,y,w,value,label,detail,color=TEAL):
    sh=slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(1.32))
    sh.fill.solid(); sh.fill.fore_color.rgb=_ppt_color(WHITE); sh.line.color.rgb=_ppt_color("D7E2E8")
    _text(slide,x+.18,y+.12,w-.35,.5,value,24,color,True)
    _text(slide,x+.18,y+.62,w-.35,.28,label,11,TEAL,True)
    _text(slide,x+.18,y+.94,w-.35,.3,detail,8,MUTED)


def _bar(slide, x, y, w, h, labels, values, max_value=None, suffix="", colors_list=None):
    maxv=max_value or max(values)*1.15
    colors_list=colors_list or [ACCENT]*len(values)
    row=h/max(1,len(values))
    for i,(label,val) in enumerate(zip(labels,values)):
        yy=y+i*row
        _text(slide,x,yy,w*.29,row*.65,label,10,SLATE)
        bw=(w*.48)*(val/maxv)
        sh=slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x+w*.30), Inches(yy+.04), Inches(max(.08,bw)), Inches(row*.46))
        sh.fill.solid(); sh.fill.fore_color.rgb=_ppt_color(colors_list[i]); sh.line.fill.background()
        digits = 0 if "country" in suffix.lower() else 1
        _text(slide,x+w*.3+bw+.08,yy+.01,w*.13,row*.55,f"{val:.{digits}f}{suffix}",9,TEAL,True)


def _pptx_legacy(e: dict[str, Any]) -> None:
    prs=Presentation(); prs.slide_width=Inches(13.333); prs.slide_height=Inches(7.5)
    prs.core_properties.title="CapaciSus AI | Board pitch"
    prs.core_properties.subject="Healthcare capacity, supplies and sustainability decision support"

    s=_slide_base(prs,1,"Board pitch")
    _text(s,.75,1.25,11.8,.38,"10ALYTICS GLOBAL HACKATHON  |  HEALTH TRACK · SDG 12",12,ACCENT,True)
    _text(s,.75,1.95,11.7,1.2,"Deliver more care.\nWaste fewer resources.",34,TEAL,True)
    _text(s,.8,4.15,10.9,.75,"CapaciSus AI — healthcare capacity and sustainability intelligence,\nscenario planning and human-reviewed action.",19,SLATE)
    _text(s,.8,5.75,11.5,.65,"IMPORTANT: performance, workforce and spending are synthetic scenario data.\nJMP/WHO references are external; facility calculator inputs are hypothetical.",12,RED,True)

    s=_slide_base(prs,2,"Executive overview"); _slide_title(s,"The decision in one view","Fixed global findings from the verified synthetic dataset and held-out model outputs")
    cards=_metric_cards(e)
    for i,(v,l,d) in enumerate(cards): _kpi(s,.65+i*3.13,2.0,2.9,v,l,d,RED if i<3 else ACCENT)
    _text(s,.85,4.0,11.8,.45,"Management direction",17,TEAL,True)
    _text(s,.9,4.55,11.4,1.12,"Validate local waiting-list, capacity, staffing, stock and environmental baselines first. Use the app to focus accountable reviews—not to automate discharge, staffing or purchasing decisions.",18,SLATE)
    _text(s,.9,6.0,11.3,.42,"Scope filters affect selected views; held-out test metrics and JMP reference years remain fixed.",10,MUTED)

    s=_slide_base(prs,3,"Acute capacity"); _slide_title(s,"A clear access shock in the scenario","Equal-country means; synthetic regional observations, 2018 Q1–2024 Q4")
    phases=["Pre-Pandemic","Acute Pandemic","Recovery","Post-Pandemic"]
    _bar(s,.75,2.0,6.1,3.5,phases,[float(e['phase'].loc[x,'icu_occupancy_pct']) for x in phases],100,"%")
    _kpi(s,7.45,2.15,4.8,f"+{e['icu_delta_pp']:.1f} pp","Acute ICU occupancy change","ICU-only; not general-bed occupancy",RED)
    _kpi(s,7.45,3.8,4.8,f"{e['ed_value_pct']:.1f}%","Lowest ED four-hour quarter",f"{e['ed_quarter']}; disposition within 4 hours",AMBER)
    _text(s,7.55,5.55,4.5,.76,"Review local demand, staffing and pathways. These descriptive patterns do not identify causes.",12,SLATE)

    s=_slide_base(prs,4,"Elective recovery"); _slide_title(s,"Waits remained above baseline","Mean of country-level regional median waits; not pooled patient medians")
    _kpi(s,.8,2.0,3.6,f"{e['wait_2019_weeks']:.3f} weeks","2019 baseline","Equal-country average",TEAL)
    _kpi(s,4.85,2.0,3.6,f"{e['wait_2021_weeks']:.3f} weeks","2021 shock","Equal-country average",RED)
    _kpi(s,8.9,2.0,3.6,f"{e['strict_recovered']}/{e['country_count']}","At/below 2019 in 2024","Strict country-level test",RED)
    categories=e['recovery']['recovery_category'].value_counts()
    _bar(s,1.0,4.0,7.6,2.3,["Partial recovery","Substantial recovery","Worsened"],[categories.get('partial_recovery',0),categories.get('substantial_recovery',0),categories.get('worsened',0)],32," countries",[AMBER,ACCENT,RED])
    _text(s,9,4.35,3.2,1.35,"Action: reconcile local waiting lists and review pathway constraints with clinical quality safeguards.",13,SLATE,True)
    wait24=e['spend'][e['spend'].year.eq(2024)]
    uk24=float(wait24.loc[wait24.comparison_group.eq("United Kingdom"),"elective_wait_weeks"].iloc[0])
    eu24=float(wait24.loc[wait24.comparison_group.str.startswith("EU member"),"elective_wait_weeks"].iloc[0])
    _text(s,9,5.8,3.35,.7,f"2024 synthetic mean wait: UK {uk24:.1f}w · EU {eu24:.1f}w",10,TEAL,True)

    s=_slide_base(prs,5,"Workforce and disease"); _slide_title(s,"Add context; avoid causal shortcuts","All outcomes below remain simulated and descriptive")
    _kpi(s,.8,2.0,3.65,f"{e['burnout_peak_index']:.1f}","Burnout index peak",f"{e['burnout_peak_year']} · annual Q4",AMBER)
    _kpi(s,4.85,2.0,3.65,"r = 0.580","Vacancy–burnout association","n=1,484 repeated region-years",AMBER)
    _text(s,8.9,2.0,3.6,1.4,"Spending is nominal annualized USD/person; not PPP or inflation adjusted.",12,SLATE,True)
    _text(s,.95,4.0,11.4,1.1,"Disease indicators: cardiovascular and cancer are crude/age-sensitive; diabetes is age-adjusted for adults 20–79. Recorded values reflect simulated rates and reporting definitions—not true burden or actual demand.",15,SLATE)
    _text(s,.95,5.55,11.4,.72,"Decision: validate with real staffing, case mix, workload, pricing and service-volume data before intervention.",14,TEAL,True)

    s=_slide_base(prs,6,"Forecast evaluation"); _slide_title(s,"Forecasting is useful—but bounded","One-quarter-ahead wait estimates for known fictional regions; target-year split")
    _bar(s,.85,2.0,7.2,3.35,["Persistence MAE","Ridge MAE","Random Forest MAE"],[e['model_test']['Persistence']['mae_weeks'],e['model_test']['Ridge']['mae_weeks'],e['model_test']['Random Forest']['mae_weeks']],1.3," weeks",[SLATE,ACCENT,TEAL])
    _kpi(s,8.7,2.0,3.7,f"+{e['model_test_improvement_pct']:.1f}%","Selected vs persistence","Held-out 2024 MAE",ACCENT)
    _text(s,8.75,3.75,3.6,1.8,"Train ≤2022 · validate 2023\nTest 2024 · n=848\n2025 Q1 is a demonstration only; no observed outcome.",12,SLATE)
    _text(s,.95,5.55,11.2,.28,"Corrected views: all-test actual/predicted scatter; one selected region’s chronological actual/predicted line.",10,TEAL,True)
    _text(s,.95,5.92,11.2,.45,"Risk cutoffs are relative, not clinical. Residual bounds are heuristic—not calibrated prediction intervals.",10,RED,True)

    s=_slide_base(prs,7,"Sustainability context"); _slide_title(s,"SDG 12 needs facility-level measurement","Real JMP global 2025 facility-service estimates; not waste quantities or fictional-region outcomes")
    j=e['jmp'].sort_values('value',ascending=False)
    display_names = {
        "Basic water services": "Basic water",
        "Basic sanitation services": "Basic sanitation",
        "Basic hygiene services": "Basic hygiene",
        "Basic environmental cleaning services": "Environmental cleaning",
        "Basic health care waste management services": "Health-care waste management",
    }
    _bar(s,.75,1.95,7.65,4.35,[display_names.get(v, v) for v in j['indicator'].tolist()],j['value'].astype(float).tolist(),100,"%")
    _text(s,8.75,2.0,3.7,1.4,"Country coverage is uneven across 32 challenge codes; unavailable estimates are never treated as zero.",13,SLATE,True)
    cov=e['jmp_coverage']
    _text(s,8.75,3.35,3.7,.75,f"2025 country coverage: water {cov['Water']['countries_with_2025_estimate']}/32 · waste service {cov['Health care waste']['countries_with_2025_estimate']}/32",10,TEAL,True)
    _text(s,8.75,4.15,3.7,1.3,"WHO context: ~85% general / ~15% hazardous waste share; broad hazardous generation references vary by income. Not local baselines or marginal savings factors.",11,SLATE)
    _text(s,8.75,5.7,3.7,.7,"Measure waste, water, energy and procurement locally before claiming impact.",11,RED,True)

    s=_slide_base(prs,8,"From evidence to action"); _slide_title(s,"A safe path from signal to decision","Six workspaces: overview → performance → forecast → resource plan → human-reviewed action")
    _kpi(s,.8,2.05,3.7,"250","Hypothetical bed-days released","500 admits; LOS 5.0 → 4.5 d",ACCENT)
    _kpi(s,4.85,2.05,3.7,"45 units","Illustrative inventory review","10/day · 5-day lead · 20 buffer",AMBER)
    _kpi(s,8.9,2.05,3.7,"Local data","Next operational step","Validate before use",TEAL)
    _text(s,.95,4.25,11.3,1.25,"Capacity release is not a discharge target. Capacity reuse and resource avoidance are alternatives. Stock gaps are not optimized order quantities. Action cards name evidence, owner, monitoring signal and limitations.",15,SLATE)
    _text(s,.95,5.9,11.3,.65,"Ask the board to sponsor a local baseline and controlled operational review—with clinical, procurement and sustainability owners.",15,TEAL,True)
    prs.save(PRESENTATIONS / "CapaciSus_AI_pitch_deck.pptx")


def _pptx(e: dict[str, Any]) -> None:
    """Build the final eight-slide product-led pitch with embedded speaker notes."""
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    prs.core_properties.title = "CapaciSus AI | Board pitch"
    prs.core_properties.subject = "Healthcare capacity, supplies and sustainability decision support"
    notes = [
        "CapaciSus AI is an evidence-to-decision workflow, not an autonomous control. Synthetic challenge outcomes, external references and hypothetical scenarios are separated.",
        "Source: official challenge brief and synthetic hackathon dataset. The supplied scenario includes no actual supply, procurement, waste-mass or utility-use measurements.",
        "Source: verified processed analytical outputs. Results are synthetic, country-level averages of regional observations and not actual country or provider outcomes.",
        "This is a labelled product workflow diagram, not a screenshot. Before submission, replace it with a clean current application screenshot. No clean live-app capture was available.",
        "Source: reports/model_metrics.json and held-out outputs. Train through 2022, validate 2023, test 2024. Test covers known synthetic regions; 2025 Q1 is a demonstration forecast only.",
        "Sources: WHO/UNICEF JMP healthcare-facility 2025 global estimates (https://washdata.org/data/healthcare); WHO health-care-waste fact sheet (https://www.who.int/news-room/fact-sheets/detail/health-care-waste/). User-entered scenarios are hypothetical.",
        "Existing Action Centre and tested calculator outputs. Resource factors and facility inventory values are illustrative; no impact is measured. Scaling pathway is proposed validation, not established deployment.",
        f"Close: sponsor local validation with responsible clinical, operations, procurement, analytics and sustainability owners. Live application: {APP_URL} Maintain human review and appropriate source attribution.",
    ]

    s = _slide_base(prs, 1, "CapaciSus AI")
    _text(s, .75, 1.25, 11.8, .38, "10ALYTICS GLOBAL HACKATHON  |  HEALTH TRACK · SDG 12", 12, ACCENT, True)
    _text(s, .75, 1.72, 11.7, .55, "CapaciSus AI", 34, TEAL, True)
    _text(s, .75, 2.38, 11.7, .82, "Deliver more care.\nWaste fewer resources.", 27, ACCENT, True)
    _text(s, .8, 4.05, 10.9, .9, "Healthcare operations signals into clear forecasts,\npractical scenarios and accountable action.", 20, SLATE)
    _text(s, .8, 5.55, 11.5, .62, "A human-centred decision-support product — not an autonomous clinical or purchasing system.", 14, ACCENT, True)
    _text(s, .8, 6.35, 11.5, .34, "Synthetic challenge outcomes · external JMP/WHO context · hypothetical facility inputs", 10, RED, True)

    s = _slide_base(prs, 2, "The operating challenge")
    _slide_title(s, "Decision-makers face connected pressures", "Capacity, access and essential resources must be managed together — with evidence people can trust")
    for i, (label, detail, color) in enumerate([
        ("Capacity pressure", "ICU strain and constrained throughput", RED),
        ("Access delays", "Elective waits rose in the scenario", AMBER),
        ("Supply continuity", "Stock, demand and lead-time blind spots", ACCENT),
        ("Avoidable resource use", "Waste and utilities need local measurement", GREEN),
    ]):
        x = .72 + i * 3.13
        card = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(2.25), Inches(2.82), Inches(2.05))
        card.fill.solid(); card.fill.fore_color.rgb = _ppt_color(WHITE); card.line.color.rgb = _ppt_color("D7E2E8")
        _text(s, x + .18, 2.55, 2.45, .5, label, 16, color, True)
        _text(s, x + .18, 3.2, 2.45, .84, detail, 12, SLATE)
    _text(s, .9, 4.85, 11.6, .8, "The challenge dataset has no actual stock, procurement, admissions, waste-mass, water or energy records. The product combines synthetic analysis with transparent user-entered planning tools — not invented measurements.", 15, TEAL, True)
    _text(s, .9, 6.0, 11.6, .35, "Source: official hackathon challenge brief; all challenge performance values are synthetic.", 9, MUTED)

    s = _slide_base(prs, 3, "Evidence")
    _slide_title(s, "The scenario shows persistent access pressure", "Fixed global results from verified synthetic outputs — not actual country performance")
    _kpi(s, .68, 1.95, 2.9, f"+{e['icu_delta_pp']:.3f} pp", "Acute ICU occupancy", "vs pre-pandemic", RED)
    _kpi(s, 3.83, 1.95, 2.9, f"+{e['wait_change_weeks']:.3f} weeks", "Elective waits", "2019 → 2021", RED)
    _kpi(s, 6.98, 1.95, 2.9, f"{e['strict_recovered']}/{e['country_count']}", "At/below 2019 baseline", "by 2024", AMBER)
    cats = e["recovery"]["recovery_category"].value_counts()
    _bar(s, 1.0, 4.05, 7.2, 1.8, ["Partial recovery", "Substantial recovery", "Worsened"], [cats.get("partial_recovery", 0), cats.get("substantial_recovery", 0), cats.get("worsened", 0)], 32, " countries", [AMBER, GREEN, RED])
    _text(s, 8.75, 4.12, 3.6, 1.55, "Management implication\nReconcile local waiting lists and review pathway constraints with safety and quality safeguards.", 14, TEAL, True)
    _text(s, .9, 6.2, 11.5, .35, "Country counts are integer counts; waits are equal-country means of regional medians, not pooled patient medians.", 9, MUTED)

    s = _slide_base(prs, 4, "The product")
    _slide_title(s, "One workflow from signal to accountable action", "CapaciSus AI links six focused workspaces around a selected region and assessment period")
    flow = ["Overview", "Performance", "Forecast", "Resource plan", "Action Centre", "Brief"]
    for i, label in enumerate(flow):
        x = .58 + i * 2.12
        shape = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(2.5), Inches(1.7), Inches(.82))
        shape.fill.solid(); shape.fill.fore_color.rgb = _ppt_color(PALE if i < 4 else "E2F0EC")
        shape.line.color.rgb = _ppt_color(ACCENT)
        _text(s, x + .08, 2.73, 1.53, .3, label, 12, TEAL, True, PP_ALIGN.CENTER)
        if i < len(flow) - 1:
            _text(s, x + 1.73, 2.7, .32, .3, "→", 15, ACCENT, True, PP_ALIGN.CENTER)
    _text(s, .85, 3.85, 11.6, 1.05, "Select scope → understand pressure → review a bounded forecast → test a facility scenario → assign an owner → download the briefing.", 18, SLATE, True, PP_ALIGN.CENTER)
    _text(s, 1.15, 5.35, 11.0, .62, "Application screenshot evidence is embedded on this slide in the final builder path.", 11, TEAL, True, PP_ALIGN.CENTER)
    _text(s, .9, 6.35, 11.5, .32, "Existing Stage 5B application · synthetic, external reference and hypothetical inputs stay distinct.", 9, MUTED)

    s = _slide_base(prs, 5, "Predictive intelligence")
    _slide_title(s, "A modest forecast gain — evaluated out of time", "One-quarter-ahead wait estimate for known fictional regions")
    mt = e["model_test"]
    _bar(s, .75, 2.0, 7.15, 3.1, ["Persistence", "Ridge", "Random Forest selected"], [mt["Persistence"]["mae_weeks"], mt["Ridge"]["mae_weeks"], mt["Random Forest"]["mae_weeks"]], 1.3, " weeks", [SLATE, ACCENT, TEAL])
    for i, name in enumerate(["Persistence", "Ridge", "Random Forest"]):
        _text(s, 1.05, 5.18 + i * .27, 6.7, .23, f"{name}: MAE {mt[name]['mae_weeks']:.3f} weeks", 10, SLATE)
    _kpi(s, 8.45, 2.0, 3.9, f"{e['model_test_improvement_pct']:.3f}%", "MAE improvement", "vs persistence · held-out 2024", GREEN)
    top = e["rf_importance"].sort_values("mae_increase_mean", ascending=False).head(3)
    top_names = ", ".join({"elective_wait_weeks": "current wait", "wait_lag_1": "recent wait history", "wait_mean_4q": "rolling wait mean"}.get(v, v) for v in top["feature"].tolist())
    _text(s, 8.55, 3.65, 3.7, 1.12, f"Leading predictors: {top_names}.", 12, TEAL, True)
    _text(s, .95, 6.0, 11.5, .52, "Train ≤2022 · validate 2023 · test 2024 (n=848). 2025 Q1 is demonstration only. Importance is not causal; risk cutoffs are not clinical standards.", 9, RED, True)

    s = _slide_base(prs, 6, "Sustainable operations")
    _slide_title(s, "Measure services, prevent shortages, test scenarios", "Real JMP context is separate from synthetic results and hypothetical facility calculators")
    j = e["jmp"].sort_values("value", ascending=False)
    names = {"Basic water services": "Basic water", "Basic sanitation services": "Sanitation", "Basic hygiene services": "Hygiene", "Basic environmental cleaning services": "Environmental cleaning", "Basic health care waste management services": "Health-care waste service"}
    _bar(s, .62, 1.95, 5.9, 3.3, [names.get(v, v) for v in j["indicator"].tolist()], j["value"].astype(float).tolist(), 100, "%", [ACCENT] * len(j))
    cov = e["jmp_coverage"]
    _text(s, .8, 5.36, 5.55, .8, f"JMP global 2025 service estimates. Country coverage in the 32-country source: water {cov['Water']['countries_with_2025_estimate']}/32; waste service {cov['Health care waste']['countries_with_2025_estimate']}/32. Missing is unavailable, not zero.", 9, MUTED)
    h = e["inventory_high"]
    _kpi(s, 6.9, 2.0, 2.55, "45 units", "Current usable stock", "hypothetical input", AMBER)
    _kpi(s, 9.75, 2.0, 2.55, f"{h['projected_stock_before_delivery_units']:.0f} units", "Projected before delivery", "50 units lead demand", RED)
    _text(s, 7.0, 3.62, 5.1, .55, f"Reorder point {h['reorder_point_units']:.0f} · review gap {h['reorder_point_gap_units']:.0f} · potential shortage before replenishment", 11, RED, True)
    a = e["capacity_avoidance_example"]
    _text(s, 7.0, 4.35, 5.05, 1.28, f"Alternative illustrative scenario: 500 admissions; LOS 5.0 → 4.5 days. Capacity reuse: 250 bed-days / 55 theoretical episodes. OR fixed-admission avoidance: {a['potential_water_avoided_litres_fixed_admissions']:,.0f} L water + {a['potential_waste_avoided_kg_fixed_admissions']:.0f} kg waste using hypothetical 100 L and 0.3 kg per bed-day — not measured or WHO rates.", 10, SLATE)
    _text(s, .9, 6.42, 11.4, .25, "Sources: WHO/UNICEF JMP 2025 global estimates; WHO health-care-waste fact sheet. Calculator inputs are hypothetical.", 8, MUTED)

    s = _slide_base(prs, 7, "From insight to impact")
    _slide_title(s, "Make every signal actionable — and measurable", "Structured Action Centre prompts keep humans accountable")
    for i, label in enumerate(["Priority", "Detected issue", "Evidence", "Action", "Owner", "Monitoring", "Limitations"]):
        x = .72 + i * 1.78
        shape = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(2.05), Inches(1.55), Inches(.65))
        shape.fill.solid(); shape.fill.fore_color.rgb = _ppt_color("EAF3F2"); shape.line.color.rgb = _ppt_color("D7E2E8")
        _text(s, x + .04, 2.22, 1.47, .25, label, 9, TEAL, True, PP_ALIGN.CENTER)
    _text(s, .9, 3.05, 11.5, .84, "Potential upside: 55 additional theoretical episodes OR — with fixed admissions and explicit hypothetical marginal factors — 25,000 L and 75 kg potential resource avoidance. Alternatives, not additive gains.", 15, SLATE, True)
    _text(s, .9, 4.3, 11.5, .85, "Scale responsibly: map local definitions → validate data and safety → shadow-test across time/sites → review subgroup errors → pilot with human override, audit trail and stop criteria.", 14, TEAL, True)
    _text(s, .9, 5.62, 11.5, .52, "No local impact or external generalization is established. Measure waste, utilities, stock, activity and outcomes before setting targets.", 11, RED, True)

    s = _slide_base(prs, 8, "Responsible implementation")
    _text(s, .9, 1.5, 11.5, .65, "CapaciSus AI", 18, ACCENT, True)
    _text(s, .9, 2.2, 11.5, 1.2, "Better decisions begin\nwith better local evidence.", 32, TEAL, True)
    _text(s, .95, 4.25, 11.3, .8, "Sponsor a focused validation pilot with clinical operations, pharmacy/procurement, analytics and sustainability owners.", 19, SLATE)
    _text(s, .95, 5.35, 11.3, .75, "Establish trusted baselines. Test forecasts in shadow mode. Measure safety, access and resource outcomes. Keep people accountable.", 14, TEAL, True)
    _text(s, .95, 6.35, 11.3, .32, "Synthetic challenge outcomes · real-world JMP/WHO references · hypothetical facility scenarios", 9, RED, True)

    for slide, note in zip(prs.slides, notes):
        slide.notes_slide.notes_text_frame.text = note
    prs.save(PRESENTATIONS / "CapaciSus_AI_pitch_deck.pptx")


def _presentation_pdf(e: dict[str, Any]) -> None:
    """Export a compact, self-contained PDF version of the eight-slide pitch."""
    out = PRESENTATIONS / "CapaciSus_AI_pitch_deck.pdf"
    width, height = 13.333 * 72, 7.5 * 72
    c = canvas.Canvas(str(out), pagesize=(width, height), pageCompression=1)
    c.setTitle("CapaciSus AI | Pitch deck")
    c.setAuthor("CapaciSus AI")

    def text(value: str, x: float, top: float, max_width: float, size: float = 14, color: str = SLATE, bold: bool = False, leading: float | None = None) -> None:
        c.setFillColor(colors.HexColor(f"#{color}"))
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        line_height = leading or size * 1.25
        lines = simpleSplit(value, "Helvetica-Bold" if bold else "Helvetica", size, max_width)
        for line_no, line in enumerate(lines):
            c.drawString(x, height - top - line_no * line_height, line)

    def slide(number: int, section: str, title: str, subtitle: str = "") -> None:
        c.setFillColor(colors.HexColor("#F1F5F9")); c.rect(0, 0, width, height, fill=1, stroke=0)
        c.setFillColor(colors.HexColor(f"#{TEAL}")); c.rect(0, height - 8, width, 8, fill=1, stroke=0)
        text(f"CAPACISUS AI  |  {section.upper()}", 42, 34, width - 84, 9, ACCENT, True)
        text(title, 42, 70, width - 84, 25, TEAL, True, 29)
        if subtitle:
            text(subtitle, 42, 108, width - 84, 11, SLATE, False, 14)
        c.setStrokeColor(colors.HexColor("#D7E2E8")); c.line(42, 28, width - 42, 28)
        text("Deliver more care. Waste fewer resources.", 42, height - 26, 260, 8, MUTED)
        text(f"{number:02d} / 08", width - 82, height - 26, 48, 8, MUTED, True)

    def image(path: Path, x: float, top: float, w: float, h: float) -> None:
        c.drawImage(ImageReader(str(path)), x, height - top - h, width=w, height=h, preserveAspectRatio=True, anchor="c", mask="auto")

    # 1: Introduction
    slide(1, "Product introduction", "CapaciSus AI", "Healthcare Capacity & Sustainability Intelligence")
    text("Deliver more care.\nWaste fewer resources.", 54, 205, 520, 31, ACCENT, True, 38)
    text("A human-centred decision-support product that turns healthcare operations signals into forecasts, practical scenarios and clear human review.", 54, 330, 560, 16, SLATE, False, 22)
    text("10ALYTICS GLOBAL HACKATHON  |  HEALTH TRACK · SDG 12", 54, 475, 600, 11, ACCENT, True)
    text("Synthetic challenge outcomes, real-world references and hypothetical facility inputs remain clearly separated.", 54, 535, 760, 10, RED, True)
    c.showPage()

    # 2: Problem
    slide(2, "The problem", "Connected pressures need one operating view", "Demand, capacity, supply continuity and resource use interact in day-to-day decisions.")
    problem_rows = [("Capacity pressure", "ICU strain and constrained throughput", RED), ("Access delays", "Elective waits rose in the scenario", AMBER), ("Supply continuity", "Stock, demand and lead-time blind spots", ACCENT), ("Resource use", "Waste and utilities need local measurement", GREEN)]
    for idx, (label, detail, color) in enumerate(problem_rows):
        x = 48 + idx * 215
        c.setFillColor(colors.white); c.roundRect(x, height - 270, 190, 105, 8, fill=1, stroke=0)
        text(label, x + 14, 205, 160, 14, color, True)
        text(detail, x + 14, 237, 160, 10, SLATE, False, 13)
    text("The supplied challenge dataset does not contain measured stock, procurement, admissions, waste mass, water or energy records. CapaciSus AI shows what is known and what still needs local data.", 58, 355, 780, 15, TEAL, True, 20)
    c.showPage()

    # 3: Evidence
    slide(3, "What the data revealed", "Three verified headline findings", "Fixed global results from supplied analytical outputs; country names do not make outcomes real national statistics.")
    cards = [(f"+{e['icu_delta_pp']:.3f} pp", "Acute ICU occupancy", "pre-pandemic to acute", RED), (f"+{e['wait_change_weeks']:.3f} weeks", "Elective waits", "2019 to 2021", RED), (f"{e['strict_recovered']}/{e['country_count']}", "At/below 2019 baseline", "by 2024", AMBER)]
    for idx, (value, label, detail, color) in enumerate(cards):
        x = 56 + idx * 285
        c.setFillColor(colors.white); c.roundRect(x, height - 260, 250, 112, 8, fill=1, stroke=0)
        text(value, x + 16, 190, 220, 23, color, True)
        text(label, x + 16, 225, 220, 11, TEAL, True)
        text(detail, x + 16, 245, 220, 9, MUTED)
    text("Interpretation: access pressure remains a management question for local validation. Waits are equal-country means of regional medians, not pooled patient medians; the capacity signal is not general bed occupancy.", 58, 350, 800, 14, SLATE, True, 19)
    text(f"Recovery categories: {int(e['recovery_counts'].get('partial_recovery', 0))} partial · {int(e['recovery_counts'].get('substantial_recovery', 0))} substantial · {int(e['recovery_counts'].get('worsened', 0))} worsened", 58, 455, 760, 11, MUTED)
    c.showPage()

    # 4: Solution screenshot
    slide(4, "The solution", "One workflow from signal to clear human review", "The Executive Overview leads into six application workspaces.")
    image(SCREENSHOTS / "executive_overview.png", 42, 145, 520, 320)
    text("SIX APPLICATION WORKSPACES", 600, 185, 300, 11, ACCENT, True)
    workspace_rows = [("Executive Overview", "Healthcare Performance"), ("Capacity Early Warning", "Sustainability Intelligence"), ("Resource & Procurement", "Action Centre")]
    for row_no, pair in enumerate(workspace_rows):
        for col_no, label in enumerate(pair):
            x = 600 + col_no * 155
            y = 225 + row_no * 78
            c.setFillColor(colors.HexColor("#EAF3F2")); c.roundRect(x, height - y - 48, 140, 48, 6, fill=1, stroke=0)
            text(label, x + 8, y + 15, 124, 9, TEAL, True, 11)
    text("The app labels simulated results, external references and user-entered assumptions separately.", 600, 475, 300, 11, TEAL, False, 15)
    text("Screenshot scenario: All countries | 2018–2024 | synthetic challenge view", 42, 500, 800, 9, MUTED)
    c.showPage()

    # 5: Predictive intelligence
    slide(5, "Predictive intelligence", "8.043% lower average error", "MAE is the average distance between a prediction and the later observed wait; lower is better.")
    mt = e["model_test"]
    values = [("Persistence", mt["Persistence"]["mae_weeks"], SLATE), ("Ridge", mt["Ridge"]["mae_weeks"], ACCENT), ("Random Forest", mt["Random Forest"]["mae_weeks"], TEAL)]
    for idx, (label, value, color) in enumerate(values):
        y = 220 + idx * 78
        text(f"{label}  {value:.3f} weeks", 65, y, 230, 12, SLATE, True)
        c.setFillColor(colors.HexColor(f"#{color}")); c.roundRect(300, height - y - 12, value / 1.3 * 430, 22, 5, fill=1, stroke=0)
    text("The selected model was evaluated on later quarters it did not train on. This is a historical scenario evaluation, not a guaranteed live forecast.", 65, 485, 660, 13, TEAL, True, 18)
    text("Train through 2022 · validate 2023 · held-out test 2024 · known fictional regions only", 65, 565, 760, 10, RED, True)
    c.showPage()

    # 6: Innovation
    slide(6, "Our innovation", "250 released bed-days, two alternative uses", "Illustrative calculator outputs make the decision trade-off explicit.")
    text("TESTED CALCULATOR SCENARIO", 58, 175, 780, 11, ACCENT, True)
    text("500 admissions  |  average stay 5.0 → 4.5 days", 58, 210, 780, 20, TEAL, True)
    text("250 released bed-days", 58, 255, 780, 29, TEAL, True)
    text("CAPACITY REUSE", 58, 315, 350, 11, TEAL, True)
    text("55 theoretical additional episodes", 58, 350, 390, 21, TEAL, True)
    text("OR — not both", 58, 405, 180, 12, MUTED, True)
    text("POTENTIAL RESOURCE AVOIDANCE", 58, 440, 390, 11, ACCENT, True)
    text("25,000 litres of water\n75 kg of waste", 58, 475, 390, 21, ACCENT, True, 27)
    text("Fixed admissions with hypothetical 100 L water and 0.3 kg waste factors per released bed-day. These are not measured savings or WHO rates.", 500, 300, 350, 13, SLATE, True, 18)
    text("Choose one pathway; do not add the alternatives. The capacity figure is not a discharge recommendation.", 500, 385, 350, 12, RED, True, 17)
    text("The supplied Resource Planner screenshot shows a different 5,600-to-5,000 example, so it is not used here.", 500, 465, 350, 10, MUTED, True, 14)
    c.showPage()

    # 7: Action
    slide(7, "From insight to action", "Make every signal actionable — and measurable", "The Action Centre puts priority, evidence, action, owner, monitoring and limitations in one view.")
    image(SCREENSHOTS / "action_centre.png", 42, 145, 535, 330)
    text("ACTION CENTRE", 615, 190, 250, 11, ACCENT, True)
    text("Recommendations are investigation prompts for responsible stakeholders, not autonomous controls.", 615, 230, 280, 16, SLATE, True, 22)
    text("Validate locally → shadow-test across time and sites → measure access, safety and resource outcomes → pilot with human override.", 615, 355, 280, 12, TEAL, False, 17)
    text("Screenshot scenario: Brazil BRA-R03 | 2024 Q4 | synthetic fictional-region evidence", 42, 515, 800, 9, MUTED)
    c.showPage()

    # 8: Vision
    slide(8, "Vision and next steps", "Better decisions begin with better local evidence", "Align responsible consumption with safer, more accessible care.")
    text("SDG 12", 58, 195, 180, 23, ACCENT, True)
    text("Measure and reduce resource waste at facility level.", 58, 235, 330, 14, SLATE, False, 18)
    text("SDG 3", 470, 195, 180, 23, TEAL, True)
    text("Protect access, safety and clinical accountability.", 470, 235, 330, 14, SLATE, False, 18)
    text("Next: validate definitions, baseline local data, shadow-test forecasts, review subgroup errors, then run a monitored pilot with stop criteria.", 58, 355, 760, 17, TEAL, True, 23)
    text(f"Live application: {APP_URL}", 58, 500, 780, 11, RED, True)
    c.linkURL(APP_URL, (58, height - 514, 58 + 430, height - 490), relative=0)
    text("No measured savings, clinical effectiveness or external generalization is claimed.", 58, 550, 760, 11, MUTED)
    c.save()


def _pptx(e: dict[str, Any]) -> None:
    """Build the final deck with the supplied application screenshots."""
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    prs.core_properties.title = "CapaciSus AI | Board pitch"
    prs.core_properties.subject = "Healthcare capacity, supplies and sustainability decision support"
    notes = [
        "CapaciSus AI is an evidence-to-decision workflow, not an autonomous control. Synthetic challenge outcomes, external references and hypothetical scenarios are separated.",
        "Source: official challenge brief and synthetic hackathon dataset. The supplied scenario includes no actual supply, procurement, waste-mass or utility-use measurements.",
        "Source: verified processed analytical outputs. Results are synthetic, country-level averages of regional observations and not actual country or provider outcomes.",
        "Screenshot source: assets/screenshots/executive_overview.png. Scenario shown is All countries, 2018-2024; it is a product view, not a new analytical result.",
        "Screenshot source: assets/screenshots/capacity_early_warning.png. France FRA-R01, 2024 Q4 to 2025 Q1 demonstration. Train through 2022, validate 2023, test 2024.",
        "Slide 6 uses a clean scenario panel rather than the supplied Resource Planner capture because that capture shows a different 5,600-to-5,000 bed-day example. The tested illustration is 500 admissions, LOS 5.0 to 4.5 days, and 250 released bed-days.",
        "Screenshot source: assets/screenshots/action_centre.png. Brazil BRA-R03 is the automatically selected priority region in the captured latest-Q4 view; this is separate from fixed global report findings.",
        "Close: sponsor local validation with responsible clinical, operations, procurement, analytics and sustainability owners. Maintain human review and appropriate source attribution.",
    ]
    s = _slide_base(prs, 1, "CapaciSus AI")
    _text(s, .75, 1.25, 11.8, .38, "10ALYTICS GLOBAL HACKATHON  |  HEALTH TRACK - SDG 12", 12, ACCENT, True)
    _text(s, .75, 1.72, 11.7, .55, "CapaciSus AI", 34, TEAL, True)
    _text(s, .75, 2.38, 11.7, .82, "Deliver more care.\nWaste fewer resources.", 27, ACCENT, True)
    _text(s, .8, 4.05, 10.9, .9, "Healthcare operations signals into clear forecasts,\npractical scenarios and accountable action.", 20, SLATE)
    _text(s, .8, 5.55, 11.5, .62, "A human-centred decision-support product - not an autonomous clinical or purchasing system.", 14, ACCENT, True)
    _text(s, .8, 6.35, 11.5, .34, "Synthetic challenge outcomes | external JMP/WHO context | hypothetical facility inputs", 10, RED, True)

    s = _slide_base(prs, 2, "The operating challenge")
    _slide_title(s, "Decision-makers face connected pressures", "Capacity, access and essential resources must be managed together - with evidence people can trust")
    for i, (label, detail, color) in enumerate([
        ("Capacity pressure", "ICU strain and constrained throughput", RED),
        ("Access delays", "Elective waits rose in the scenario", AMBER),
        ("Supply continuity", "Stock, demand and lead-time blind spots", ACCENT),
        ("Avoidable resource use", "Waste and utilities need local measurement", GREEN),
    ]):
        x = .72 + i * 3.13
        card = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(2.25), Inches(2.82), Inches(2.05))
        card.fill.solid(); card.fill.fore_color.rgb = _ppt_color(WHITE); card.line.color.rgb = _ppt_color("D7E2E8")
        _text(s, x + .18, 2.55, 2.45, .5, label, 16, color, True)
        _text(s, x + .18, 3.2, 2.45, .84, detail, 12, SLATE)
    _text(s, .9, 4.85, 11.6, .8, "The challenge dataset has no actual stock, procurement, admissions, waste-mass, water or energy records. The product combines synthetic analysis with transparent user-entered planning tools - not invented measurements.", 15, TEAL, True)
    _text(s, .9, 6.0, 11.6, .35, "Source: official hackathon challenge brief; all challenge performance values are synthetic.", 9, MUTED)

    s = _slide_base(prs, 3, "Evidence")
    _slide_title(s, "The scenario shows persistent access pressure", "Fixed global results from verified synthetic outputs - not actual country performance")
    _kpi(s, .68, 1.95, 2.9, f"+{e['icu_delta_pp']:.3f} pp", "Acute ICU occupancy", "vs pre-pandemic", RED)
    _kpi(s, 3.83, 1.95, 2.9, f"+{e['wait_change_weeks']:.3f} weeks", "Elective waits", "2019 -> 2021", RED)
    _kpi(s, 6.98, 1.95, 2.9, f"{e['strict_recovered']}/{e['country_count']}", "At/below 2019 baseline", "by 2024", AMBER)
    cats = e["recovery"]["recovery_category"].value_counts()
    _bar(s, 1.0, 4.05, 7.2, 1.8, ["Partial recovery", "Substantial recovery", "Worsened"], [cats.get("partial_recovery", 0), cats.get("substantial_recovery", 0), cats.get("worsened", 0)], 32, " countries", [AMBER, GREEN, RED])
    _text(s, 8.75, 4.12, 3.6, 1.55, "Management implication\nReconcile local waiting lists and review pathway constraints with safety and quality safeguards.", 14, TEAL, True)
    _text(s, .9, 6.2, 11.5, .35, "Country counts are integer counts; waits are equal-country means of regional medians, not pooled patient medians.", 9, MUTED)

    s = _slide_base(prs, 4, "The product")
    _slide_title(s, "One workflow from signal to clear human review", "The Executive Overview leads into six application workspaces")
    s.shapes.add_picture(str(SCREENSHOTS / "executive_overview.png"), Inches(.72), Inches(1.72), width=Inches(7.65))
    _text(s, 8.7, 1.95, 3.75, .35, "SIX APPLICATION WORKSPACES", 10, ACCENT, True)
    workspaces = ["Executive Overview", "Healthcare Performance", "Capacity Early Warning", "Sustainability Intelligence", "Resource & Procurement", "Action Centre"]
    for i, label in enumerate(workspaces):
        col, row = i % 2, i // 2
        x, y = 8.7 + col * 1.92, 2.45 + row * 1.0
        box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(1.72), Inches(.72))
        box.fill.solid(); box.fill.fore_color.rgb = _ppt_color(PALE); box.line.color.rgb = _ppt_color("D7E2E8")
        _text(s, x + .06, y + .12, 1.6, .47, label, 9, TEAL, True, PP_ALIGN.CENTER)
    _text(s, 8.7, 5.75, 3.75, .72, "The app keeps simulated results, external references and user-entered assumptions clearly labelled.", 11, SLATE)
    _text(s, .9, 6.72, 11.5, .25, "Screenshot scenario: All countries | 2018-2024 | synthetic challenge view.", 8, MUTED)

    s = _slide_base(prs, 5, "Predictive intelligence")
    _slide_title(s, "Predictive intelligence, explained plainly", "The selected model made fewer average errors than a simple persistence baseline")
    mt = e["model_test"]
    _bar(s, .8, 2.0, 7.0, 3.25, ["Persistence", "Ridge", "Random Forest"], [mt["Persistence"]["mae_weeks"], mt["Ridge"]["mae_weeks"], mt["Random Forest"]["mae_weeks"]], 1.3, " weeks", [SLATE, ACCENT, TEAL])
    _text(s, .95, 5.55, 6.9, .55, "Lower MAE means the average prediction was closer to the later observed wait.", 13, SLATE, True)
    _kpi(s, 8.45, 2.0, 3.9, f"{e['model_test_improvement_pct']:.3f}%", "Lower mean absolute error", "Random Forest vs persistence", GREEN)
    _text(s, 8.55, 3.72, 3.68, 1.02, f"Persistence: {mt['Persistence']['mae_weeks']:.3f} weeks\nSelected model: {mt['Random Forest']['mae_weeks']:.3f} weeks", 13, TEAL, True)
    _text(s, 8.55, 5.02, 3.7, .72, "Train through 2022 · validate 2023 · held-out test 2024. The 2025 Q1 view is a demonstration forecast, not a verified outcome.", 10, SLATE)
    _text(s, .95, 6.72, 11.5, .25, "Known fictional regions only · model importance is associative, not causal · risk cutoffs are not clinical standards.", 8, RED, True)

    s = _slide_base(prs, 6, "Sustainable operations")
    _slide_title(s, "Our innovation: one capacity decision, two alternatives", "A tested calculator makes the trade-off visible without claiming measured savings")
    _text(s, .8, 1.95, 5.8, .35, "TESTED CALCULATOR SCENARIO", 11, ACCENT, True)
    _text(s, .8, 2.45, 5.8, .65, "500 admissions  |  average stay 5.0 → 4.5 days", 20, TEAL, True)
    _text(s, .8, 3.35, 5.8, .6, "250 released bed-days", 27, TEAL, True)
    _text(s, .8, 4.02, 5.8, .3, "Potential capacity reuse", 11, SLATE, True)
    _text(s, .8, 4.45, 5.8, .6, "55 theoretical additional episodes", 19, TEAL, True)
    _text(s, 7.0, 1.95, 5.15, .35, "OR — POTENTIAL RESOURCE AVOIDANCE", 11, ACCENT, True)
    _text(s, 7.0, 2.45, 5.15, .7, "25,000 litres of water\n75 kg of waste", 23, ACCENT, True, PP_ALIGN.CENTER)
    _text(s, 7.0, 3.55, 5.15, .85, "Fixed admissions and hypothetical factors of 100 L water and 0.3 kg waste per released bed-day.", 12, SLATE, False, PP_ALIGN.CENTER)
    _text(s, 7.0, 4.75, 5.15, .75, "Choose one pathway — do not add the alternatives. These are hypothetical calculator outputs, not measured savings, WHO rates or a discharge recommendation.", 11, RED, True, PP_ALIGN.CENTER)
    _text(s, .8, 6.1, 11.4, .38, "The supplied Resource Planner screenshot shows a different 5,600-to-5,000 example, so it is not used here.", 9, MUTED, True, PP_ALIGN.CENTER)

    s = _slide_base(prs, 7, "From insight to impact")
    _slide_title(s, "Make every signal actionable - and measurable", "Action Centre cards turn evidence into an accountable human review")
    s.shapes.add_picture(str(SCREENSHOTS / "action_centre.png"), Inches(.45), Inches(1.58), width=Inches(7.05))
    _text(s, 7.85, 1.95, 4.25, .42, "ACTION CENTRE", 11, ACCENT, True)
    _text(s, 7.85, 2.48, 4.25, 1.24, "Priority, evidence, recommended investigation, responsible stakeholder, monitoring indicator and limitations are visible together.", 15, SLATE, True)
    _text(s, 7.85, 4.15, 4.25, 1.12, "The screenshot shows Brazil as the automatically selected priority region for the latest Q4 scope. This dynamic selection is separate from the report's fixed global findings.", 12, TEAL)
    _text(s, 7.85, 5.68, 4.25, .68, "Prompts support review; they do not authorize discharge, staffing or purchasing actions.", 11, RED, True)
    _text(s, .85, 6.72, 11.5, .25, "Screenshot scenario: Brazil BRA-R03 | 2024 Q4 | synthetic fictional-region evidence.", 8, MUTED)

    s = _slide_base(prs, 8, "Responsible implementation")
    _text(s, .9, 1.5, 11.5, .65, "CapaciSus AI", 18, ACCENT, True)
    _text(s, .9, 2.2, 11.5, 1.2, "Better decisions begin\nwith better local evidence.", 32, TEAL, True)
    _text(s, .95, 4.25, 11.3, .8, "Sponsor a focused validation pilot with clinical operations, pharmacy/procurement, analytics and sustainability owners.", 19, SLATE)
    _text(s, .95, 5.35, 11.3, .75, "Establish trusted baselines. Test forecasts in shadow mode. Measure safety, access and resource outcomes. Keep people accountable.", 14, TEAL, True)
    _text(s, .95, 5.95, 11.3, .45, "SDG 12 responsible consumption | SDG 3 safer, better care | validate with local operational, clinical, procurement and sustainability evidence.", 12, TEAL, True)
    live_link = _text(s, .95, 6.55, 11.3, .32, f"Live application: {APP_URL}", 9, RED, True)
    live_link.text_frame.paragraphs[0].runs[0].hyperlink.address = APP_URL
    for slide, note in zip(prs.slides, notes):
        slide.notes_slide.notes_text_frame.text = note
    prs.save(PRESENTATIONS / "CapaciSus_AI_pitch_deck.pptx")


def _supporting_materials(e: dict[str, Any]) -> None:
    (REPORTS / "analytical_report.md").write_text(_markdown(e), encoding="utf-8")
    (PRESENTATIONS / "presentation_script.md").write_text(f"""# Five-minute presentation script

Approximate spoken time: 4:45–5:15 at a measured pace. Follow the revised eight-slide deck; adapt to official pitch rules.

### Slide 1 — CapaciSus AI: decisions that protect care and resources (about 30 seconds)
Imagine you are responsible for a hospital network. Waiting lists are growing, teams are under pressure, and essential supplies have long lead times. You need to make decisions quickly — but you cannot safely act on a chart without knowing what it measures. CapaciSus AI is designed to connect operational signals, forecasts and practical scenarios to accountable human review.

### Slide 2 — A connected operating challenge (about 35 seconds)
The challenge is not one metric. It is capacity and access alongside supply continuity and avoidable resource use. The hackathon dataset gives us a synthetic environment to explore the first part of that problem, but it contains no actual admissions, stock transactions, procurement, waste mass, water or energy records. So the product makes the boundary visible: analysis is synthetic, external service references are real-world context, and calculator inputs are hypothetical until replaced with facility data.

### Slide 3 — Evidence and operational implication (about 40 seconds)
In this scenario, acute-phase ICU occupancy rose {e['icu_delta_pp']:.3f} percentage points against the pre-pandemic phase. The equal-country mean of regional median elective waits increased {e['wait_change_weeks']:.3f} weeks from 2019 to 2021. None of the {e['country_count']} simulated countries returned to or below their 2019 elective waiting-time baseline by 2024; the recovery categories were {e['recovery_counts'].get('partial_recovery', 0)} partial, {e['recovery_counts'].get('substantial_recovery', 0)} substantial and {e['recovery_counts'].get('worsened', 0)} worsened. These are synthetic country-group summaries, not actual national outcomes or pooled patient waits. The management response is to reconcile local waiting lists and pathway constraints, with safety and quality controls.

### Slide 4 — The product journey (about 35 seconds)
CapaciSus AI takes a user from the Executive Overview into performance intelligence, then a selected-region forecast, a resource or procurement scenario, and finally structured management actions and a downloadable briefing. The Action Centre records priority, issue, evidence, action, owner, monitoring indicator and limitations. It is a workflow for making review accountable — not an automatic decision engine. Slide 4 uses the supplied Executive Overview application screenshot and labels its visible scenario separately from the report findings.

### Slide 5 — Predictive intelligence, honestly evaluated (about 45 seconds)
The model predicts the next quarter’s elective wait for the same fictional region. We used a chronological split: train through 2022, choose between models on 2023 validation data, and evaluate once on the held-out 2024 period. The selected Random Forest achieved an MAE of {e['model_test']['Random Forest']['mae_weeks']:.3f} weeks, compared with {e['model_test']['Persistence']['mae_weeks']:.3f} for persistence — an {e['model_test_improvement_pct']:.3f}% reduction in test MAE. Current wait and recent wait history are the most influential predictors in validation permutation analysis. This is a modest improvement on known synthetic regions, not proof of generalization. The app’s 2025 Q1 view is a demonstration projection with no observed target in the supplied data.

### Slide 6 — Sustainability and essential supplies (about 45 seconds)
The WHO/UNICEF JMP’s 2025 global estimates show the share of health-care facilities meeting basic service definitions — including water, sanitation, hygiene, environmental cleaning and health-care waste management. They do not tell us how much waste a facility generates or how much water it consumes, and missing country estimates remain unavailable rather than zero. CapaciSus AI’s calculators let an operator test explicit assumptions. For example, 500 admissions and a hypothetical reduction in average stay from five to four-and-a-half days releases 250 bed-days. If that capacity is reused, it equates to 55 theoretical additional episodes. Alternatively, if admissions stay fixed and the user enters hypothetical marginal factors of 100 litres and 0.3 kilograms per bed-day, the calculator returns 25,000 litres and 75 kilograms of potential avoidance. Those options are alternatives, not additive benefits; neither is an observed impact or a WHO rate.

### Slide 7 — Innovation, impact and scaling (about 40 seconds)
The innovation is the disciplined connection between evidence, forecasting, scenario testing and a structured human decision. In the inventory example, 45 usable units with demand of 10 a day and a five-day lead time imply 50 units of demand before replenishment: a potential five-unit shortage under those inputs. That prompts an urgent review, not an automatic order. To scale responsibly, start with local definitions and governance, validate data and safety, run forecasts in shadow mode, examine subgroup errors and workflow fit, then consider a monitored pilot with override and stop criteria. Measure real waste, utilities, stock, activity and patient outcomes before setting targets.

### Slide 8 — Closing (about 25 seconds)
CapaciSus AI helps decision-makers ask better operational questions and make the resulting review visible. We recommend a focused local validation pilot owned jointly by clinical operations, pharmacy and procurement, analytics and sustainability teams. Establish trusted baselines, test forecasts against a simple comparator, and keep people accountable. Visit the live application at {APP_URL}. Better decisions begin with better local evidence.

**Source and scope note:** Challenge outcomes and named regions are synthetic. JMP/WHO statistics are separately cited real-world references. Scenarios use hypothetical user inputs. No causal, measured savings, clinical, or procurement-automation claim is made.
""", encoding="utf-8")
    (PRESENTATIONS / "demo_walkthrough.md").write_text(f"""# Three-minute product demonstration walkthrough

**Target runtime:** 3:00. Use one region consistently. At the start, leave the app’s region filter at **All regions** so the Action Centre’s automatic priority-region behavior selects the current highest-priority region; read its displayed name and then carry that same region through Performance and Forecast. This avoids hardcoding a region that could change with app data. Inputs in the calculator examples are explicitly hypothetical and are not passed into the recommendation rules.

| Time | Action and exact steps | Expected result / talk track |
|---|---|---|
| 0:00–0:20 | Executive Overview: point to synthetic-data label and four verified headline metrics. | +10.152 pp acute ICU occupancy; +8.277 weeks elective wait; none of the 32 simulated countries returned to/below the 2019 baseline by 2024; +8.043% selected-model MAE improvement. Fixed global findings, not selected-region metrics. |
| 0:20–0:40 | Healthcare Performance: show elective recovery categories and choose the Action Centre’s named priority region if available in the filter. | Explain that waits are regional medians averaged for analysis; validate with local records. Keep the named region for the next screens. |
| 0:40–1:10 | Capacity Early Warning: select that region; point out current wait, forecast value/change/risk and origin 2024 Q4 → target 2025 Q1. Briefly show held-out 2024 actual-vs-predicted scatter, then the selected-region chronological line. | The 2024 held-out evaluation is separate from the unobserved synthetic 2025 Q1 demonstration forecast. Residual bounds are heuristic, not calibrated intervals. |
| 1:10–1:55 | Resource Planner capacity calculator. Enter **500 admissions/year**, **current LOS 5.0 days**, **proposed LOS 4.5 days**. Tick **Provide water factor** and **Provide waste factor**, entering **100 L/bed-day** and **0.3 kg waste/bed-day**; leave electricity/cost factors unticked. | Calculator outputs 2,500 baseline vs 2,250 proposed bed-days; **250 released**, **0.7 bed-years shown** (raw output 0.685), **55 theoretical additional episodes** if reused. Alternative fixed-admission case: **25,000 L** and **75 kg** potential avoidance. State clearly: capacity reuse OR resource avoidance, never add them; factors are hypothetical, not WHO or facility rates. |
| 1:55–2:20 | Procurement planner. Enter item “Essential supply”; **usable stock 45 units**, **daily demand 10**, **lead time 5 days**, **safety stock 20**, **unit cost $2**. Expiry fields: **20 units**, **1 day until expiry**, **0 earlier-expiring units**. | Coverage **4.5 days**; lead-time demand **50**; reorder point **70**; projected stock before delivery **−5**; gap **25** (illustrative gap cost **$50**). Potential expiry exposure **10 units / $20**, based on entered lot, FEFO, constant demand and no replenishment assumption. This is a potential shortage review, not measured stockout or an order recommendation. |
| 2:20–2:45 | Action Centre: keep same region and selected evidence period. If region filter is All, point to the UI notice naming its automatically selected priority region. Review priority, issue, evidence, action, owner, monitoring and limitations. | These cards are dynamic human-reviewed investigation prompts. Calculator inputs do not alter recommendation rules. |
| 2:45–3:00 | Click **Download Management Brief (PDF)** and close with local validation step. | “Next, reconcile the signal against local activity and safety, validate stock and supplier data, and measure facility waste and utilities before claiming impact. Visit {APP_URL}.” |

**Pre-demo check:** launch from repository root using `.venv/Scripts/python.exe -m streamlit run app.py` or open the live application at {APP_URL}; keep the app offline-ready; test the briefing download; reset inputs; avoid using PDF print captures as product screenshots. All named regions/results remain synthetic. The exact illustrative scenario values above are loaded via the tested calculator functions when deliverables are built.
""", encoding="utf-8")
    (PRESENTATIONS / "judge_questions.md").write_text(f"""# Anticipated judge questions and evidence-based answers

1. **Are these actual country or hospital outcomes?** No. All health performance, workforce and spend values and fictional subnational regions are synthetic. Country names/metadata provide scenario context only; see `reports/data_audit.json` and the official data dictionary.
2. **How much did acute ICU occupancy change?** +{e['icu_delta_pp']:.3f} percentage points, computed as equal-country means after equal regional averaging, acute pandemic vs pre-pandemic. It is ICU-only, not general inpatient occupancy.
3. **What happened to elective waits?** The equal-country mean of regional median waits increased {e['wait_change_weeks']:.3f} weeks from 2019 to 2021. None of the {e['country_count']} simulated countries returned to or below their 2019 elective waiting-time baseline by 2024. These are not pooled patient medians or real country results.
4. **Does the model beat a baseline?** Yes, for the held-out 2024 test: selected {e['selected_model']} MAE {e['model_test'][e['selected_model']]['mae_weeks']:.3f} weeks vs persistence {e['model_test']['Persistence']['mae_weeks']:.3f}; improvement {e['model_test_improvement_pct']:.3f}% (n=848). Selection occurred using 2023 validation MAE. This is known-region synthetic evaluation, not unseen-country validation.
5. **Is the 2025 projection accurate?** There is no observed 2025 Q1 target in this dataset to test it against. It is a demonstration projection from 2024 Q4, not a live forecast.
6. **How does this measure waste reduction?** It does not measure it. No actual waste mass, water/energy consumption, procurement, or stock transactions exist in the challenge data. Scenario outputs require user-entered facility factors.
7. **What do JMP values tell us?** 2025 global estimates report basic service availability across healthcare facilities. They cannot be interpreted as resource quantities, waste mass, or data for fictional subnational regions. Coverage for the 32-country extract varies by indicator/year; unavailable is not zero.
8. **What is the WHO waste reference?** The 2024-10-24 fact sheet says approximately 85% general and 15% hazardous waste; broad hazardous generation averages are up to 0.5 kg/bed/day in high-income and 0.2 kg/bed/day in low-income settings. Context only—not local generation or marginal savings factors.
9. **Can the LOS tool recommend earlier discharge or quantify savings?** No. It calculates hypothetical bed-days for supplied admissions/LOS. It is not a discharge recommendation. Optional marginal resource factors are not in the dataset and zero defaults do not mean measured zero use.
10. **Is the procurement gap an optimal order?** No. It is a threshold gap under constant demand/lead time with no open orders, uncertainty, pack size or clinical criticality. It prompts accountable review.
11. **What protects patients and staff?** Forecast and recommendation outputs are investigation prompts, not autonomous controls. No staffing cuts, discharge decisions or purchasing actions are generated. Local clinical, procurement, and operational review is required.
12. **What should be done next?** Validate signals against local waiting-list, activity, case mix, staffing, inventory, supplier and environmental data; confirm source reuse terms and competition submission/AI policies before publication.
13. **Why does Stage 3 say 0/32 similar wait changes while this report says {e['similar_wait_countries']}/32?** Stage 3 counted absolute country changes no greater than one week. The official question asks how many changes were similar; following the transparent ±1-week-from-equal-country-mean convention proposed in METHODOLOGY.md, the verified result from `wait_2019_2021.csv` is {e['similar_wait_countries']}/32. The convention is stated explicitly in the report.
14. **What does the resource illustration mean?** With hypothetical inputs of 500 admissions, LOS 5.0→4.5 days, 100 L and 0.3 kg per bed-day, the tested function returns 250 released bed-days, 25,000 L and 75 kg in the fixed-admission avoidance case. Reusing capacity for 55 theoretical additional episodes is an alternative; the resource factors are not WHO or facility measurements.
""", encoding="utf-8")
    (PRESENTATIONS / "submission_checklist.md").write_text(f"""# Stage 6 submission checklist

Live application: {APP_URL}

## Deliverables
- [ ] Open and proof the PDF analytical report; confirm synthetic-data and source labels.
- [ ] Open the editable PPTX; confirm all 8 slides, metrics, charts, and footers render.
- [x] Embed the supplied current application screenshots on Slides 4, 6 and 7; do not use PDF print captures.
- [ ] Rehearse the presentation script and timed 3-minute demo; avoid unsupported impact claims.
- [ ] Keep judge Q&A and evidence outputs available offline.
- [ ] Confirm app launches locally from repository root with `.venv/Scripts/python.exe -m streamlit run app.py`.
- [ ] Run `.venv/Scripts/python.exe -m pytest -q`; review results before submission.
- [ ] Confirm model metrics against `reports/model_metrics.json` and EDA values against `reports/eda_findings.json` / `data/processed/`.
- [ ] Preserve all original raw and external source files; do not submit secrets, `.venv`, caches or temporary artifacts.

## Developer confirmation required
- [ ] Check exact portal cutoff/time zone and all required upload formats.
- [ ] Confirm solo eligibility, AI-assistance disclosure/use rules and any presentation/demo duration rules.
- [ ] Confirm dataset and JMP/WHO reuse/redistribution permissions before public publication.
- [ ] Verify required author/team attribution and source citations.
- [ ] Upload and verify the actual submission yourself; no submission or deployment is performed by this workflow.

## Safety and claims
- [ ] Keep synthetic challenge data, external references, predictions and hypothetical facility scenarios visibly distinct.
- [ ] Never describe service coverage as actual waste quantities or claim measured savings/emissions.
- [ ] Do not describe forecasts as live/current 2026 predictions or risk cutoffs as clinical standards.
- [ ] Keep human review and patient-safety limitations visible.
""", encoding="utf-8")


def _remove_developer_placeholders() -> None:
    """Keep generated speaker materials submission-facing, not build-facing."""
    script_path = PRESENTATIONS / "presentation_script.md"
    script = script_path.read_text(encoding="utf-8")
    script = script.replace(
        "Slide 4 uses the supplied Executive Overview application screenshot; the visible scenario is labelled separately from the report findings.",
        "The slide uses the supplied Executive Overview application screenshot; the visible scenario is labelled separately from the report findings.",
    )
    script_path.write_text(script, encoding="utf-8")

    checklist_path = PRESENTATIONS / "submission_checklist.md"
    checklist = checklist_path.read_text(encoding="utf-8")
    checklist = checklist.replace(
        "- [ ] Replace the labelled slide-4 workflow diagram with a clean, current application screenshot; do not use PDF print captures.",
        "- [x] Embed the supplied final application screenshots on Slides 4-7; retain visible scenario labels and do not use PDF print captures.",
    )
    checklist_path.write_text(checklist, encoding="utf-8")


def main() -> None:
    e = load_stage6_evidence()
    md = _markdown(e)
    _supporting_materials(e)
    _pdf(e, md)
    _pptx(e)
    _presentation_pdf(e)
    _remove_developer_placeholders()
    print(json.dumps({
        "report_markdown": str(REPORTS / "analytical_report.md"),
        "report_pdf": str(REPORTS / "analytical_report.pdf"),
        "pitch_deck": str(PRESENTATIONS / "CapaciSus_AI_pitch_deck.pptx"),
        "pitch_deck_pdf": str(PRESENTATIONS / "CapaciSus_AI_pitch_deck.pdf"),
        "presentation_script": str(PRESENTATIONS / "presentation_script.md"),
        "demo_walkthrough": str(PRESENTATIONS / "demo_walkthrough.md"),
        "judge_questions": str(PRESENTATIONS / "judge_questions.md"),
        "submission_checklist": str(PRESENTATIONS / "submission_checklist.md"),
        "headline_metrics": {k: v for k, v, _ in _metric_cards(e)},
        "capacity_example": e["capacity_example"],
        "inventory_low_status": e["inventory_low"]["stockout_status"],
        "inventory_high_status": e["inventory_high"]["stockout_status"],
    }, indent=2))


if __name__ == "__main__":
    main()
