import sys
from collections import Counter
from pathlib import Path
import numpy as np
import torch
from gym_cell import GymCell
from lerobot.configs.policies import PreTrainedConfig
from lerobot.datasets import LeRobotDatasetMetadata
from lerobot.policies.factory import make_policy, make_pre_post_processors

ckpt = sys.argv[1]
meta = LeRobotDatasetMetadata("local/gym_day1", root=Path.home() / "Projects/robot-demo-data-pipeline/data/pick_cube_v2")
cfg = PreTrainedConfig.from_pretrained(ckpt)
cfg.device, cfg.pretrained_path = "cpu", ckpt
policy = make_policy(cfg, ds_meta=meta).eval()
dev = {"device": "cpu"}
pre, post = make_pre_post_processors(
    cfg, pretrained_path=ckpt,
    preprocessor_overrides={"device_processor": dev, "normalizer_processor": dev},
    postprocessor_overrides={"unnormalizer_processor": dev})

NAMES = ("cube", "cylinder", "block")
for label, seed0 in (("TRAINED positions", 0), ("NEW positions", 10000)):
    kinds, offsets = Counter(), []
    for seed in range(seed0, seed0 + 20):
        env = GymCell(seed=seed)
        obs = env.reset()
        cell = env.cell
        policy.reset()
        z0 = {n: cell.object_pos(n)[2] for n in NAMES}
        lifted, grab, ok = set(), None, False
        for t in range(600):
            batch = {"task": meta.tasks.index[0]}
            for k, v in obs.items():
                if k.startswith("observation.images."):
                    batch[k] = torch.from_numpy(np.ascontiguousarray(v)).permute(2, 0, 1).float() / 255.0
                elif k.startswith("observation."):
                    batch[k] = torch.as_tensor(v, dtype=torch.float32)
            with torch.inference_mode():
                action = post(policy.select_action(pre(batch))).squeeze(0).numpy()
            if grab is None and action[7] > 0.5:  # first time it tries to grip
                tcp = cell.data.site("tcp").xpos[:2]
                dist = {n: float(np.linalg.norm(cell.object_pos(n)[:2] - tcp)) for n in NAMES}
                grab = (min(dist, key=dist.get), dist)
                offsets.append(100 * dist["cube"])
            obs = env.step(action)
            lifted |= {n for n in NAMES if cell.object_pos(n)[2] - z0[n] > 0.03}
            if env.is_success():
                ok = True
                break
        if ok:
            kind = "success"
        elif "cube" in lifted:
            kind = "lifted the cube, not into the bin"
        elif lifted:
            kind = "lifted the wrong object"
        elif grab is None:
            kind = "never closed the gripper"
        elif grab[0] != "cube" and grab[1][grab[0]] < 0.05:
            kind = "went to the wrong object"
        elif grab[1]["cube"] < 0.06:
            kind = "at the cube, missed the grip"
        else:
            kind = "closed far from the cube"
        kinds[kind] += 1
        where = f" (cube {100 * grab[1]['cube']:.1f} cm away at grip)" if grab else ""
        print(f"seed {seed}: {kind}{where}", flush=True)
    print(f"== {label}: " + " | ".join(f"{k}: {v}" for k, v in kinds.most_common()))
    if offsets:
        print(f"== {label}: typical distance to cube at grip {np.median(offsets):.1f} cm", flush=True)
