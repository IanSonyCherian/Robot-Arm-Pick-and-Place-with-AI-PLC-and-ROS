"""Block F: reads robot_enable from the PLC (Modbus TCP) and publishes /cell/enabled.
Fail-safe: any communication error publishes False."""
import os
import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool
from cellio import Cell

class InterlockNode(Node):
    def __init__(self):
        super().__init__("interlock_node")
        self.cell = Cell(os.environ.get("PLC_HOST", "openplc"))
        self.pub = self.create_publisher(Bool, "/cell/enabled", 10)
        self.create_timer(0.05, self.tick) # 20 Hz

    def tick(self):
        try:
            enabled = bool(self.cell.outputs()["robot_enable"])
        except Exception as e: # lost PLC = not enabled
            self.get_logger().warn(f"PLC read failed: {e}")
            enabled = False
        self.pub.publish(Bool(data=enabled))

def main():
    rclpy.init()
    rclpy.spin(InterlockNode())

if __name__ == "__main__":
    main()
