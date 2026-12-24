"""Launch the act_50 and lora_50 SageMaker spot jobs (ml.g5.xlarge).

Usage:  python launch.py                    # one job after the other
        python launch.py --no-sequential    # in parallel (needs quota 2)
Needs env vars: GYM_BUCKET, SM_ROLE_ARN, WANDB_API_KEY (and AWS credentials/region).
"""
import argparse
import json
import os
import time
from pathlib import Path

import boto3
from sagemaker.pytorch import PyTorch

p = argparse.ArgumentParser()
p.add_argument("--instance", default="ml.g5.xlarge")
p.add_argument("--spot", action=argparse.BooleanOptionalAction, default=True)
p.add_argument("--sequential", action=argparse.BooleanOptionalAction, default=True,
               help="one job at a time (quota of 1); --no-sequential runs them in parallel")
p.add_argument("--only", choices=["act", "lora"])
a = p.parse_args()

bucket = os.environ["GYM_BUCKET"]
region = boto3.Session().region_name
image = os.environ.get(
    "TRAIN_IMAGE",
    f"763104351884.dkr.ecr.{region}.amazonaws.com/pytorch-training:2.10.0-gpu-py313-cu130-ubuntu22.04-sagemaker",
)
stamp = time.strftime("%Y%m%d-%H%M%S")
runs = json.loads(Path("runs.json").read_text())["runs"] if a.only else []
runs = [r for r in runs if r["name"] != f"{a.only}_50"]
# name, policy, steps, save_freq, batch_size
for key, policy, steps, save_freq, batch in [("act", "act", 20000, 5000, 8),
                                             ("lora", "smolvla_lora", 8000, 2000, 32)]:
    if a.only and key != a.only:
        continue
    name = f"{key}-50-{stamp}"
    est = PyTorch(
        entry_point="train_entry.py",
        source_dir="sagemaker",
        image_uri=image,
        role=os.environ["SM_ROLE_ARN"],
        instance_type=a.instance,
        instance_count=1,
        hyperparameters={"n_demos": 50, "policy": policy, "steps": steps,
                         "save_freq": save_freq, "batch_size": batch},
        environment={"WANDB_API_KEY": os.environ["WANDB_API_KEY"]},
        use_spot_instances=a.spot,
        max_run=8 * 3600,
        max_wait=12 * 3600 if a.spot else None,
        checkpoint_s3_uri=f"s3://{bucket}/checkpoints/{name}",
        output_path=f"s3://{bucket}/output",
    )
    runs.append({"name": f"{key}_50", "n_demos": 50, "job": name,
                 "ckpt_prefix": f"checkpoints/{name}/{key}_50/checkpoints"})
    # Written before waiting, so the eval harness can start on finished runs.
    Path("runs.json").write_text(json.dumps({"bucket": bucket, "region": region, "runs": runs}, indent=2))
    print("launching", name)
    est.fit({"train": f"s3://{bucket}/datasets/gym_day1"}, job_name=name, wait=a.sequential)
print("done; runs.json lists", len(runs), "runs")
