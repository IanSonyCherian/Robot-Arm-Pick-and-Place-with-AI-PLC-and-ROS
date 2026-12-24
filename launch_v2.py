"""Retrain on pick_cube_v2.  Usage: python launch_v2.py act   (later: lora)"""
import json
import netrc
import sys
import time
from pathlib import Path

import boto3
from sagemaker.pytorch import PyTorch

key = sys.argv[1]
policy, steps, save_freq, batch = {"act": ("act", 60000, 20000, 8),
                                   "lora": ("smolvla_lora", 16000, 8000, 32)}[key]

meta = Path.home() / "Projects/robot-demo-data-pipeline/data/pick_cube_v2/meta"
read = lambda name: [json.loads(line) for line in (meta / name).read_text().splitlines()]
good = {r["episode_index"] for r in read("rdp_episodes.jsonl") if r["success"]}
if (meta / "rdp_quality.jsonl").exists():
    good &= {r["episode_index"] for r in read("rdp_quality.jsonl") if r["accepted"]}
n = len(good)

cfg = json.loads(Path("runs.json").read_text())
bucket = cfg["bucket"]
# reuse the permissions and container image of the first successful job
old = boto3.client("sagemaker", region_name=cfg["region"]).describe_training_job(
    TrainingJobName=cfg["runs"][0]["job"])
name = f"{key}-{n}-{time.strftime('%Y%m%d-%H%M%S')}"
est = PyTorch(
    entry_point="train_entry.py",
    source_dir="sagemaker",
    image_uri=old["AlgorithmSpecification"]["TrainingImage"],
    role=old["RoleArn"],
    instance_type="ml.g5.xlarge",
    instance_count=1,
    hyperparameters={"n_demos": n, "policy": policy, "steps": steps,
                     "save_freq": save_freq, "batch_size": batch},
    environment={"WANDB_API_KEY": netrc.netrc().authenticators("api.wandb.ai")[2]},
    max_run=8 * 3600,
    checkpoint_s3_uri=f"s3://{bucket}/checkpoints/{name}",
    output_path=f"s3://{bucket}/output",
)
est.fit({"train": f"s3://{bucket}/datasets/gym_day1_v2"}, job_name=name, wait=False)
cfg["runs"].append({"name": f"{key}_{n}", "n_demos": n, "job": name,
                    "ckpt_prefix": f"checkpoints/{name}/{key}_{n}/checkpoints"})
Path("runs.json").write_text(json.dumps(cfg, indent=2))
print(f"STARTED {name} on {n} demos, {steps} steps")
