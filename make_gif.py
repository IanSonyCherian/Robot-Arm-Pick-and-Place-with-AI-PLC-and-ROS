"""Record one rollout of a checkpoint as a GIF for the README.

Usage:  python make_gif.py ckpts/<job>/<step>/pretrained_model --seed 10003 --cam observation.images.front
Try a few seeds; pick a successful one (and optionally one failure).
"""
import argparse

import imageio.v2 as imageio
import numpy as np
import torch
from lerobot.configs.policies import PreTrainedConfig
from lerobot.policies.act.modeling_act import ACTPolicy
from lerobot.policies.factory import make_pre_post_processors

from gym_cell import GymCell

p = argparse.ArgumentParser()
p.add_argument("ckpt")
p.add_argument("--seed", type=int, default=100_000)
p.add_argument("--cam", default="observation.images.front")
p.add_argument("--max_steps", type=int, default=600)
p.add_argument("--fps", type=int, default=15)
p.add_argument("--out", default="rollout.gif")
p.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
a = p.parse_args()

cfg = PreTrainedConfig.from_pretrained(a.ckpt)
cfg.device = a.device
policy = ACTPolicy.from_pretrained(a.ckpt, config=cfg).eval()
dev = {"device": a.device}
pre, post = make_pre_post_processors(policy.config, pretrained_path=a.ckpt,
                                     preprocessor_overrides={"device_processor": dev, "normalizer_processor": dev},
                                     postprocessor_overrides={"unnormalizer_processor": dev})

env = GymCell(seed=a.seed)
obs = env.reset()
policy.reset()
frames = []
for t in range(a.max_steps):
    if t % 2 == 0:
        frames.append(obs[a.cam])
    batch = {k: (torch.from_numpy(np.ascontiguousarray(v)).permute(2, 0, 1).float() / 255.0
                 if k.startswith("observation.images.") else torch.as_tensor(v, dtype=torch.float32))
             for k, v in obs.items() if k.startswith("observation.")}
    with torch.inference_mode():
        action = post(policy.select_action(pre(batch))).squeeze(0).cpu().numpy()
    obs = env.step(action)
    if env.is_success():
        frames.append(obs[a.cam])
        break
imageio.mimsave(a.out, frames, duration=1000 / a.fps, loop=0)
print(f"{a.out}: {len(frames)} frames, success={env.is_success()}")
