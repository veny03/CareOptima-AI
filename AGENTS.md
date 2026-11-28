# CareOptima AI — Agent instructions

## Mission and constraints
Build a working, defensible healthcare operations decision-support MVP for the 10Alytics Global Hackathon Health Track (SDG 12). One developer, seven hours total, deadline Sunday 29 November 2026 (exact portal cutoff must be checked by developer). Read PROJECT_SPEC.md, METHODOLOGY.md, IMPLEMENTATION_PLAN.md and the official challenge brief/data dictionary before implementation. Official requirements take precedence over proposed enhancements. Work only on the stage explicitly requested. Do not expand scope without approval.

## Environment
- Windows PowerShell, Python 3.12.10, project-local `.venv`. Prefer `python -m pip ...` after activation, or `.\.venv\Scripts\python.exe` when activation is unavailable. Do not use global pip or reinstall Python.
- Use pandas, numpy, scipy, scikit-learn, plotly, streamlit, joblib, pytest. Add python-docx if needed to read the brief; add Jupyter/nbformat only if required. Avoid heavy ML frameworks, Docker, a separate API, databases, authentication, paid APIs, LLMs and n8n for the MVP.
- Use relative paths anchored to the repository, deterministic random seeds, explicit data types and clear function names. Use simple Python modules, avoid unnecessary abstractions. Record exact installed versions in a reproducibility file or pinned requirements after testing. Never commit `.venv`, secrets or temporary caches.
- Preserve raw files; never overwrite them. Inspect existing structure before creating files. Support the supplied performance filename `fact_health_performance.csv` (dictionary calls it health_performance.csv). If files are in a different location, report and adapt explicitly; do not create duplicate data copies silently.
- Do not publish the datasets or repository until the developer has confirmed competition permissions. Do not push, deploy, submit or change remote settings without explicit authorization.

## Scientific and ethical rules
- The official dataset is synthetic; all performance, spending, workforce values and fictional regions must be described as simulated. Use a visible synthetic-data label on every relevant chart, table, prediction and report. No claims about actual national healthcare outcomes.
- Separate real external reference indicators from the synthetic analytics and user-entered/hypothetical scenarios. Record provenance, reference year, units, coverage, retrieval date and license/terms where available. No synthetic-to-real causal claims or combined misleading rankings.
- Never invent data, metrics, model results, citations or successful tests. Compute values from the supplied files, preserve exact definitions, and report actual errors and limitations. Reproduce earlier conversational findings; they are not verified inputs.
- The data contains no actual admissions counts, general inpatient bed occupancy, stock levels, procurement transactions, waste quantities, energy or water consumption. ICU occupancy cannot substitute for general bed occupancy. Do not claim measured savings, avoided emissions or stockout forecasts using the official dataset.
- Never infer causation from correlation, interpret recorded disease as true burden without caveats, or recommend unsafe staffing cuts, accelerated discharges or reduced essential supplies. Recommendations are transparent human-reviewed investigation prompts, not autonomous clinical or purchasing decisions.
- Respect quarterly performance versus annual Q4 workforce grain, annualised units, population weights and aggregation caveats. Do not leak future observations into forecasts. No seasonal modelling by default: the dictionary explicitly states no designed seasonal pattern.

## Implementation workflow
1. Read inputs and inspect repository. Report facts, missing files and unexpected schemas.
2. Implement only the requested stage in small, testable units. Share a short plan before changes. Avoid destructive commands, external publication and installation outside the virtual environment.
3. Execute the code, verify expected outputs, run tests and correct errors. If execution is blocked, explicitly report it; do not label untested work complete.
4. At the end of each stage report changed files, commands actually run, measured results, tests passed/failed, limitations and the smallest next step. Stop before the next stage until the developer authorizes it.
5. Keep the application usable when optional external data, a model artifact or internet access is absent. Fail clearly rather than presenting invented values.

## Definition of done
A working reproducible analysis and Streamlit app; report addressing every prescribed analysis area and the challenge's supply/waste/procurement/environment scope; baseline-versus-model metrics with honest limitations; tested scenario formulas; clear source labels; a concise README; no fake results. The official report is the first priority. Cut optional features when deadlines require it.
