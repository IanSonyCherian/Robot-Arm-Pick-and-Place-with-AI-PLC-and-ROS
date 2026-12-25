"""Sim validation harness + 70 % gate.

For each training run in runs.json: download every saved checkpoint from S3,
roll it out in N randomized MuJoCo episodes, save failed rollouts as Rerun
.rrd files, log success rate to W&B, and record the first checkpoint that
passes the gate.

Usage:  python eval_harness.py                      # all runs, 50 episodes each
        python eval_harness.py --runs act-10demos-...  --episodes 5   # quick test
Needs: AWS credentials, WANDB_API_KEY, and your Day 1 env importable as below.
"""
import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import boto3
import numpy as np
import rerun as rr
import torch
import wandb
from lerobot.configs.policies import PreTrainedConfig
from lerobot.datasets import LeRobotDatasetMetadata
from lerobot.policies.factory import make_policy, make_pre_post_processors

# ---- Day 1 environment: adapt this import and the 3 calls in rollout() ----
from gym_cell import GymCell  # GymCell(seed).reset() -> obs; .step(action) -> obs; .is_success() -> bool

p = argparse.ArgumentParser()
p.add_argument("--runs", nargs="*", help="job names (default: all in runs.json)")
p.add_argument("--episodes", type=int, default=50)
p.add_argument("--max_steps", type=int, default=600, help="30 s at 20 Hz; Day 1 scripted demos average 7.3 s")
p.add_argument("--threshold", type=float, default=0.70)
p.add_argument("--seed0", type=int, default=10_000, help="eval seeds differ from Day 1 recording seeds")
p.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
p.add_argument("--steps", nargs="*", type=int, help="only these checkpoint steps")
p.add_argument("--data", default=str(Path.home() / "Projects/robot-demo-data-pipeline/data/pick_cube"))
p.add_argument("--n_action_steps", type=int, help="actions to run before looking at the cameras again")
a = p.parse_args()
quick = a.episodes < 50  # quick tests are kept apart from the real results
suffix = "_quick" if quick else ""
if a.n_action_steps:
    suffix += f"_n{a.n_action_steps}"  # keep these results separate
meta = LeRobotDatasetMetadata("local/gym_day1", root=a.data)
TASK = meta.tasks.index[0]  # same task text as in training (SmolVLA needs it)
times = []  # seconds per select_action call

cfg = json.loads(Path("runs.json").read_text())
s3 = boto3.client("s3", region_name=cfg["region"])
bucket = cfg["bucket"]
t_upload = s3.head_object(Bucket=bucket, Key="datasets/gym_day1/meta/info.json")["LastModified"]
Path("results" + suffix).mkdir(exist_ok=True)


def download_checkpoints(prefix: str, dest: Path) -> dict[int, tuple[Path, datetime]]:
    """Download */pretrained_model/* for every checkpoint; return {step: (dir, saved_at)}."""
    found = {}
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix + "/"):
        for obj in page.get("Contents", []):
            rel = obj["Key"][len(prefix) + 1 :]  # e.g. 005000/pretrained_model/model.safetensors
            parts = rel.split("/")
            if len(parts) < 3 or parts[1] != "pretrained_model" or not parts[0].isdigit():
                continue
            local = dest / rel
            local.parent.mkdir(parents=True, exist_ok=True)
            if not local.exists():
                s3.download_file(bucket, obj["Key"], str(local))
            step = int(parts[0])
            saved = max(obj["LastModified"], found.get(step, (None, obj["LastModified"]))[1])
            found[step] = (dest / parts[0] / "pretrained_model", saved)
    return dict(sorted(found.items()))


def to_policy_obs(obs: dict) -> dict:
    out = {}
    for k, v in obs.items():
        if k.startswith("observation.images."):
            out[k] = torch.from_numpy(np.ascontiguousarray(v)).permute(2, 0, 1).float() / 255.0  # HWC uint8 -> CHW
        elif k.startswith("observation."):
            out[k] = torch.as_tensor(v, dtype=torch.float32)
    return out


