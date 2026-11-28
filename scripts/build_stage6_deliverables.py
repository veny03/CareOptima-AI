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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.scenarios import calculate_capacity_scenario, calculate_inventory_scenario


REPORTS = ROOT / "reports"
PRESENTATIONS = ROOT / "presentations"
PRESENTATIONS.mkdir(exist_ok=True)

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
        "jmp": jmp,
        "jmp_coverage": jmp_coverage,
        "who": who,
        "who_values": who_values,
        "jmp_publication_date": external_sources["jmp_api"]["associated_2026_report_publication_date"],
        "external_retrieval_date": external_sources["who_health_care_waste"]["retrieval_date"],
        "data_audit": _json("reports/data_audit.json"),
        "external_audit": _json("reports/external_data_audit.json"),
        "capacity_example": capacity,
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
    return f"""# CareOptima AI — Healthcare capacity, supplies and sustainability

**Board analytical report | 28 November 2026**  
*Deliver more care. Waste fewer resources.*

> **Data boundary.** The 2018–2024 performance, workforce and spending values and all named health-system regions are synthetic hackathon scenario data, not actual country or provider outcomes. JMP and WHO figures below are real-world external references and remain separate. Forecasts refer to a synthetic 2025 Q1 target. Calculator examples are hypothetical facility inputs, not observed effects.

## Executive decision

### Headline recommendation
Use the application as a **human-reviewed investigation and planning aid**: prioritize local validation of elective waiting-time and capacity signals; pair any capacity scenario with patient-safety and quality review; and establish facility-level stock, procurement, waste-mass, water and energy baselines before claiming sustainability or savings outcomes. Do not treat synthetic evidence as national performance or authorize automatic staffing, discharge or purchasing decisions.

### Four verified findings
1. **ICU occupancy rose by {e['icu_delta_pp']:.3f} percentage points** from the pre-pandemic to acute-pandemic phase. This is an equal-country average of regional means in the synthetic data; ICU occupancy is not general-bed occupancy.
2. **Average regional median elective waits increased by {e['wait_change_weeks']:.3f} weeks** between 2019 and 2021 ({e['wait_2019_weeks']:.3f} to {e['wait_2021_weeks']:.3f} weeks). This is not a pooled patient median.
3. **{e['strict_recovered']} of {e['country_count']} countries** had an equal-region mean 2024 wait at or below its 2019 baseline. The analytical categories were {e['recovery_counts'].get('partial_recovery', 0)} partial, {e['recovery_counts'].get('substantial_recovery', 0)} substantial and {e['recovery_counts'].get('worsened', 0)} worsened. These are synthetic comparisons, not actual country outcomes.
4. The validation-selected **{s}** reduced held-out 2024 MAE by **{e['model_test_improvement_pct']:.3f}%** versus persistence ({m['mae_weeks']:.3f} vs {p['mae_weeks']:.3f} weeks; n={m['n']}). The evaluation covers later quarters in known fictional regions; it is not a live 2026 forecast.

The overview values above are fixed global analytical results. Country/region filters in the application change selected-scope views, but not held-out model metrics or external JMP references.

## Evidence and analysis

### 1. Acute capacity and emergency access
During the acute-pandemic phase, mean synthetic ICU occupancy was {e['acute']['icu_occupancy_pct']:.2f}% vs {e['pre']['icu_occupancy_pct']:.2f}% pre-pandemic (+{e['icu_delta_pp']:.3f} pp). Emergency department four-hour disposition performance (admitted, transferred or discharged within four hours) reached its series minimum at **{e['ed_quarter']} ({e['ed_value_pct']:.3f}%)**. Recorded respiratory-consultation indicator averaged {e['respiratory'].loc['Pre-Pandemic','respiratory_illness_pct']:.3f}% pre-pandemic, {e['respiratory'].loc['Acute Pandemic','respiratory_illness_pct']:.3f}% acute and {e['respiratory'].loc['Post-Pandemic','respiratory_illness_pct']:.3f}% post-pandemic; the declared ±0.1 pp return convention first matched in 2023 Q1. These are descriptive scenario trajectories; the data do not identify causes or provide general inpatient occupancy/admissions.

**Operational interpretation:** use the app’s ICU, ED and elective signals to focus local review—not to infer ward capacity, clinical harm or causal pandemic effects. Confirm demand, case mix, staffing and safe capacity using provider records.

### 2. Elective access and recovery
The global equal-country mean of country-level regional median waits increased from **{e['wait_2019_weeks']:.3f} weeks (2019)** to **{e['wait_2021_weeks']:.3f} weeks (2021)**, then the country recovery file records {e['strict_recovered']}/{e['country_count']} strictly back at the 2019 mean in 2024. Recovery is calculated as (2021–2024)/(2021–2019); categories are analytical conventions, not service standards. The UK synthetic 2024 wait mean is {e['uk_2024_gap_weeks']:.3f} weeks above its own 2019 baseline. Germany is {e['germany_2024_gap_weeks']:.3f} weeks above baseline, still not meeting the strict ≤2019 test. Neither represents a real national waiting list.

**Operational interpretation:** use country/region trajectories to select questions for local waiting-list validation and pathway review. The average of regional medians is not a pooled patient median and has no patient-level denominator.

### 3. Spending, workforce and peer context
The synthetic workforce survey series (annual Q4) peaks at **{e['burnout_peak_index']:.3f} index points in {e['burnout_peak_year']}**. Pooled vacancy–burnout Pearson r is {e['pooled_vacancy_burnout_r']:.4f} across {e['pooled_vacancy_burnout_n']:,} repeated region-year observations; the association is not causal and repeated regions are not independent. Synthetic expenditure is nominal annualized USD per person, not inflation- or PPP-adjusted. App comparisons use equal region means within country and equal-country comparisons for UK/EU; they are not budgets or efficiency scores. No single low-spend/high-access ratio establishes efficiency or waste.

**Operational interpretation:** validate locally with staffing rosters, workload, prices, case mix and service volumes. Do not infer that reducing staff or spending improves performance.

### 4. Long-running recorded disease indicators
The analysis includes WHO-region time series for synthetic recorded cardiovascular prevalence and age-adjusted diabetes prevalence, plus crude recorded cancer incidence comparisons by income group. These are generated scenario values. Cardiovascular and cancer indicators are crude and age-sensitive; recorded diagnoses depend on detection and reporting. Diabetes is defined for adults aged 20–79 and age-adjusted in the source. They do not establish true disease burden, causal drivers or service demand. The app retains the breakdowns for context rather than country league tables.

### 5. Forecast evidence
Prediction unit: one fictional region-quarter, predicting that same region’s next consecutive quarter median elective wait. Split chronologically by target year: train through 2022 (n={e['model_split_counts']['train']}), validation 2023 (n={e['model_split_counts']['validation']}) and held-out test 2024 (n={e['model_split_counts']['test']}). Features use only values available at origin; workforce observations are strictly earlier than the origin. {s} was selected using validation MAE, then evaluated after refit on train + validation. Test MAE/RMSE are **{m['mae_weeks']:.3f}/{m['rmse_weeks']:.3f} weeks**, versus persistence **{p['mae_weeks']:.3f}/{p['rmse_weeks']:.3f} weeks** (test R² {m['r2']:.3f}). Capacity Early Warning uses a complete held-out actual-versus-predicted scatter and a chronological actual/predicted line for one selected region, avoiding connections across regions within a quarter. The 2025 Q1 demonstration forecast has no realized target for comparison. Risk cutoffs are relative training-distribution rules, not clinical standards; residual bounds are heuristic, not calibrated intervals.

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

**Inventory calculator examples.** Both illustrative cases use constant demand of 10 units/day, 5-day lead time, 20-unit safety stock and $2/unit. In a low-risk hypothetical input (stock 140), coverage is {e['inventory_low']['coverage_days']:.1f} days; projected stock before delivery is {e['inventory_low']['projected_stock_before_delivery_units']:.0f}; the configured 70-unit reorder point does not trigger. In a high-risk input (stock 45), coverage is {e['inventory_high']['coverage_days']:.1f} days; projected stock at delivery is {e['inventory_high']['projected_stock_before_delivery_units']:.0f}; the reorder point gap is {e['inventory_high']['reorder_point_gap_units']:.0f} units; and the entered expiry lot has {e['inventory_high']['potential_expiry_exposure_units']:.0f} units of potential expiry exposure under FEFO. These are computed through the app’s tested function, not real stockouts or an optimized order quantity. The simple model omits open orders, uncertainty, pack sizes and clinical criticality.

### Recommended management actions
1. **Validate the signal before acting:** link selected synthetic performance views to local wait-list, activity, staffing, case-mix and safety measures.
2. **Protect patients:** treat LOS scenarios only as questions for multidisciplinary pathway review; monitor readmissions and outcomes; no target or discharge action follows from this analysis.
3. **Build an operational inventory baseline:** record usable stock, demand, supplier lead-time variability, outstanding orders, expiry, pack sizes and item criticality. Use pharmacist/procurement review and FEFO; do not make an automatic order from the calculator.
4. **Measure sustainability at source:** capture waste by stream and mass, segregation, water and energy consumption, and procurement/expiry losses at facility level before estimating footprint or savings. Use JMP service coverage only as external context.
5. **Keep humans accountable:** Action Centre cards expose priority, detected issue, evidence, action, owner, monitoring measure and limitation; recommendations are investigation prompts.

## Methods, reproducibility and limitations
Data grain and definitions follow `docs/DATA_DICTIONARY.md`; all five challenge analysis areas follow `METHODOLOGY.md`. Country comparison convention is equal regional observations within country then equal-country weighting unless specified. Performance is quarterly; workforce is annual Q4. Waits are means of regional medians. Nominal annualized spend is neither inflation adjusted nor PPP. No records are invented or imputed for missing JMP estimates. Source audit and detailed outputs remain in `reports/`, `data/processed/` and `data/external/`.

Rebuild report, PDF, deck and materials: `.venv/Scripts/python.exe scripts/build_stage6_deliverables.py`. Run automated checks: `.venv/Scripts/python.exe -m pytest -q`. Launch locally: `.venv/Scripts/python.exe -m streamlit run app.py`.

**Scope limitation:** Results are descriptive and synthetic, model generalization beyond known fictional regions is not established, service-volume denominators are absent, and facility scenario results depend entirely on entered assumptions. The actual submission portal cutoff, AI-use rules, eligibility and data redistribution permission require developer confirmation.
"""


