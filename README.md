# CapaciSus AI

Healthcare Capacity & Sustainability Intelligence MVP for the 10Alytics Global Hackathon Health Track.

**Tagline:** Deliver more care. Waste fewer resources.

**Live application:** [capacisus-ai.streamlit.app](https://capacisus-ai.streamlit.app/)

## Run locally

From the repository root in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The app uses the supplied synthetic challenge data and the existing Stage 3/4 outputs. It does not retrain models or call external APIs at runtime. The six workspaces are Executive Overview, Healthcare Performance, Capacity Early Warning, Sustainability Intelligence, Resource & Procurement Planner, and Action Centre. Action Centre recommendations can be downloaded as a selected-region Markdown brief or an in-memory, shareable PDF management brief.

## Rebuild submission deliverables

```powershell
.\.venv\Scripts\python.exe scripts\build_stage6_deliverables.py
```

This regenerates the analytical report, the eight-slide PowerPoint and compact PDF pitch deck, plus the presentation script and supporting materials. The PDF management brief is generated at runtime from the selected region; it is not written to the server by the application.

## Validate

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Responsible use and data provenance

Performance, workforce and spending records and the fictional regions are synthetic. Model outputs are forecasts for the supplied scenario, not observed outcomes or current 2026 predictions. WHO/UNICEF JMP indicators and WHO healthcare-waste statistics are separate real-world references; they are not mapped to fictional regions and facility-service coverage is not waste quantity. Planner outputs depend on hypothetical, user-entered facility assumptions and are not measured savings, clinical guidance, an optimized order, or an automated decision.

Review [the project specification](PROJECT_SPEC.md), [methodology](METHODOLOGY.md), [data dictionary](docs/DATA_DICTIONARY.md), [external sustainability source notes](docs/SUSTAINABILITY_DATA_SOURCES.md), [EDA findings](reports/eda_findings.md), and [model findings](reports/model_findings.md) for definitions, provenance and limitations. Keep raw and external source files unchanged; rerun the established pipeline only when its stage is explicitly authorized.
