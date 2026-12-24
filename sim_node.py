"""Block F: MuJoCo cell as a ROS 2 node. Publishes /joint_states and /camera/front, applies /joint_command.

Physics advances once per command, so no command is skipped. The camera is drawn at only
4 Hz, because software rendering is too slow for 20 Hz.
"""
import json, os, time
import mujoco
import numpy as np
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image, JointState
from std_msgs.msg import Float64MultiArray
from gym_cell import GymCell

FPS = json.load(open(os.path.join(os.environ["DATA"], "meta/info.json")))["fps"]
SEED = int(os.environ.get("SEED", "10000"))  # sets where the cube starts
CAMERA_HZ = 4


class SimNode(Node):
    def __init__(self):
        super().__init__("sim_node")
        gym = GymCell(seed=SEED)
        gym.reset()
        self.sim = gym.cell  # the Day 1 cell, used directly to step without drawing
        self.cmd = None      # last command; held when no new one arrives
        self.last_cmd_time = 0.0
        self.success = False
        self.pub = self.create_publisher(JointState, "/joint_states", 10)
        self.cam = self.create_publisher(Image, "/camera/front", 10)
        self.create_subscription(Float64MultiArray, "/joint_command", self.on_cmd, 50)
        self.create_timer(1.0 / FPS, self.tick)
        self.create_timer(1.0 / CAMERA_HZ, self.publish_camera)

    def physics_step(self):
        """Same as Cell.step(), without rendering the cameras."""
        sim = self.sim
        low, high = sim.model.actuator_ctrlrange[:7].T
        sim.data.ctrl[:7] = np.clip(self.cmd[:7], low, high)
        sim.data.ctrl[7] = 255.0 * (1.0 - np.clip(self.cmd[7], 0.0, 1.0))
        for _ in range(sim.n_substeps):
            mujoco.mj_step(sim.model, sim.data)
        if sim.is_success() != self.success:
            self.success = not self.success
            self.get_logger().info(f"cube in bin: {self.success}")

    def on_cmd(self, msg):
        self.cmd = np.asarray(msg.data, dtype=float)
        self.last_cmd_time = time.monotonic()
        self.physics_step()

    def tick(self):
        # No new command for 0.25 s: keep moving toward the last target.
        if self.cmd is not None and time.monotonic() - self.last_cmd_time > 0.25:
            self.physics_step()
        d = self.sim.data
        js = JointState()
        js.header.stamp = self.get_clock().now().to_msg()
        js.position = np.r_[d.qpos[self.sim._arm_qpos], d.qpos[self.sim._finger_qpos].sum()].tolist()
        self.pub.publish(js)

    def publish_camera(self):
        frame = np.ascontiguousarray(self.sim.render("front"))
        img = Image()
        img.header.stamp = self.get_clock().now().to_msg()
        img.header.frame_id = "front"
        img.height, img.width = frame.shape[:2]
        img.encoding = "rgb8"
        img.step = img.width * 3  # bytes per row
        img.data = frame.tobytes()
        self.cam.publish(img)


def main():
    rclpy.init()
    rclpy.spin(SimNode())


if __name__ == "__main__":
    main()
