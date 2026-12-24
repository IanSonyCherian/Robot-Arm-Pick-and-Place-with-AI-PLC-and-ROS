# Robot Arm Pick and Place with AI, PLC and ROS

![Python](https://img.shields.io/badge/Python-3.12-3776AB) ![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C) ![LeRobot](https://img.shields.io/badge/LeRobot-0.6.1-FFD21E) ![LoRA](https://img.shields.io/badge/SmolVLA-LoRA-8A2BE2) ![MuJoCo](https://img.shields.io/badge/MuJoCo-sim-1F4E99) ![AWS](https://img.shields.io/badge/AWS-SageMaker-FF9900) ![ROS 2](https://img.shields.io/badge/ROS%202-Jazzy-22314E) ![PLC](https://img.shields.io/badge/PLC-OpenPLC-2E8B57)

![Robot arm putting the cube in the bin](smolvla_pick.gif)

*SmolVLA + LoRA (50 demos) at a position seen in training. New positions are much harder, see Results.*

I built a simulated robot cell where an arm has to put a cube in a bin. Two AI models learn the task from recorded demonstrations: ACT, and SmolVLA fine-tuned with LoRA. I trained both on AWS SageMaker. I also programmed the robot's controls and tested them in simulation. A PLC starts the arm and handles the emergency stop. ROS 2 stops the arm when the PLC says so. OPC UA shares the machine data with other software. The best model, SmolVLA + LoRA, succeeds in 16 % of 50 new positions.

## Results

Each model was tested on the same 50 new cube positions in simulation.

| Model | What was trained | Demos | Success |
|---|---|---|---|
| **SmolVLA + LoRA** | 0.165 % of weights | 407 | **8/50 = 16 %** |
| SmolVLA + LoRA | 0.165 % of weights | 50 | 0/50 = 0 % |
| ACT | all weights | 407 | 3/50 = 6 % |
| ACT | all weights | 50 | 1/50 = 2 % |



## How the robot learns

```mermaid
flowchart TD
  D["407 examples of the task"] --> S["Training on AWS"]
  S --> A["ACT<br>works 6 % of the time"]
  S --> L["SmolVLA + LoRA<br>works 16 % of the time"]
```

## How the cell is controlled

```mermaid
flowchart LR
  P["PLC<br>start and emergency stop"] --> R["ROS 2<br>moves or stops the arm"]
  R --> M["Simulated arm<br>repeats a recorded movement,<br>not controlled by AI yet"]
  P --> O["OPC UA<br>shares the data"]
```


## Why it fails (ACT, 407 demos, 20 new positions)

| Result | Tries |
|---|---|
| Reached the cube, missed the grip | 7 |
| Closed far from the cube | 5 |
| Went to the wrong object | 5 |
| Success | 2 |
| Lifted the cube, missed the bin | 1 |


## Cost


Total AWS spend in December: $18.48.

## Limitations

- **Speed:** SmolVLA is too slow to control a real robot on my laptop, which runs it without a graphics card. It sometimes pauses almost 9 seconds before moving.
- **Scope:** one robot arm and one object to move (a cube), to keep the complexity manageable.
- **Simulation only:** nothing was tested on real hardware.

## Links
- Training: https://wandb.ai/zlatanian3/robot-cell-stack
- Evaluation: https://wandb.ai/zlatanian3/neura-gym-day2
- Notes: [ROS 2](docs/ros2.md), [gripper](docs/gripper.md), [OPC UA](docs/opcua.md), [protocols](docs/protocol_comparison.md)
