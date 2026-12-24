"""SageMaker entry point: trains LeRobot ACT on N demos of the Day 1 dataset.

SageMaker copies s3://<bucket>/datasets/gym_day1 to $SM_CHANNEL_TRAIN and syncs
/opt/ml/checkpoints to checkpoint_s3_uri, so a spot interruption resumes from
the newest saved checkpoint.
"""
import argparse
import json
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--n_demos", type=int, required=True)
p.add_argument("--policy", choices=["act", "smolvla_lora"], default="act")
p.add_argument("--steps", type=int, default=30000)
p.add_argument("--batch_size", type=int, default=8)
p.add_argument("--save_freq", type=int, default=5000)
p.add_argument("--seed", type=int, default=0)
a, _ = p.parse_known_args()

data = Path(os.environ.get("SM_CHANNEL_TRAIN", "/opt/ml/input/data/train"))
run = f"{'act' if a.policy == 'act' else 'lora'}_{a.n_demos}"
out = Path("/opt/ml/checkpoints") / run

# Episodes accepted by the Day 1 quality gate (rdp-gate writes meta/rdp_quality.jsonl).
quality = data / "meta" / "rdp_quality.jsonl"
if quality.exists():
    episodes = [r["episode_index"] for r in map(json.loads, quality.read_text().splitlines()) if r["accepted"]]
else:
    episodes = list(range(json.loads((data / "meta" / "info.json").read_text())["total_episodes"]))
log = data / "meta" / "rdp_episodes.jsonl"
if log.exists():  # keep successful demos only
    ok = {r["episode_index"] for r in map(json.loads, log.read_text().splitlines()) if r["success"]}
    episodes = [e for e in episodes if e in ok]
random.Random(a.seed).shuffle(episodes)  # same seed -> 10 is a subset of 25, 25 of 50
subset = sorted(episodes[: a.n_demos])
if len(subset) < a.n_demos:
    sys.exit(f"Need {a.n_demos} clean episodes, found {len(subset)}")

# Resume from the newest numbered checkpoint (the 'last' symlink may not survive S3 sync).
ckpts = sorted((out / "checkpoints").glob("[0-9]*/pretrained_model/train_config.json"))
if ckpts:
    cmd = ["lerobot-train", f"--config_path={ckpts[-1]}", "--resume=true"]
else:
    if out.exists():  # interrupted before the first checkpoint
        shutil.rmtree(out)
    if a.policy == "act":
        policy = ["--policy.type=act"]
    else:
        policy = [
            "--policy.path=lerobot/smolvla_base",
            "--policy.input_features=null",
            "--policy.output_features=null",
            "--peft.method_type=LORA",
            "--peft.r=16",
            "--peft.lora_alpha=16",
            "--policy.optimizer_lr=1e-3",
            "--policy.scheduler_decay_lr=1e-4",
        ]
    cmd = [
        "lerobot-train",
        *policy,
        "--policy.device=cuda",
        "--policy.push_to_hub=false",
        "--dataset.repo_id=local/gym_day1",
        f"--dataset.root={data}",
        f"--dataset.episodes={json.dumps(subset, separators=(',', ':'))}",
        "--dataset.video_backend=pyav",  # AV1 videos; PyAV bundles its own FFmpeg
        f"--output_dir={out}",
        f"--job_name={run}",
        f"--steps={a.steps}",
        f"--batch_size={a.batch_size}",
        f"--save_freq={a.save_freq}",
        f"--seed={a.seed}",
        "--wandb.enable=true",
        "--wandb.disable_artifact=true",
        "--wandb.project=robot-cell-stack",
    ]

print(" ".join(cmd), flush=True)
subprocess.run(cmd, check=True)
(out / "subset.json").write_text(json.dumps(subset))
