# ROS 2 Jazzy + simulator libraries for the robot cell
FROM ros:jazzy
RUN apt-get update && apt-get install -y python3-pip libosmesa6 tmux
RUN pip install --break-system-packages "numpy<2" mujoco==4.2.0 pymodbus==3.16.3 pandas pyarrow==19.0.1
