"""Run the reproducible Stage 4 synthetic wait-forecast evaluation."""

from pathlib import Path
import json

from src.predictive_model import run_forecasting


ROOT = Path(__file__).resolve().parents[1]


if __name__ == "__main__":
    results = run_forecasting(ROOT / "data" / "raw", ROOT / "data" / "processed", ROOT / "reports", ROOT / "models")
    print(json.dumps({
        "selected_model": results["selected_model_by_validation_mae"],
        "split_counts": results["split_counts"],
        "validation_metrics": results["validation_metrics"],
        "test_metrics": results["test_metrics_refit_train_plus_validation"],
        "demo_forecasts": results["demo_forecasts"],
    }, indent=2))
