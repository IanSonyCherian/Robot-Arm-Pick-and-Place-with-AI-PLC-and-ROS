# Robot Arm Pick and Place with AI, PLC and ROS

A simulated pick-and-place cell: PLC logic, industrial protocols, ROS 2, gripper firmware and learned robot policies. Task: "put the cube in the bin".

```mermaid
flowchart LR
  PLC[OpenPLC: E-stop and sequence] <-->|enable / cycle done| ROS[ROS 2 interlock]
  PLC <-->|Modbus TCP| OPC[OPC UA bridge]
  ROS --> SIM[Simulated arm: replays a recorded motion]
  ESP[ESP32 gripper in Wokwi, standalone]
  DATA[Demos] --> TRAIN[SageMaker training] --> EVAL[50-try evaluation]
```

The trained policies do not drive the ROS 2 arm yet.

## Layers
- **PLC:** OpenPLC v4, Structured Text, Modbus TCP. Not safety-rated.
- **Network:** Modbus TCP, OPC UA and EtherCAT analysis in Wireshark.
- **OPC UA:** Python bridge (asyncua).
- **Gripper:** ESP32 firmware in C++, simulated in Wokwi.
- **ROS 2:** Jazzy in Docker, stops the arm when the PLC disables it or cannot be read.
- **Policies:** ACT and SmolVLA with LoRA, trained on AWS SageMaker.

## Results
50 new randomised positions per model. Target: 70 %. **Not reached.**

| Model | Demos | Trainable | Checkpoint | Success | Inference mean / max |
|---|---|---|---|---|---|
| ACT | 50 | 100 % | 197.1 MB | 2 % | 2 / 276 ms |
| ACT | 407 | 100 % | 197.1 MB | 6 % | 1 / 171 ms |
| SmolVLA+LoRA | 50 | 0.165 % | 2.8 MB (adapter) | 0 % | 203 / 18295 ms |
| SmolVLA+LoRA | 407 | 0.165 % | 2.8 MB (adapter) | 16 % | 160 / 8709 ms |

The control period is 50 ms. SmolVLA on a CPU is too slow for real time.

AWS spend, 1-24 December, including an earlier project: $18.48.

![SmolVLA (50 demos) succeeding at a TRAINED position](smolvla_pick.gif)

*SmolVLA (50 demos) at a position seen in training. Not representative of new positions.*

## Failure analysis (ACT, 407 demos, 20 new positions)
| Result | Tries |
|---|---|
| Reached the cube, missed the grip | 7 |
| Closed far from the cube | 5 |
| Went to the wrong object | 5 |
| Success | 2 |
| Lifted the cube, missed the bin | 1 |

Aiming is the main problem. Replanning every 10 steps instead of 100 (ACT, 50 demos) did not help.

## What I learned
- **Training:** more demos helped SmolVLA (0 to 16 %) far more than ACT (2 to 6 %).
- **PLC:** short pulses can be missed completely.
- **Network:** Modbus TCP is readable in plain text.
- **OPC UA:** the polling interval dominates the delay (mean 360 ms at 500 ms, 137 ms at 50 ms).
- **Gripper:** blocking delays disturb loop timing.
- **ROS 2:** slow rendering (177 ms) broke the first pick; lockstep simulation fixed it.
- **Evaluation:** success on trained positions says little about new ones.

## Links
- Training: https://wandb.ai/zlatanian3/robot-cell-stack
- Evaluation: https://wandb.ai/zlatanian3/neura-gym-day2
- Notes: [ROS 2](docs/ros2.md), [gripper](docs/gripper.md), [OPC UA](docs/opcua.md), [protocols](docs/protocol_comparison.md)