class MiniBars(Flowable):
    """Compact vector bar chart drawn directly into the PDF."""

    def __init__(self, labels: list[str], values: list[float], *, max_value: float | None = None, height: int = 120, suffix: str = ""):
        super().__init__()
        self.labels, self.values = labels, values
        self.width, self.height = 480, height
        self.max_value = max_value or max(values) * 1.15
        self.suffix = suffix

    def draw(self) -> None:
        c = self.canv
        left, right = 145, self.width - 58
        row_h = self.height / max(len(self.values), 1)
        c.setFont("Care", 8)
        for i, (label, value) in enumerate(zip(self.labels, self.values)):
            y = self.height - (i + 1) * row_h + row_h * .25
            c.setFillColor(colors.HexColor("#475569"))
            c.drawRightString(left - 8, y + 3, label[:28])
            w = max(0, (right - left) * float(value) / self.max_value)
            c.setFillColor(colors.HexColor("#16877C" if i % 2 == 0 else "#103A43"))
            c.roundRect(left, y, w, row_h * .5, 3, fill=1, stroke=0)
            c.setFillColor(colors.HexColor("#103A43"))
            c.drawString(left + w + 5, y + 3, f"{value:.1f}{self.suffix}")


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
    doc = BaseDocTemplate(str(out), pagesize=A4, rightMargin=17 * mm, leftMargin=17 * mm, topMargin=18 * mm, bottomMargin=18 * mm, title="CareOptima AI — Analytical Report", author="CareOptima AI")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main")

    def page_chrome(canvas, document):
        canvas.saveState()
        canvas.setFillColor(colors.HexColor("#103A43"))
        canvas.rect(0, A4[1] - 10 * mm, A4[0], 10 * mm, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Care-Bold", 8)
        canvas.drawString(17 * mm, A4[1] - 6.7 * mm, "CAREOPTIMA  /  HEALTH SYSTEMS INTELLIGENCE")
        canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.setFont("Care", 7)
        canvas.drawCentredString(A4[0] / 2, 9 * mm, "SYNTHETIC HACKATHON SCENARIO — NOT ACTUAL COUNTRY PERFORMANCE")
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
    styles.add(ParagraphStyle("Callout", fontName="Care-Bold", fontSize=10, leading=14, textColor=colors.HexColor("#103A43"), backColor=colors.HexColor("#EAF3F2"), borderPadding=9, spaceBefore=5, spaceAfter=8))
    story: list[Any] = []

    def p(text: str, style: str = "BodyCare"):
        story.append(Paragraph(text, styles[style]))

    def heading(text: str):
        p(text, "H1Care")

    def sub(text: str):
        p(text, "H2Care")

    def table(rows, widths=None):
        t = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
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
        story.append(t)
        story.append(Spacer(1, 7))

    p("CAREOPTIMA AI", "H2Care")
    p("Healthcare capacity,<br/>supplies &amp; sustainability", "Cover")
    p("Evidence-led analytical report for a regional health authority", "Deck")
    p("Board decision support | 28 November 2026 | 2018–2024 scenario analysis", "SmallCare")
    story.append(Spacer(1, 7 * mm))
    p("SYNTHETIC DATA — NOT ACTUAL COUNTRY PERFORMANCE", "Callout")
    p("Performance, workforce, spending and fictional regions are simulated for the hackathon. Real JMP/WHO references and hypothetical facility scenarios are kept separate. Forecasts are synthetic and stop at a 2025 Q1 demonstration target.")
    story.append(Spacer(1, 5 * mm))
    heading("Executive decision")
    p("Use CareOptima to direct human-reviewed local investigations—not as an autonomous clinical, staffing or purchasing system. Validate capacity and waiting-list signals with provider data; establish facility inventory and environmental baselines before estimating waste or resource savings.", "Callout")
    for value, label, note in _metric_cards(e):
        table([[Paragraph(value, styles["H2Care"]), Paragraph(label, styles["H2Care"])], [Paragraph(note, styles["SmallCare"]), ""]], [42 * mm, 125 * mm])
    p("Findings are fixed global scenario results. Country/region filters affect selected-scope views, not the model’s fixed held-out test or independently sourced JMP references.", "SmallCare")
    heading("Four quantified findings")
    p(f"1. ICU occupancy increased {e['icu_delta_pp']:.3f} percentage points in the acute phase vs pre-pandemic. ICU occupancy is not general ward occupancy.")
    p(f"2. The mean of regional median elective waits rose {e['wait_change_weeks']:.3f} weeks from 2019 to 2021.")
    p(f"3. {e['strict_recovered']}/{e['country_count']} countries had not strictly returned to or below their 2019 wait baseline by 2024.")
    p(f"4. Validation-selected {e['selected_model']} lowered held-out 2024 MAE {e['model_test_improvement_pct']:.3f}% vs persistence.")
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
    p(f"Using the stated similarity convention (country 2019–2021 change within ±1 week of the global mean shock), {e['similar_wait_countries']}/{e['country_count']} countries had a similar change.")
    p(f"Using the published similarity convention (country change within ±1 week of the global mean shock), {e['similar_wait_countries']}/{e['country_count']} countries had a similar change.")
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

    heading("5 | Capacity early warning")
    p("The selected next-quarter model predicts the same fictional region’s next-quarter median elective wait using only information available at forecast origin. Workforce survey rows are strictly earlier than the origin because publication timing is unknown.")
    m = e["model_test"][e["selected_model"]]
    pers = e["model_test"]["Persistence"]
    rid = e["model_test"]["Ridge"]
    table([["2024 held-out evaluation", "MAE · weeks", "RMSE · weeks", "R²", "n"], ["Persistence", f"{pers['mae_weeks']:.3f}", f"{pers['rmse_weeks']:.3f}", f"{pers['r2']:.3f}", str(pers['n'])], ["Ridge", f"{rid['mae_weeks']:.3f}", f"{rid['rmse_weeks']:.3f}", f"{rid['r2']:.3f}", str(rid['n'])], [e["selected_model"], f"{m['mae_weeks']:.3f}", f"{m['rmse_weeks']:.3f}", f"{m['r2']:.3f}", str(m['n'])]], [52 * mm, 32 * mm, 34 * mm, 24 * mm, 25 * mm])
    story.append(MiniBars(["Persistence MAE", "Ridge MAE", f"{e['selected_model']} MAE"], [pers["mae_weeks"], rid["mae_weeks"], m["mae_weeks"]], max_value=1.35, suffix=" weeks"))
    p(f"Chronological targets: train through 2022 (n={e['model_split_counts']['train']}), validate 2023 (n={e['model_split_counts']['validation']}), held-out test 2024 (n={e['model_split_counts']['test']}). {e['selected_model']} was selected by validation MAE; test improvement vs persistence is {e['model_test_improvement_pct']:.3f}%.")
    p("The 2024 Q4→2025 Q1 forecasts are a demonstration with 212 fictional-region projections and no realized 2025 target comparison. This is not a live 2026 forecast. Test regions are known historical regions, not unseen-country generalization. The relative risk threshold is not clinical; residual bounds are heuristic and not calibrated prediction intervals.", "Callout")
    story.append(PageBreak())

    heading("6 | Sustainability intelligence: SDG 12")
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

    heading("7 | Resource and procurement scenarios")
    p("All figures in this section are generated by the same tested functions used by the Resource & Procurement Planner. User inputs below are deliberately labeled hypothetical, not estimated from challenge data.")
    sub("Bed-day calculator · illustrative inputs only")
    c = e["capacity_example"]
    table([["Hypothetical input/output", "Computed result"], ["Annual admissions; LOS", f"500; 5.0 → 4.5 days"], ["Baseline bed-days", f"{c['baseline_occupied_bed_days']:,.0f}"], ["Proposed bed-days at fixed admissions", f"{c['proposed_occupied_bed_days_fixed_admissions']:,.0f}"], ["Potential capacity released", f"{c['bed_days_released']:,.0f} bed-days / {c['equivalent_full_year_beds']:.3f} bed-years"], ["Theoretical additional episodes if redeployed", str(c["theoretical_additional_episodes"])], ["Entered marginal water/energy/waste/cost factors", "Not supplied — no resource savings estimated"]], [100 * mm, 67 * mm])
    p("Capacity reuse and potential avoided variable resource consumption are alternatives, not simultaneous guaranteed benefits. Any proposed pathway change needs clinically appropriate LOS and multidisciplinary safety/quality review. Zero default factors do not measure zero consumption.")
    sub("Inventory planner · two hypothetical stock cases")
    lo, hi = e["inventory_low"], e["inventory_high"]
    table([["Entered case", "Coverage", "Reorder point", "Projected at delivery", "Review gap", "Status"], ["Lower-risk illustration · stock 140", f"{lo['coverage_days']:.1f} d", f"{lo['reorder_point_units']:.0f}", f"{lo['projected_stock_before_delivery_units']:.0f}", f"{lo['reorder_point_gap_units']:.0f}", "No trigger"], ["Higher-risk illustration · stock 45", f"{hi['coverage_days']:.1f} d", f"{hi['reorder_point_units']:.0f}", f"{hi['projected_stock_before_delivery_units']:.0f}", f"{hi['reorder_point_gap_units']:.0f}", "Potential pre-delivery stockout"]], [44 * mm, 24 * mm, 25 * mm, 31 * mm, 23 * mm, 36 * mm])
    p(f"Both cases use hypothetical demand 10 units/day, lead time 5 days, safety stock 20 units and unit cost $2. High-risk illustration: reorder gap cost ${hi['illustrative_gap_cost']:.0f}; potential expiry exposure {hi['potential_expiry_exposure_units']:.0f} units under entered lot/FEFO assumptions. This is a review signal—not an actual stockout, optimal order, or measured waste.")
    p("Simple-mode limitations: constant demand/lead time, no open orders or backorders, uncertainty, pack sizes or criticality. A real procurement decision requires facility and supplier data plus accountable procurement/pharmacy review.", "Callout")
    story.append(PageBreak())

    heading("8 | Action Centre, decisions and sources")
    p("The final application provides six linked workspaces: Executive Overview, Healthcare Performance, Capacity Early Warning, Sustainability Intelligence, Resource & Procurement Planner and Action Centre. The Action Centre recommendation cards structure priority, detected issue, quantified evidence, action, accountable stakeholder, monitoring indicator and limitations. Selecting all regions can trigger automatic identification of a priority region; the UI communicates this behavior. Recommendations remain human-reviewed prompts.")
    sub("Suggested board resolution")
    p("Approve a short local validation exercise using real activity, waiting-list, workforce, stock, procurement and environmental records. Ask operational and clinical owners to confirm definitions, denominator, date, patient-safety guardrails and data quality; use scenario tools only after local facility values are entered. Require a measured baseline before setting savings or SDG 12 targets.", "Callout")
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
    tf = brand.text_frame; tf.text = "CAREOPTIMA  /  HEALTH SYSTEMS INTELLIGENCE"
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
        _text(slide,x+w*.3+bw+.08,yy+.01,w*.13,row*.55,f"{val:.1f}{suffix}",9,TEAL,True)


def _pptx(e: dict[str, Any]) -> None:
    prs=Presentation(); prs.slide_width=Inches(13.333); prs.slide_height=Inches(7.5)
    prs.core_properties.title="CareOptima AI | Board pitch"
    prs.core_properties.subject="Healthcare capacity, supplies and sustainability decision support"

    s=_slide_base(prs,1,"Board pitch")
    _text(s,.75,1.25,11.8,.38,"10ALYTICS GLOBAL HACKATHON  |  HEALTH TRACK · SDG 12",12,ACCENT,True)
    _text(s,.75,1.95,11.7,1.2,"Deliver more care.\nWaste fewer resources.",34,TEAL,True)
    _text(s,.8,4.15,10.9,.75,"CareOptima AI — evidence-led operations intelligence,\nscenario planning and human-reviewed action.",19,SLATE)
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
    prs.save(PRESENTATIONS / "CareOptima_AI_pitch_deck.pptx")


def _supporting_materials(e: dict[str, Any]) -> None:
    (REPORTS / "analytical_report.md").write_text(_markdown(e), encoding="utf-8")
    (PRESENTATIONS / "presentation_script.md").write_text(f"""# 5-minute presentation script

**Opening (30 sec)** — CareOptima asks how providers can serve more patients while protecting essential supplies and reducing avoidable waste. Our answer is an evidence-to-decision workflow, not an automated clinical or purchasing tool.

**Evidence boundary (35 sec)** — The 2018–2024 performance, staffing and spending data cover 32 countries and 212 fictional regions, but every outcome is synthetic. We keep real JMP/WHO reference data separate and label facility calculator values as hypothetical.

**What the scenario says (75 sec)** — Acute-phase ICU occupancy rose {e['icu_delta_pp']:.1f} percentage points. Average regional median elective waits rose {e['wait_change_weeks']:.1f} weeks from 2019 to 2021; by 2024, {e['strict_recovered']} of {e['country_count']} countries were strictly at or below baseline. Those are scenario signals, not real national results.

**Forecast and product (70 sec)** — The validation-selected {e['selected_model']} improves 2024 held-out MAE by {e['model_test_improvement_pct']:.1f}% against persistence. The test uses later quarters in known fictional regions; the app’s 2025 Q1 projection is not a live forecast. Then show the selected region, forecast origin/target, resource calculator and Action Centre. Explicitly distinguish the illustrative bed-day release and inventory review from measured impact.

**SDG 12 and close (50 sec)** — JMP’s 2025 global facility service estimates provide context but do not measure waste mass. Our dataset has no stock, procurement transactions, actual waste, water or energy use. We recommend a local baseline and human-reviewed operational validation before setting impact targets. CareOptima helps teams ask better questions; facility evidence and accountable decisions must supply the answers.
""", encoding="utf-8")
    (PRESENTATIONS / "demo_walkthrough.md").write_text("""# Three-minute product demonstration walkthrough

Use the final local app build. Do not present synthetic observations as real country outcomes. Demo target: 3:00.

| Time | Workspace and action | Talk track |
|---|---|---|
| 0:00–0:20 | Executive Overview. Point to the four computed headline metrics and scope label. | “These are fixed global synthetic-scenario findings. The interface distinguishes them from selected-region results.” |
| 0:20–0:55 | Healthcare Performance. Show ICU/ED or elective recovery; select one country/region. | “The pattern is an investigation prompt; waits are averages of regional medians, not pooled patient waits.” |
| 0:55–1:25 | Capacity Early Warning. Select a fictional region; show current wait, forecast, target quarter, risk, complete held-out actual-vs-predicted scatter, and that region’s chronological actual/predicted line. | “Forecast is origin 2024 Q4 to target 2025 Q1 in the synthetic scenario; the 2024 test evaluation is separate. The selected-region line avoids joining different regions within a quarter.” |
| 1:25–1:45 | Sustainability Intelligence. Show global JMP 2025 bars and coverage counts/source year. | “This measures facility service availability. Missing country-year indicators are unavailable, not zero; these are not fictional-region observations.” |
| 1:45–2:25 | Resource & Procurement Planner. Demonstrate a positive LOS reduction, then a zero-reduction reset if time allows; show inventory current stock vs lead-time demand/reorder threshold and an illustrative risk case. | “The calculator uses facility inputs. Capacity reuse and avoided consumption are alternatives; stock review is not an optimized order or measured stockout.” |
| 2:25–2:50 | Action Centre. Select a region and show priority, evidence, recommended investigation, owner, monitoring indicator and limitations; point out all-region priority selection behavior. | “Recommendations stay human-reviewed; the selected evidence period and region are explicit.” |
| 2:50–3:00 | Return to the executive recommendation. | “Next step: validate with local activity, safety, inventory and environmental data.” |

**Before starting:** ensure the app opens, choose a region with forecast output, avoid relying on live internet, keep `reports/model_metrics.json` and source audit available for judge follow-up. If PDF printing is discussed, note that application layout was checked at desktop width and printed page width is a separate concern.
""", encoding="utf-8")
    (PRESENTATIONS / "judge_questions.md").write_text(f"""# Anticipated judge questions and evidence-based answers

1. **Are these actual country or hospital outcomes?** No. All health performance, workforce and spend values and fictional subnational regions are synthetic. Country names/metadata provide scenario context only; see `reports/data_audit.json` and the official data dictionary.
2. **How much did acute ICU occupancy change?** +{e['icu_delta_pp']:.3f} percentage points, computed as equal-country means after equal regional averaging, acute pandemic vs pre-pandemic. It is ICU-only, not general inpatient occupancy.
3. **What happened to elective waits?** The equal-country mean of regional median waits increased {e['wait_change_weeks']:.3f} weeks from 2019 to 2021. By 2024, {e['strict_recovered']}/{e['country_count']} were strictly at/below their 2019 equal-region mean. These are not pooled patient medians or real country results.
4. **Does the model beat a baseline?** Yes, for the held-out 2024 test: selected {e['selected_model']} MAE {e['model_test'][e['selected_model']]['mae_weeks']:.3f} weeks vs persistence {e['model_test']['Persistence']['mae_weeks']:.3f}; improvement {e['model_test_improvement_pct']:.3f}% (n=848). Selection occurred using 2023 validation MAE. This is known-region synthetic evaluation, not unseen-country validation.
5. **Is the 2025 projection accurate?** There is no observed 2025 Q1 target in this dataset to test it against. It is a demonstration projection from 2024 Q4, not a live forecast.
6. **How does this measure waste reduction?** It does not measure it. No actual waste mass, water/energy consumption, procurement, or stock transactions exist in the challenge data. Scenario outputs require user-entered facility factors.
7. **What do JMP values tell us?** 2025 global estimates report basic service availability across healthcare facilities. They cannot be interpreted as resource quantities, waste mass, or data for fictional subnational regions. Coverage for the 32-country extract varies by indicator/year; unavailable is not zero.
8. **What is the WHO waste reference?** The 2024-10-24 fact sheet says approximately 85% general and 15% hazardous waste; broad hazardous generation averages are up to 0.5 kg/bed/day in high-income and 0.2 kg/bed/day in low-income settings. Context only—not local generation or marginal savings factors.
9. **Can the LOS tool recommend earlier discharge or quantify savings?** No. It calculates hypothetical bed-days for supplied admissions/LOS. It is not a discharge recommendation. Optional marginal resource factors are not in the dataset and zero defaults do not mean measured zero use.
10. **Is the procurement gap an optimal order?** No. It is a threshold gap under constant demand/lead time with no open orders, uncertainty, pack size or clinical criticality. It prompts accountable review.
11. **What protects patients and staff?** Forecast and recommendation outputs are investigation prompts, not autonomous controls. No staffing cuts, discharge decisions or purchasing actions are generated. Local clinical, procurement, and operational review is required.
12. **What should be done next?** Validate signals against local waiting-list, activity, case mix, staffing, inventory, supplier and environmental data; confirm source reuse terms and competition submission/AI policies before publication.
""", encoding="utf-8")
    (PRESENTATIONS / "submission_checklist.md").write_text("""# Stage 6 submission checklist

## Deliverables
- [ ] Open and proof the PDF analytical report; confirm synthetic-data and source labels.
- [ ] Open the editable PPTX; confirm all 8 slides, metrics, charts, and footers render.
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


def main() -> None:
    e = load_stage6_evidence()
    md = _markdown(e)
    _supporting_materials(e)
    _pdf(e, md)
    _pptx(e)
    print(json.dumps({
        "report_markdown": str(REPORTS / "analytical_report.md"),
        "report_pdf": str(REPORTS / "analytical_report.pdf"),
        "pitch_deck": str(PRESENTATIONS / "CareOptima_AI_pitch_deck.pptx"),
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
