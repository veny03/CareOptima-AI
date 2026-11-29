# Stage 2 — External sustainability data

Retrieved 2026-11-28. All entries in `data/external/` are real-world external references and are kept distinct from the synthetic CapaciSus AI challenge data. No country indicator is assigned to a fictional health-system region.

## WHO/UNICEF JMP healthcare-facility estimates

- Interactive source: <https://washdata.org/data/healthcare>
- Official downloads index: <https://washdata.org/data/downloads>
- API documentation: <https://washdata.org/data/api>
- API endpoint used: <https://api.washdata.org/v1/healthcare/estimates/country>
- API query: `country[]=...` for the 32 challenge ISO3 codes; `residence[]=total`; all available years; `format=csv`. The JMP API documentation states it is free, needs no API key, returns CSV, and supports national estimates by country/year/residence/service type/service level. The filtered request is 9,166 rows and was saved as `data/external/jmp_healthcare_32_country_estimates.csv`.
- Reference years present: 2000–2025. These are country/year estimates and do not imply every country-indicator has observations in every year.
- Fields preserved from source: `country` (ISO3), `year`, `residence_type`, `service_type`, `service_level`, `value`, `population`. The JMP API defines `value` as a percentage of the population or relevant setting using that service level; for this healthcare source it is interpreted as percentage of health-care facilities. `population` is retained as returned; it is not used for weighting because this stage has not established a safe weighting interpretation for every healthcare series.
- Requested basic indicators: Water, Sanitation, Hygiene, Environmental cleaning, and Health care waste, each at `service_level=Basic service` and `residence_type=total`. The derived, non-imputed subset is `data/external/jmp_basic_service_indicators.csv`.
- Available basic-service rows and challenge-country coverage:

| Indicator | Basic-service records | Countries with any basic estimate | Countries with a 2025 basic estimate | Year span |
| --- | ---: | ---: | ---: | --- |
| Water | 208 | 14 | 10 | 2000–2025 |
| Sanitation | 110 | 9 | 7 | 2006–2025 |
| Hygiene | 114 | 8 | 6 | 2000–2025 |
| Environmental cleaning | 45 | 6 | 4 | 2013–2025 |
| Health care waste management | 194 | 12 | 9 | 2000–2025 |

Across any service level, 28 of 32 challenge-country codes appear in the extract. The four with no records are AUS, CAN, NZL, and SWE. Per-indicator and year-specific coverage is more limited; exact missing ISO3 codes are retained in `reports/external_data_audit.json`.

The raw endpoint labels unavailable estimates as `Insufficient data`; those rows are excluded from basic-service output even when the numeric `value` field says 100. This prevents interpreting a sentinel/category code as 100% service. No values are filled or interpolated. Values in the basic-service extract are percentages in [0,100]; zero remains a valid value.

The official JMP/UNICEF 2026 report page publishes 2025 global estimates: 85% basic water, 40% basic sanitation, 72% basic hygiene, 59% basic environmental cleaning, and 71% basic healthcare-waste-management service coverage. These are recorded separately in `data/external/jmp_global_2025_hcf_summary.csv` and are global service-availability estimates, not measurements of water use, waste mass, or performance in the fictional scenario. The report cautions that country values use each country's latest available data and may not reflect rapid subsequent changes.

The downloaded JMP service-level reference CSV is retained as `data/external/jmp_healthcare_service_levels.csv`. Its rows do not populate the `service_type`/`service_level` columns in the expected way (those columns are empty in the downloaded file); it is therefore not used as a definitions source. The live JMP API documentation, source dashboard and 2026 report are retained as the authoritative references for labels and interpretation.

## WHO healthcare waste context

- Source: <https://www.who.int/news-room/fact-sheets/detail/health-care-waste/>
- Fact-sheet publication date: 2024-10-24; retrieved 2026-11-28.
- Extracted statements are stored in `data/external/who_health_care_waste_reference_statistics.csv` with the source URL, unit, scope and definition.
- WHO states that approximately 85% of health-care waste is general/non-hazardous and 15% hazardous. It reports high-income countries generate on average up to 0.5 kg hazardous waste per hospital bed per day and low-income countries 0.2 kg; it cautions that waste segregation is often poor in low-income settings, so hazardous quantities may be higher than recorded.
- These are broad contextual figures, not country-specific observations, fictional-region measurements, or marginal avoidable waste per bed-day. Do not set simulator defaults or claim savings using these figures. A facility planner may show them only as separately labelled context; any facility calculation needs user-entered local marginal factors and clear assumptions.

## Access, terms, and limitations

The unfiltered all-country API CSV request returned an incomplete response ending in an HTTP 500 JSON error. It is retained as `data/external/jmp_healthcare_estimates_country_incomplete_response.csv` for traceability and is not used. A country-filtered API request succeeded. A filtered 32-country extract has 9,166 complete rows, no null fields, valid numeric percentages, and no duplicate basic-service country/year/indicator keys.

The JMP API and downloads pages consulted describe free/keyless access but did not expose an explicit data licence in the reviewed material. Confirm reuse/redistribution terms before external publication. These references do not measure the challenge's missing facility admissions, stock, procurement, waste mass, energy, or water consumption. They must remain separate from synthetic analytics and illustrative facility-entered scenarios.
