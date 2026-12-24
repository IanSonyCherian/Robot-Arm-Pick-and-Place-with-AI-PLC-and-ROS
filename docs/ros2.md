# ROS 2 layer (Jazzy, in Docker)

sim_node (simulated robot), interlock_node (PLC to ROS), replay_node (plays a recorded pick).

## Results
- Pick and place: cube in bin.
- E-stop: PLC goes to FAULT, commands stop.
- F1: no command after /cell/enabled=False (last one 37 ms before). E-stop to interlock can add up to about 70 ms (20 ms PLC scan + 50 ms poll), plus communication.
- F2: /joint_states 18.0 Hz (std 30.6 ms) and 16.5 Hz (std 26.8 ms), target 20 Hz. Likely cause: camera rendering blocks sim_node.
- F3: PLC switched off: interlock reports disabled (fail-safe).
- F4: replaced a blocking 0.1 s sleep with a timer.

## Problem solved
Rendering two cameras in software took 177 ms per step (budget 50 ms), so commands were skipped and the pick failed. Fix: one physics step per command, front camera only, at 4 Hz.

## F5: policy_node (design, not built)
- Inputs: camera images (front and wrist), robot state, /cell/enabled, task text (SmolVLA).
- Output: /joint_command at 20 Hz.
- Action chunking: the model predicts several future actions at once; the node sends one every 50 ms and predicts again before the queue is empty.
- On disable: clear the queue. Inference must not block the sending timer.

## Check questions
1. Joint commands use a topic: a continuous stream without replies. A service is one request and reply; an action is a long task with feedback and cancel.
2. A real robot uses safety-rated hardware such as STO (safe torque off) with brakes. ROS is not safety-rated.
3. MCAP stores timestamped, typed messages from many topics, including images. CSV does not do this well.
