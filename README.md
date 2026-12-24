# Robot Arm Pick and Place with AI, PLC and ROS

![Python](https://img.shields.io/badge/Python-3.12-3776AB) ![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C) ![LeRobot](https://img.shields.io/badge/LeRobot-0.6.1-FFD21E) ![LoRA](https://img.shields.io/badge/SmolVLA-LoRA-8A2BE2) ![MuJoCo](https://img.shields.io/badge/MuJoCo-sim-1F4E99) ![AWS](https://img.shields.io/badge/AWS-SageMaker-FF9900) ![ROS 2](https://img.shields.io/badge/ROS%202-Jazzy-22314E) ![PLC](https://img.shields.io/badge/PLC-OpenPLC-2E8B57)

![Robot arm putting the cube in the bin](smolvla_pick.gif)

*SmolVLA + LoRA (50 demos) at a position seen in training. New positions are much harder, see Results.*

I built a simulated robot cell where an arm has to put a cube in a bin. Two AI models learn the task from recorded demonstrations: ACT, and SmolVLA fine-tuned with LoRA. I trained both on AWS SageMaker. I also programmed the robot's controls and tested them in simulation. A PLC starts the arm and handles the emergency stop. ROS 2 stops the arm when the PLC says so. OPC UA shares the machine data with other software. The best model, SmolVLA + LoRA, succeeds in 16 % of 50 new positions. The target was 70 % and was not reached.

## Results

Each model was tested on the same 50 new cube positions in simulation.

| Model | What was trained | Demos | Success | 95 % CI (Wilson) |
|---|---|---|---|---|
| **SmolVLA + LoRA** | 0.165 % of weights | 407 | **8/50 = 16 %** | 8-29 % |
| SmolVLA + LoRA | 0.165 % of weights | 50 | 0/50 = 0 % | 0-7 % |
| ACT | all weights | 407 | 3/50 = 6 % | 2-16 % |
| ACT | all weights | 50 | 1/50 = 2 % | 0-11 % |

More demos clearly helped SmolVLA. ACT's change is too small to tell apart from chance.

**LoRA** trains small add-on weights (742,656 of 450.8 million) and freezes the rest. The saved add-on is only 2.8 MB.

## How the robot learns

```mermaid
flowchart TD
  D["Recorded demonstrations<br>426 recorded, 407 passed the quality check"]
  subgraph S["Training on AWS SageMaker"]
    A["ACT<br>trained from scratch"]
    L["SmolVLA + LoRA<br>pretrained model, fine-tuned"]
  end
  D --> A
  D --> L
  A --> TA["Test on 50 new positions<br>6 % success"]
  L --> TL["Test on 50 new positions<br>16 % success"]
```

## How the cell is controlled

```mermaid
flowchart LR
  P["PLC<br>start and emergency stop"] -->|run or stop| R["ROS 2<br>safety check"]
  R -->|move| M["Simulated arm"]
  R -->|cycle done| P
  P -->|Modbus TCP| O["OPC UA bridge<br>data for factory software"]
```

Here the arm replays a recorded motion. Connecting the AI models to ROS 2 is the next step.

| Part | Built with |
|---|---|
| PLC logic | OpenPLC v4, Structured Text (not safety-rated) |
| Safety check | ROS 2 Jazzy in Docker |
| Data bridge | OPC UA in Python (asyncua) |
| Network analysis | Wireshark: Modbus TCP, OPC UA, EtherCAT |
| Gripper firmware | ESP32, C++, tested separately in Wokwi |

## Why it fails (ACT, 407 demos, 20 new positions)

| Result | Tries |
|---|---|
| Reached the cube, missed the grip | 7 |
| Closed far from the cube | 5 |
| Went to the wrong object | 5 |
| Success | 2 |
| Lifted the cube, missed the bin | 1 |

Aiming is the main problem.

## Speed and cost

A new action is due every 50 ms. SmolVLA on a laptop CPU takes 160 ms on average (worst 8.7 s), ACT 1 ms (worst 171 ms).

AWS spend, 1-24 December, including an earlier project: $18.48.

## Links
- Training: https://wandb.ai/zlatanian3/robot-cell-stack
- Evaluation: https://wandb.ai/zlatanian3/neura-gym-day2
- Notes: [ROS 2](docs/ros2.md), [gripper](docs/gripper.md), [OPC UA](docs/opcua.md), [protocols](docs/protocol_comparison.md)
