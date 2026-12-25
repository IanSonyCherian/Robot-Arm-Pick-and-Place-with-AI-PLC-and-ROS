"""Collect the three Gym metrics + cost per run and log one summary table to W&B.

Usage:  python report.py --price 1.41   # on-demand USD/hour of your instance type in your region
Managed spot: SageMaker bills BillableTimeInSeconds at the on-demand rate,
so cost = billable hours x on-demand price.
"""
import argparse
import json
from pathlib import Path

import boto3
import wandb

p = argparse.ArgumentParser()
p.add_argument("--price", type=float, required=True, help="on-demand USD/h for the training instance")
a = p.parse_args()

cfg = json.loads(Path("runs.json").read_text())
sm = boto3.client("sagemaker", region_name=cfg["region"])
cols = ["n_demos", "job", "status", "train_h", "billable_h", "spot_savings_%", "cost_usd",
        "best_success_%", "validated_step", "time_to_validated_h"]
rows = []
for run in cfg["runs"]:
    d = sm.describe_training_job(TrainingJobName=run["job"])
    train_s = d.get("TrainingTimeInSeconds", 0)
    bill_s = d.get("BillableTimeInSeconds", 0)
    res_file = Path(f"results/{run['job']}.json")
    res = json.loads(res_file.read_text()) if res_file.exists() else {"checkpoints": {}, "validated": None}
    best = max((c["success_rate"] for c in res["checkpoints"].values()), default=None)
    v = res["validated"] or {}
    rows.append([
        run["n_demos"], run["job"], d["TrainingJobStatus"],
        round(train_s / 3600, 2), round(bill_s / 3600, 2),
        round(100 * (1 - bill_s / train_s), 1) if train_s else None,
        round(bill_s / 3600 * a.price, 2),
        round(100 * best, 1) if best is not None else None,
        v.get("step"), v.get("time_to_validated_h"),
    ])

print("\t".join(cols))
for r in rows:
    print("\t".join(str(x) for x in r))

wb = wandb.init(project="robot-cell-eval", name="summary", job_type="report")
wb.log({"gym_metrics": wandb.Table(columns=cols, data=rows)})
wb.finish()
Path("results/summary.json").write_text(json.dumps([dict(zip(cols, r)) for r in rows], indent=2))
