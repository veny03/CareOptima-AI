from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data_loader import run_audit


if __name__ == "__main__":
    bundle = run_audit(ROOT / "data" / "raw", ROOT / "reports" / "data_audit.json")
    print(bundle.audit["datasets"])
    print(bundle.audit["relationships"])
    print(bundle.audit["date_coverage"])
