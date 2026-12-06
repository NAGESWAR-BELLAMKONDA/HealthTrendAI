from __future__ import annotations

import argparse
import os
from datetime import datetime, timezone

from supabase import create_client


def client():
    return create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])


def start() -> None:
    response = client().table("etl_logs").insert({
        "pipeline_name": "healthtrend_monthly_mmis_mining",
        "status": "started",
        "message": "GitHub Actions monthly pipeline started.",
        "metadata": {"trigger": os.getenv("GITHUB_EVENT_NAME", "manual")},
    }).execute()
    run_id = response.data[0]["id"]
    output_path = os.getenv("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as output:
            output.write(f"run_id={run_id}\n")
    print(f"ETL run started: {run_id}")


def finish(run_id: str, status: str, message: str) -> None:
    if status not in {"succeeded", "failed", "partial"}:
        raise ValueError("status must be succeeded, failed, or partial")
    client().table("etl_logs").update({
        "status": status,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "message": message[:2000],
        "metadata": {"github_run_id": os.getenv("GITHUB_RUN_ID", "")},
    }).eq("id", run_id).execute()
    print(f"ETL run {run_id} finished: {status}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Write ETL lifecycle events to Supabase.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("start")
    end = sub.add_parser("finish")
    end.add_argument("--run-id", required=True)
    end.add_argument("--status", required=True, choices=["succeeded", "failed", "partial"])
    end.add_argument("--message", default="")
    args = parser.parse_args()
    if args.command == "start":
        start()
    else:
        finish(args.run_id, args.status, args.message)


if __name__ == "__main__":
    main()
