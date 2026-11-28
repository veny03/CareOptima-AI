from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.external_data import WHO_REFERENCE_ROWS, build_external_audit, load_jmp_country_file, prepare_jmp_basic_indicators, write_json


if __name__ == "__main__":
    external = ROOT / "data" / "external"
    raw_path = external / "jmp_healthcare_32_country_estimates.csv"
    raw = load_jmp_country_file(raw_path)
    clean = prepare_jmp_basic_indicators(raw)
    clean.to_csv(external / "jmp_basic_service_indicators.csv", index=False, encoding="utf-8")
    pd.DataFrame(WHO_REFERENCE_ROWS).to_csv(external / "who_health_care_waste_reference_statistics.csv", index=False, encoding="utf-8")
    audit = build_external_audit(raw_path, raw, ROOT / "data" / "raw" / "country.csv", "2026-11-28")
    write_json(ROOT / "reports" / "external_data_audit.json", audit)
    print({key: audit[key] for key in ("raw_rows", "challenge_countries_with_any_raw_records", "challenge_countries_without_raw_records", "domain_coverage", "basic_service_year_range_by_indicator")})
