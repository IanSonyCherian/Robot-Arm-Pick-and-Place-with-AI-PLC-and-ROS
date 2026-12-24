"""Modbus TCP access to the OpenPLC cell program (used by blocks B, D, F)."""
import time

from pymodbus.client import ModbusTcpClient

MW = 1024 # %MW0 = holding register 1024 (check the editor's Address Mapping Reference)
ESTOP_OK, DOOR_CLOSED, START, RESET, CYCLE_DONE = range(5) # %MW0..%MW4
STATES = {0: "IDLE", 1: "RUNNING", 2: "FAULT"}

class Cell:
    def __init__(self, host="127.0.0.1", port=502):
        self.c = ModbusTcpClient(host, port=port, timeout=0.5)
        if not self.c.connect():
            raise ConnectionError(f"No Modbus server at {host}:{port}")

    def set(self, idx, value): # write a virtual input (%MW)
        self.c.write_register(MW + idx, int(value))

    def pulse(self, idx, hold=0.1): # press and release a button
        self.set(idx, 1)
        time.sleep(hold) # hold longer than a few PLC scan cycles, or the edge is missed
        self.set(idx, 0)

    def outputs(self): # %QX0.0..0.2
        enable, green, red = self.c.read_coils(0, count=3).bits[:3]
        return {"robot_enable": enable, "lamp_green": green, "lamp_red": red}

    def status(self): # %QW0, %QW1
        state, count = self.c.read_holding_registers(0, count=2).registers
        return {"state": STATES.get(state, state), "cycle_count": count}
