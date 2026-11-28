# CareOptima AI — Product specification

**Tagline:** Deliver more care. Waste fewer resources.
**Track:** Health — Healthcare Capacity, Supplies and Waste. SDG 12, complementary SDG 3.
**Audience:** Regional health authority board and healthcare operations analysts; secondary users include hospital administrators, procurement managers and sustainability officers.
**Problem:** How can healthcare providers increase patient capacity and improve essential supply availability while reducing avoidable procurement, waste and environmental impact?
**Product:** A local-first Streamlit decision-support application connecting descriptive and diagnostic analytics, a validated next-quarter waiting-time model, resource and procurement scenarios, and human-reviewed management recommendations.

## Source of truth
Read `docs/CHALLENGE_BRIEF.docx` and `docs/DATA_DICTIONARY.md` (also accept files at root if already placed there). Official brief requires a professional analytical report with 3–5 quantified executive findings, a headline board recommendation, detailed labelled visualisations of capacity, supply availability, wastage/procurement and environmental impact, method notes, and actionable scenario-specific insights with caveats. The official five analysis areas are listed in METHODOLOGY.md. Do not substitute the application for the report.

## Data layers
- Official raw CSVs: country (32 rows), date (28), health_system (212), fact_health_performance (5,936), workforce (1,484). 2018 Q1–2024 Q4. All health performance/workforce/spending observations are synthetic.
- Optional external references: WHO/UNICEF JMP healthcare-facility WASH/waste management indicators (https://washdata.org/), WHO healthcare waste fact sheet (https://www.who.int/news-room/fact-sheets/detail/health-care-waste). Confirm current source, year, coverage and terms; download only if feasible and authorized. These are not measures of actual waste quantities in the fictional regions. Stop after a 25-minute acquisition timebox; use verified source statistics or an explicit data-gap note instead of invented data. No live API dependency.
- Facility-specific input layer: admissions, length of stay, optional beds, marginal avoidable resource use per bed-day, inventory stock, daily demand, lead time, safety stock, expiry horizon, unit cost. All defaults labelled illustrative.

## MVP user experience
Use a single Streamlit entrypoint with sidebar navigation, tabs or consolidated pages. Six logical views; merge into four pages if time is limited. Default to a global summary and clear demo path; country/region/time filters should apply consistently where relevant. Show selection scope, units, denominators and source labels. Do not use global filters that silently alter model test metrics or external data scope.

### 1. Executive overview (essential)
- Data coverage and 3–5 computed findings; a clear management recommendation.
- Pandemic access/capacity trends and latest priority signals.
- Clearly labelled source and limitations. Do not rely on hard-coded earlier estimates.

### 2. Healthcare performance (essential)
- All five official analysis areas: acute care shock, elective backlog, spending, workforce, disease trends.
- Interactive charts with phase/year and country selection. Include mandatory UK/EU and Nordic/Germany comparisons specified by brief.
- Capacity strain (three service indicators), separate workforce pressure, elective recovery rate and remaining gap.
- Simple peer benchmarking by income group of spending/staff/beds and access/readmission/length of stay. No unsupported efficiency rankings or waste claims.

### 3. Predictive intelligence (essential if valid)
- Predict next-quarter regional median elective wait using only data available at origin.
- Compare persistence baseline against Ridge. Validation and chronological test metrics, held-out actual/predicted chart, transparent feature interpretation and selected region forecast.
- If ML fails to improve on persistence, state it and use the better validated baseline. Do not hide an unfavorable result. Latest forecast is for 2025 Q1 in the synthetic scenario, NOT a live 2026 forecast.

### 4. Sustainability intelligence (small, optional separate page)
- Show verified external indicators/benchmarks independently with sources, dates and coverage. Clearly explain that national WASH service coverage is not facility waste volume.
- If external data cannot be acquired, integrate a sourced reference note and data-gap panel into the resource planner. Do not block app startup.

### 5. Resource and procurement planner (essential)
- Bed-day release calculator with current/proposed stay, admissions, optional marginal water/waste/energy/cost factors; distinguish fixed-admissions savings scenario from redeployment to additional patient capacity. Explain quality and safety constraints.
- Inventory planner: stock coverage, reorder point, projected stock at delivery, stock-gap cost, simple expiry-risk estimate and FEFO (first expiry, first out) guidance. Use illustrative inputs only unless the user supplies facility values. Explicit constant demand/lead-time assumptions, no outstanding orders in simple mode. Never call the gap an optimal order quantity.
- Support zero/invalid inputs safely; no negative consumption, unrealistic stay or division by zero.

### 6. Action centre (essential, can be integrated into overview)
- Transparent rules with evidence, threshold, recommended investigation, responsible role and safety caveat. Use measured indicators from selected scope; avoid asserting root causes.
- Examples: poor access with high vacancy/burnout -> workforce and elective workflow audit; spending rises while waits rise -> examine case mix, input prices and delivery bottlenecks; prolonged stay with readmissions -> investigate discharge coordination while protecting safety; modeled wait deterioration -> review capacity plan; projected stockout -> procurement review/redistribution; expiry risk -> FEFO and redistribution review.
- Download concise board brief as Markdown or CSV; PDF only if straightforward. No email automation in initial MVP.

## Design and stack
Professional healthcare SaaS: deep teal #103A43, accent teal #16877C, slate neutrals, amber/red for meaningful warnings, readable chart labels, accessible status text, consistent spacing. Prefer native Streamlit and Plotly to complicated custom CSS. Python 3.12, pandas, numpy, scipy, scikit-learn, joblib, Streamlit, Plotly, pytest. No API keys needed for core app.

## Deliverables
1. Required professional analytical report, ideally PDF (export from verified Markdown/Word/HTML if appropriate). Include actual values, figures, methods, assumptions, recommendations and synthetic labels.
2. Working local Streamlit prototype, deployable to Streamlit Community Cloud if dataset permissions and time allow.
3. Source code, requirements, README with exact commands, methodology and limitations, reproducible analysis script/notebook, model evaluation outputs and unit tests.
4. Concise 7–8 slide pitch or speaking outline; demo recording only if submission requires it.

## Suggested repository (adapt to actual existing files)
```
CareOptima-AI/
  AGENTS.md  PROJECT_SPEC.md  METHODOLOGY.md  IMPLEMENTATION_PLAN.md
  README.md  requirements.txt  .gitignore  app.py
  data/raw/        # five supplied CSVs, immutable
  data/external/   # optional, source metadata
  data/processed/  # generated analysis outputs
  docs/            # official brief and dictionary
  src/             # loader, analytics, prediction, simulator, recommendations
  notebooks/       # optional reproducible notebook, script is acceptable for MVP
  models/          # trusted locally generated model and metadata, if persisted
  reports/         # report, charts, metrics
  tests/           # focused checks
```

## Exclusions and success criteria
Skip accounts, databases, external APIs at runtime, separate frontend/backend, n8n, chatbot, advanced forecasting, emissions calculator without verified factors, and elaborate visuals. Success means the report is complete, the app runs, the five analysis areas and scenario tools are functional, model performance is honestly evaluated, and the developer can demonstrate evidence -> decision -> potential impact. Check official submission rules, exact cutoff, solo eligibility, AI-assistance and public data permissions separately; these have not been independently confirmed.
