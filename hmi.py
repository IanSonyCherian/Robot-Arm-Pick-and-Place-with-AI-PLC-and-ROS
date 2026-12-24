"""Minimal HMI: python hmi.py safe|start|estop|release|door-open|reset|status"""
import sys
from cellio import Cell, ESTOP_OK, DOOR_CLOSED, START, RESET

cell = Cell() # host side: 127.0.0.1:502
cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
if cmd == "safe":
    cell.set(ESTOP_OK, 1); cell.set(DOOR_CLOSED, 1)
elif cmd == "start":
    cell.pulse(START)
elif cmd == "estop":
    cell.set(ESTOP_OK, 0)
elif cmd == "release":
    cell.set(ESTOP_OK, 1)
elif cmd == "door-open":
    cell.set(DOOR_CLOSED, 0)
elif cmd == "reset":
    cell.pulse(RESET)
print(cell.status(), cell.outputs())
