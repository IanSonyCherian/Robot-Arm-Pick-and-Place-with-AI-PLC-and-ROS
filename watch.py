import sys
import numpy as np
import rerun as rr
import torch
from PIL import Image
from gym_cell import GymCell
from lerobot.configs.policies import PreTrainedConfig
from lerobot.datasets import LeRobotDatasetMetadata
from lerobot.policies.factory import make_policy, make_pre_post_processors
from pathlib import Path

CKPT = "ckpts/lora-50-20261222-195330/008000/pretrained_model"
meta = LeRobotDatasetMetadata("local/gym_day1", root=Path.home() / "Projects/robot-demo-data-pipeline/data/pick_cube")
cfg = PreTrainedConfig.from_pretrained(CKPT)
cfg.device, cfg.pretrained_path = "cpu", CKPT
policy = make_policy(cfg, ds_meta=meta).eval()
dev = {"device": "cpu"}
pre, post = make_pre_post_processors(
    cfg, pretrained_path=CKPT,
    preprocessor_overrides={"device_processor": dev, "normalizer_processor": dev},
    postprocessor_overrides={"unnormalizer_processor": dev})

rr.init("watch_smolvla", spawn=True)  # opens the viewer window
for seed in (0, 1, 2):  # positions it was trained on
    env = GymCell(seed=seed)
    obs, frames = env.reset(), []
    policy.reset()
    print(f"try with seed {seed} ...", flush=True)
    for t in range(600):
        batch = {"task": meta.tasks.index[0]}
        for k, v in obs.items():
            if k.startswith("observation.images."):
                batch[k] = torch.from_numpy(np.ascontiguousarray(v)).permute(2, 0, 1).float() / 255.0
            elif k.startswith("observation."):
                batch[k] = torch.as_tensor(v, dtype=torch.float32)
        with torch.inference_mode():
            action = post(policy.select_action(pre(batch))).squeeze(0).numpy()
        obs = env.step(action)
        rr.set_time("step", sequence=t)
        for cam in ("front", "wrist"):
            rr.log(cam, rr.Image(obs[f"observation.images.{cam}"]).compress(jpeg_quality=80))
        if t % 2 == 0:
            frames.append(Image.fromarray(obs["observation.images.front"]))
        if env.is_success():
            frames[0].save("smolvla_pick.gif", save_all=True, append_images=frames[1:], duration=100, loop=0)
            print(f"seed {seed}: SUCCESS after {t + 1} steps, saved smolvla_pick.gif")
            sys.exit()
    print(f"seed {seed}: failed")
