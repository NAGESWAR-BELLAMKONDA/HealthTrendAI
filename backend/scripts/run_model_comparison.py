from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pandas as pd

from healthtrend.ingestion import validate_monthly_observations
from healthtrend.models import (
    DEFAULT_FORECAST_HORIZON,
    MIN_MONTHS_FOR_COMPARISON,
    longest_contiguous_monthly_segment,
    compare_six_models,
    forecast_six_models,
)


def persist_results(
    results,
    future_forecasts: dict,
    frame: pd.DataFrame,
    target_name: str,
    location_id: str | None = None,
    disease_id: str | None = None,
) -> None:
    """Upsert reproducible experiment runs; never delete previous evidence."""
    from supabase import create_client

    client = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    dates = pd.to_datetime(frame["date"]).reset_index(drop=True)
    split = max(18, int(len(frame) * 0.75))
    if split >= len(frame) - 1:
        split = len(frame) - 1
    training_start = dates.iloc[0].date().isoformat()
    training_end = dates.iloc[split - 1].date().isoformat()
    test_start = dates.iloc[split].date().isoformat()
    test_end = dates.iloc[-1].date().isoformat()

    for result in results:
        family = (
            "machine_learning"
            if result.model_name in {"Decision Tree", "Random Forest", "XGBoost"}
            else "time_series"
        )
        run_payload = {
            "target_name": target_name,
            "location_id": location_id,
            "disease_id": disease_id,
            "model_name": result.model_name,
            "model_family": family,
            "training_start": training_start,
            "training_end": training_end,
            "test_start": test_start,
            "test_end": test_end,
            "horizon_days": DEFAULT_FORECAST_HORIZON * 30,
            "mae": result.metrics["mae"],
            "rmse": result.metrics["rmse"],
            "mape": result.metrics["mape"],
            "status": "completed",
            "parameters": {
                "evaluation": "rolling_one_step_ahead",
                "holdout_fraction": 0.25,
                "minimum_months": MIN_MONTHS_FOR_COMPARISON,
                "future_horizon_months": DEFAULT_FORECAST_HORIZON,
            },
            "metrics_details": {
                "sample_count": len(result.predictions),
                "target_name": target_name,
                "test_dates": [row["date"] for row in result.predictions],
            },
        }
        run_response = client.table("model_runs").upsert(
            run_payload,
            on_conflict=(
                "target_name,location_id,disease_id,model_name,"
                "training_start,training_end,test_start,test_end"
            ),
        ).execute()
        run = run_response.data[0]

        backtest_rows = [{
            "model_run_id": run["id"],
            "forecast_date": row["date"],
            "target_name": target_name,
            "predicted_value": row["predicted"],
            "actual_value": row["actual"],
        } for row in result.predictions]

        future_rows = [{
            "model_run_id": run["id"],
            "forecast_date": row["date"],
            "target_name": target_name,
            "predicted_value": row["predicted"],
            "lower_bound": row["lower_bound"],
            "upper_bound": row["upper_bound"],
            "actual_value": None,
        } for row in future_forecasts.get(result.model_name, [])]

        all_rows = backtest_rows + future_rows
        if all_rows:
            client.table("forecast_results").upsert(
                all_rows,
                on_conflict="model_run_id,forecast_date,target_name",
            ).execute()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare six forecasting models and produce future forecasts on eligible monthly data."
    )
    parser.add_argument("--csv", required=True)
    parser.add_argument(
        "--target-name",
        choices=["disease_cases", "hospital_admissions"],
        default="disease_cases",
    )
    parser.add_argument("--location-id")
    parser.add_argument("--disease-id")
    parser.add_argument("--horizon", type=int, default=DEFAULT_FORECAST_HORIZON)
    parser.add_argument("--push-supabase", action="store_true")
    parser.add_argument("--output", default="model_evaluation_results.json")
    args = parser.parse_args()

    raw_frame = validate_monthly_observations(pd.read_csv(Path(args.csv)), "date", "cases")
    frame = longest_contiguous_monthly_segment(raw_frame, "date", "cases")
    if len(frame) < MIN_MONTHS_FOR_COMPARISON:
        reason = (
            f"Longest uninterrupted monthly segment has {len(frame)} observations; "
            f"{MIN_MONTHS_FOR_COMPARISON} are required for the project comparison protocol. "
            "No months were interpolated."
        )
        output = {
            "status": "insufficient_data",
            "reason": reason,
            "available_observations": len(raw_frame),
            "longest_contiguous_observations": len(frame),
            "minimum_observations": MIN_MONTHS_FOR_COMPARISON,
            "models": [],
            "future_horizon_months": args.horizon,
        }
        Path(args.output).write_text(json.dumps(output, indent=2), encoding="utf-8")
        print(json.dumps(output, indent=2))
        return
    results = compare_six_models(frame)
    future = forecast_six_models(frame, horizon=args.horizon)
    output = {
        "status": "completed",
        "evaluation_protocol": "common chronological holdout with rolling one-step-ahead predictions on the longest uninterrupted monthly segment",
        "future_horizon_months": args.horizon,
        "models": [
            {"model": r.model_name, "metrics": r.metrics, "backtest": r.predictions,
             "future_forecast": future.get(r.model_name, [])}
            for r in results
        ],
    }
    Path(args.output).write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps({
        "minimum_months": MIN_MONTHS_FOR_COMPARISON,
        "observations": len(frame),
        "available_observations_before_segment_selection": len(raw_frame),
        "backtest_models": [r.model_name for r in results],
        "future_models": list(future),
        "future_horizon_months": args.horizon,
    }, indent=2))

    if args.push_supabase:
        persist_results(results, future, frame, args.target_name, args.location_id, args.disease_id)
        print("Persisted reproducible model runs, backtests and future forecast points to Supabase.")


if __name__ == "__main__":
    main()
