# Five-minute presentation script

Approximate spoken time: 4:45–5:15 at a measured pace. Follow the revised eight-slide deck; adapt to official pitch rules.

### Slide 1 — CapaciSus AI: decisions that protect care and resources (about 30 seconds)
Imagine you are responsible for a hospital network. Waiting lists are growing, teams are under pressure, and essential supplies have long lead times. You need to make decisions quickly — but you cannot safely act on a chart without knowing what it measures. CapaciSus AI is designed to connect operational signals, forecasts and practical scenarios to accountable human review.

### Slide 2 — A connected operating challenge (about 35 seconds)
The challenge is not one metric. It is capacity and access alongside supply continuity and avoidable resource use. The hackathon dataset gives us a synthetic environment to explore the first part of that problem, but it contains no actual admissions, stock transactions, procurement, waste mass, water or energy records. So the product makes the boundary visible: analysis is synthetic, external service references are real-world context, and calculator inputs are hypothetical until replaced with facility data.

### Slide 3 — Evidence and operational implication (about 40 seconds)
In this scenario, acute-phase ICU occupancy rose 10.152 percentage points against the pre-pandemic phase. The equal-country mean of regional median elective waits increased 8.277 weeks from 2019 to 2021. None of the 32 simulated countries returned to or below their 2019 elective waiting-time baseline by 2024; the recovery categories were 26 partial, 5 substantial and 1 worsened. These are synthetic country-group summaries, not actual national outcomes or pooled patient waits. The management response is to reconcile local waiting lists and pathway constraints, with safety and quality controls.

### Slide 4 — The product journey (about 35 seconds)
CapaciSus AI takes a user from the Executive Overview into performance intelligence, then a selected-region forecast, a resource or procurement scenario, and finally structured management actions and a downloadable briefing. The Action Centre records priority, issue, evidence, action, owner, monitoring indicator and limitations. It is a workflow for making review accountable — not an automatic decision engine. Slide 4 uses the supplied Executive Overview application screenshot and labels its visible scenario separately from the report findings.

### Slide 5 — Predictive intelligence, honestly evaluated (about 45 seconds)
The model predicts the next quarter’s elective wait for the same fictional region. We used a chronological split: train through 2022, choose between models on 2023 validation data, and evaluate once on the held-out 2024 period. The selected Random Forest achieved an MAE of 1.006 weeks, compared with 1.094 for persistence — an 8.043% reduction in test MAE. Current wait and recent wait history are the most influential predictors in validation permutation analysis. This is a modest improvement on known synthetic regions, not proof of generalization. The app’s 2025 Q1 view is a demonstration projection with no observed target in the supplied data.

### Slide 6 — Sustainability and essential supplies (about 45 seconds)
The WHO/UNICEF JMP’s 2025 global estimates show the share of health-care facilities meeting basic service definitions — including water, sanitation, hygiene, environmental cleaning and health-care waste management. They do not tell us how much waste a facility generates or how much water it consumes, and missing country estimates remain unavailable rather than zero. CapaciSus AI’s calculators let an operator test explicit assumptions. For example, 500 admissions and a hypothetical reduction in average stay from five to four-and-a-half days releases 250 bed-days. If that capacity is reused, it equates to 55 theoretical additional episodes. Alternatively, if admissions stay fixed and the user enters hypothetical marginal factors of 100 litres and 0.3 kilograms per bed-day, the calculator returns 25,000 litres and 75 kilograms of potential avoidance. Those options are alternatives, not additive benefits; neither is an observed impact or a WHO rate.

### Slide 7 — Innovation, impact and scaling (about 40 seconds)
The innovation is the disciplined connection between evidence, forecasting, scenario testing and a structured human decision. In the inventory example, 45 usable units with demand of 10 a day and a five-day lead time imply 50 units of demand before replenishment: a potential five-unit shortage under those inputs. That prompts an urgent review, not an automatic order. To scale responsibly, start with local definitions and governance, validate data and safety, run forecasts in shadow mode, examine subgroup errors and workflow fit, then consider a monitored pilot with override and stop criteria. Measure real waste, utilities, stock, activity and patient outcomes before setting targets.

### Slide 8 — Closing (about 25 seconds)
CapaciSus AI helps decision-makers ask better operational questions and make the resulting review visible. We recommend a focused local validation pilot owned jointly by clinical operations, pharmacy and procurement, analytics and sustainability teams. Establish trusted baselines, test forecasts against a simple comparator, and keep people accountable. Visit the live application at https://capacisus-ai.streamlit.app/. Better decisions begin with better local evidence.

**Source and scope note:** Challenge outcomes and named regions are synthetic. JMP/WHO statistics are separately cited real-world references. Scenarios use hypothetical user inputs. No causal, measured savings, clinical, or procurement-automation claim is made.
