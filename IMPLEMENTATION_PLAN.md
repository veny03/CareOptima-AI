# CareOptima AI — Seven-hour implementation plan

One developer with Codex. Deadline Sunday 29 November 2026; confirm exact submission time, AI-use rules, solo eligibility and permission to publish datasets. Reserve time to submit. This is a target, not a guaranteed schedule. Total 420 minutes. Stop after each requested stage and report results. Do not start optional work if critical path slips.

| Stage | Elapsed | Minutes | Output |
|---|---|---:|---|
| 1. Setup and validation | 0:00–0:20 | 20 | Validated files, virtual-env requirements, loader and tests |
| 2. External reference data | 0:20–0:45 | 25 | Verified external indicators or documented fallback |
| 3. Required analysis | 0:45–1:50 | 65 | Reproducible tables, charts, quantified findings |
| 4. Model | 1:50–2:35 | 45 | Baseline/Ridge metrics and predictions |
| 5. App and scenario tools | 2:35–4:05 | 90 | Working Streamlit application |
| 6. Report and pitch | 4:05–5:20 | 75 | Required report, concise demo/pitch |
| 7. Testing and deployment | 5:20–6:30 | 70 | Tests, local smoke test, optional authorized deployment |
| 8. Final submission buffer | 6:30–7:00 | 30 | Review, fixes and actual submission by developer |

## Stage 1 — Environment and data validation
- Read all four instructions and official docs. Inspect actual local folders and interpreter. Do not move/overwrite raw files unless approved.
- Create minimal `.gitignore`, `requirements.txt`, `src/data_loader.py`, focused validation tests and a runnable data audit (script or module). Install only required dependencies into `.venv`. Verify imports. If install fails, report precise blocker; do not change Python installation or policy.
- Validate all five CSVs as specified in methodology, produce schema/missingness/key checks, verify grains and date coverage; prepare clean joined fact tables without duplication. Save machine-readable audit summary (e.g. reports/data_audit.json). Do not compute final claims until the audit passes.
- Acceptance: run loader/audit and tests in `.venv`; report actual record counts, columns, missing values, duplicates, primary/foreign key checks, grains and any mismatch. Stop. No app/model or external acquisition in this stage.

## Stage 2 — External data (timebox)
- Try WHO/UNICEF JMP healthcare facility indicator data, verify direct source and date, inspect file and country coverage. Save source metadata and usable subset, do not overwrite raw challenge data. Verify WHO fact sheet if using reference rates. Do not require runtime network. If external data retrieval fails or coverage inadequate, record limitation and proceed with sourced context or explicit gap. Do not scrape restricted sites or invent rows.
- Acceptance: source, actual fields, coverage, missingness, interpretation; or documented fallback. Stop.

## Stage 3 — Analysis and feature engineering
- Implement shared analytics functions and analysis script/notebook, using the five prescribed analysis areas in METHODOLOGY.md. Generate tables for every required question, a small set of well-labelled Plotly or exportable report figures, and data-derived headline facts. Compute recovery, service strain, workforce pressure and simple peer benchmarks. Avoid expanding analysis beyond brief until covered.
- Start the report skeleton now and populate measured evidence automatically where practical; preserve exact denominators and labels. Use outputs in app and report to prevent inconsistency.
- Acceptance: all five areas covered, numeric outputs reproducible, chart labels correct, calculations and aggregation tests pass, missing evidence caveats explicit. Stop and report 3–5 computed findings and action implications.

## Stage 4 — Forecasting
- Build grouped next-quarter target, align past Q4 workforce information, time-based split, persistence and Ridge pipeline. Evaluate per methodology, save metrics, predictions and feature list; serialize only trusted locally generated artifact if needed. If persistence wins, use it and explain why. Use simple model or show unavailable state if data/model invalid; never invent evaluation.
- Acceptance: target alignment and leakage assertions, valid split counts, baseline and model test MAE/RMSE, chosen model and limitations, predictions reproducible. Stop.

## Stage 5 — Working app
- Build one Streamlit entrypoint, shared data loading/cache, navigation, overview and performance charts, predictions, resource simulator and procurement planner, rules/action centre. Sustainability page optional; integrate as reference panel if simpler. Use native widgets, consistent design, source labels and downloadable Markdown/CSV management brief. Keep all computations in reusable modules.
- Implement and test capacity/inventory formulas and invalid inputs. Test country filters, no-data state, model unavailable fallback, units and distinction between scenario inputs and observations. Use a small number of charts and avoid expensive runtime retraining.
- Acceptance: local `python -m streamlit run app.py` works, core navigation and widgets operate, output changes correctly, no errors on representative filters, all required analysis accessible, clear model metrics and source labels. Use Streamlit AppTest if feasible; otherwise automated core tests and developer manual smoke test. Stop.

## Stage 6 — Report and pitch
- Finish mandatory professional analytical report: executive summary with 3–5 quantified findings and recommendation; five prescribed analytical areas; capacity, supplies, wastage/procurement and environmental impact via appropriately labelled observations, real references or scenarios; charts; formulas and method notes; actionable insights and caveats. If PDF export unavailable, produce a complete printable Markdown/HTML/Word report and developer export manually. No invented results or citations.
- Prepare short pitch outline: problem, dataset and limitation, findings, live demo (region -> forecast -> recommendation -> resource scenario), SDG 12 impact, validation and scalability. Only add designed slides/video if required or time permits.
- Acceptance: report is coherent and complete, figures and numbers match analysis, scenario assumptions visible, no missing required topic. Stop.

## Stage 7 — QA and deployment readiness
- Run tests, clean-start app, check requirements, relative paths, data completeness, download output, model evaluation, source labels, layout and README commands. Include `.gitignore`, source/limitations and reproducibility steps. Record actual tests and any failures. Verify dataset distribution permission before publication.
- Developer authorizes any Git push/deployment and checks external app URL. If deployment unavailable, preserve local working app and use allowed repository/report/demo alternative. Do not assume a local link is public or claim hosted app is verified without testing.
- Acceptance: local tested app, required report ready, reproducible run instructions; hosted link only if actually verified. Stop.

## Stage 8 — Submit
Developer confirms current portal deadline, rules and required upload formats, then submits. Review all files and links; prioritize report and working demo. Do not attempt unauthorized account actions.

## Scope cuts if behind
1. Drop external data acquisition after 25 min; use verified reference or explicit gap.
2. Drop extra models, SHAP, optional notebook styling, elaborate CSS and separate sustainability/action pages. Keep transparent baseline evaluation and report.
3. Simplify to 3–4 Streamlit pages (overview/analysis, prediction, resource & procurement, action report) or tabs.
4. Use plain report and pitch outline rather than designing slides/video unless required. Protect the report and submission buffer.
5. No n8n, authentication, database, chatbot or separate backend during this sprint. If model/deployment blocked, accurately disclose and deliver validated analysis plus operational scenario tools; do not make false claims.

## First command to Codex
Read AGENTS.md, PROJECT_SPEC.md, METHODOLOGY.md, IMPLEMENTATION_PLAN.md and the official brief/dictionary. Implement Stage 1 only. Inspect project and `.venv`, create minimal dependencies, data loader, audit and focused tests; install in the existing virtual environment and run them. Do not create the dashboard, train models, download external data, publish data or start Stage 2. Report actual findings, changed files, commands, tests and blockers, then stop.
