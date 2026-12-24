"""Block B test: drive the PLC program through its states."""
import sys, time
from cellio import Cell, ESTOP_OK, DOOR_CLOSED, START, RESET, CYCLE_DONE

cell = Cell(sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1")

def show(step):
    time.sleep(0.2) # wait a few PLC scan cycles
    s, o = cell.status(), cell.outputs()
    print(f"{step:<26}{s['state']:<9}count={s['cycle_count']} enable={o['robot_enable']:d}"
        f" green={o['lamp_green']:d} red={o['lamp_red']:d}")

cell.set(ESTOP_OK, 1); cell.set(DOOR_CLOSED, 1); show("safe, idle")
cell.pulse(START);                               show("start")
cell.pulse(CYCLE_DONE);                          show("cycle done")
cell.pulse(START);                               show("start again")
cell.set(ESTOP_OK, 0);                           show("E-stop pressed")
cell.pulse(RESET);                               show("reset while E-stop")
cell.set(ESTOP_OK, 1); cell.pulse(RESET);        show("E-stop released + reset")
