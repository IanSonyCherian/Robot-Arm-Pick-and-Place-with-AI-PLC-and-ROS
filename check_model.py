import sys
from pathlib import Path
import numpy as np
import torch
from gym_cell import GymCell
from lerobot.configs.policies import PreTrainedConfig
from lerobot.datasets import LeRobotDataset, LeRobotDatasetMetadata
from lerobot.policies.factory import make_policy, make_pre_post_processors

DATA = Path.home() / "Projects/robot-demo-data-pipeline/data/pick_cube"
meta = LeRobotDatasetMetadata("local/gym_day1", root=DATA)
ds = LeRobotDataset("local/gym_day1", root=DATA, episodes=[0])

# 1. Does the simulator look like the recording? (episode 0 was seed 0)
live, rec = GymCell(seed=0).reset(), ds[0]
for k in ("observation.images.front", "observation.images.wrist"):
    diff = np.abs(live[k].astype(float) - rec[k].permute(1, 2, 0).numpy() * 255).mean()
    print(f"{k}: pixel difference {diff:.1f} of 255")

# 2. Given recorded pictures, does the model give the recorded actions?
frames = [ds[i] for i in range(0, len(ds), 10)]
truth = np.stack([f["action"].numpy() for f in frames])
base = np.abs(truth - truth.mean(0))
print(f"guessing the average: joints {base[:, :7].mean():.3f} rad, gripper {base[:, 7].mean():.2f}")

for ckpt in sys.argv[1:]:
    cfg = PreTrainedConfig.from_pretrained(ckpt)
    cfg.device, cfg.pretrained_path = "cpu", ckpt
    policy = make_policy(cfg, ds_meta=meta).eval()
    dev = {"device": "cpu"}
    pre, post = make_pre_post_processors(
        cfg, pretrained_path=ckpt,
        preprocessor_overrides={"device_processor": dev, "normalizer_processor": dev},
        postprocessor_overrides={"unnormalizer_processor": dev})
    pred = []
    for f in frames:
        policy.reset()
        batch = {k: v for k, v in f.items() if k.startswith("observation.")}
        batch["task"] = f["task"]
        with torch.inference_mode():
            pred.append(post(policy.select_action(pre(batch))).squeeze(0).numpy())
    err = np.abs(np.stack(pred) - truth)
    print(f"{ckpt.split('/')[1]}: joints {err[:, :7].mean():.3f} rad, gripper {err[:, 7].mean():.2f}", flush=True)
