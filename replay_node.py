"""Block F: replays one recorded episode as /joint_command, only while /cell/enabled is True.
At the end of the episode it pulses CYCLE_DONE on the PLC and starts over."""
import glob, json, os
import pandas as pd
import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, Float64MultiArray
from cellio import Cell, CYCLE_DONE

DATA = os.environ["DATA"]
EPISODE = int(os.environ.get("EPISODE", "0"))
FPS = json.load(open(os.path.join(DATA, "meta/info.json")))["fps"]

def load_actions(episode):
    files = glob.glob(os.path.join(DATA, "data", "**", "*.parquet"), recursive=True)
    cols = ["episode_index", "frame_index", "action"]
    df = pd.concat(pd.read_parquet(f, columns=cols) for f in files)
    ep = df[df.episode_index == episode].sort_values("frame_index")
    return [list(map(float, a)) for a in ep.action]

class ReplayNode(Node):
    def __init__(self):
        super().__init__("replay_node")
        self.actions = load_actions(EPISODE)
        self.i = 0
        self.enabled = False
        self.waiting = False  # True after a cycle until the PLC disables the robot
        self.cell = Cell(os.environ.get("PLC_HOST", "openplc"))
        self.pub = self.create_publisher(Float64MultiArray, "/joint_command", 10)
        self.create_subscription(Bool, "/cell/enabled", self.on_enabled, 10)
        self.create_timer(1.0 / FPS, self.tick)
        self.get_logger().info(f"episode {EPISODE}: {len(self.actions)} steps at {FPS} fps")

    def on_enabled(self, msg):
        self.enabled = msg.data
        if not msg.data:
            self.waiting = False

    def tick(self):
        if not self.enabled or self.waiting:
            return # no command -> sim holds the last target
        self.pub.publish(Float64MultiArray(data=self.actions[self.i]))
        self.i += 1
        if self.i == len(self.actions):
            self.get_logger().info("cycle done")
            # F4: never sleep in a control callback; a timer releases CYCLE_DONE.
            self.cell.set(CYCLE_DONE, 1)
            self.release_timer = self.create_timer(0.1, self.end_pulse)
            self.waiting = True
            self.i = 0

    def end_pulse(self):
        self.release_timer.cancel()
        self.cell.set(CYCLE_DONE, 0)

def main():
    rclpy.init()
    rclpy.spin(ReplayNode())

if __name__ == "__main__":
    main()