def rollout(policy, pre, post, seed: int, rrd: Path) -> bool:
    rec = rr.RecordingStream("gym_eval")
    rec.save(str(rrd))
    env = GymCell(seed=seed)
    obs = env.reset()
    policy.reset()
    ok = False
    for t in range(a.max_steps):
        with torch.inference_mode():
            batch = to_policy_obs(obs)
            batch["task"] = TASK
            batch = pre(batch)
            t0 = time.perf_counter()
            action = policy.select_action(batch)
            times.append(time.perf_counter() - t0)
            action = post(action)
        action = action.squeeze(0).cpu().numpy()
        rec.set_time("step", sequence=t)
        if t % 2 == 0:  # every 2nd frame as JPEG keeps a failed rollout's .rrd small
            for k, v in obs.items():
                if k.startswith("observation.images."):
                    rec.log(k.replace(".", "/"), rr.Image(v).compress(jpeg_quality=75))
        rec.log("observation/state", rr.Scalars(np.asarray(obs["observation.state"], dtype=np.float32)))
        rec.log("action", rr.Scalars(action.astype(np.float32)))
        obs = env.step(action)
        if env.is_success():
            ok = True
            break
    rec.flush()
    del rec
    if ok:
        rrd.unlink(missing_ok=True)  # keep only failures
    return ok


for run in cfg["runs"]:
    if a.runs and run["job"] not in a.runs:
        continue
    job, n = run["job"], run["n_demos"]
    ckpts = download_checkpoints(run["ckpt_prefix"], Path("ckpts") / job)
    if not ckpts:
        print(f"{job}: no checkpoints yet")
        continue
    res_file = Path(f"results{suffix}/{job}.json")
    result = (json.loads(res_file.read_text()) if res_file.exists() and not quick else
              {"job": job, "n_demos": n, "t_upload": t_upload.isoformat(), "checkpoints": {}, "validated": None})
    todo = {s: v for s, v in ckpts.items() if str(s) not in result["checkpoints"] and (not a.steps or s in a.steps)}  # rerun = only new checkpoints
    if not todo:
        print(f"{job}: all {len(ckpts)} checkpoints already evaluated")
        continue
    wb = wandb.init(mode="disabled" if quick else "online", project="robot-cell-eval", name=f"eval-{n}demos", job_type="eval", id=f"eval-{job}{suffix}",
                    resume="allow", config={"n_demos": n, "job": job, "episodes": a.episodes, "threshold": a.threshold})
    for step, (path, saved_at) in todo.items():
        t_start = time.time()
        pcfg = PreTrainedConfig.from_pretrained(str(path))
        pcfg.device = a.device  # checkpoints were trained on cuda; allow cpu/mps eval
        pcfg.pretrained_path = str(path)
        if a.n_action_steps:
            pcfg.n_action_steps = a.n_action_steps
        policy = make_policy(pcfg, ds_meta=meta).eval()  # also loads LoRA adapters
        dev = {"device": a.device}
        pre, post = make_pre_post_processors(
            pcfg, pretrained_path=str(path),
            preprocessor_overrides={"device_processor": dev, "normalizer_processor": dev},
            postprocessor_overrides={"unnormalizer_processor": dev})
        fail_dir = Path("failures" + suffix) / job / f"{step:06d}"
        fail_dir.mkdir(parents=True, exist_ok=True)
        times.clear()
        wins = [rollout(policy, pre, post, a.seed0 + i, fail_dir / f"ep{i:03d}.rrd") for i in range(a.episodes)]
        rate = float(np.mean(wins))
        eval_s = time.time() - t_start
        result["checkpoints"][str(step)] = {"success_rate": rate, "saved_at": saved_at.isoformat(), "eval_s": eval_s,
                                           "infer_mean_ms": 1000 * float(np.mean(times)), "infer_max_ms": 1000 * max(times)}
        wb.log({"train_step": step, "success_rate": rate})
        print(f"{job} step {step}: {rate:.0%} over {a.episodes} episodes | looks every {pcfg.n_action_steps} steps | {eval_s / a.episodes:.0f} s per episode | "
              f"inference mean {1000 * np.mean(times):.0f} ms, max {1000 * max(times):.0f} ms", flush=True)
        res_file.write_text(json.dumps(result, indent=2))  # save after every checkpoint
        if result["validated"] is None and rate >= a.threshold:
            t_valid = saved_at.timestamp() + eval_s  # checkpoint saved + time to evaluate it
            hours = (t_valid - t_upload.timestamp()) / 3600
            result["validated"] = {"step": step, "success_rate": rate, "time_to_validated_h": round(hours, 2),
                                   "validated_at": datetime.fromtimestamp(t_valid, timezone.utc).isoformat()}
            print(f"  VALIDATED at step {step}: time-to-validated-skill {hours:.2f} h")
    best = max(c["success_rate"] for c in result["checkpoints"].values())
    wb.summary.update({"best_success_rate": best, "validated": result["validated"] is not None,
                       "time_to_validated_h": (result["validated"] or {}).get("time_to_validated_h")})
    wb.finish()
    res_file.write_text(json.dumps(result, indent=2))
