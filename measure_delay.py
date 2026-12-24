"""Task D2: time from E-stop write (Modbus) to the OPC UA data-change event."""
import asyncio, random, statistics, time
from asyncua import Client, ua
from cellio import Cell, ESTOP_OK, DOOR_CLOSED, START, RESET

URL = "opc.tcp://localhost:4840/neura/"
TRIALS = 20

class Handler:
    def __init__(self):
        self.events = asyncio.Queue()

    def datachange_notification(self, node, value, data):
        self.events.put_nowait((time.perf_counter(), value))

async def wait_for(handler, wanted):
    while True:
        t, value = await asyncio.wait_for(handler.events.get(), 5)
        if value is wanted:
            return t

async def measure(client, cell, interval_ms):
    handler = Handler()
    sub = await client.create_subscription(interval_ms, handler)
    await sub.subscribe_data_change(client.get_node(ua.NodeId("Cell.RobotEnabled", 2)))
    delays = []
    for _ in range(TRIALS):
        cell.set(ESTOP_OK, 1); cell.set(DOOR_CLOSED, 1)
        cell.pulse(RESET)
        await asyncio.sleep(0.1)
        cell.pulse(START)
        await wait_for(handler, True)
        await asyncio.sleep(random.uniform(0, 1))   # hit different points of each cycle
        t0 = time.perf_counter()
        cell.set(ESTOP_OK, 0)
        delays.append((await wait_for(handler, False) - t0) * 1000)
    await sub.delete()
    print(f"publishing interval {interval_ms:>3} ms: min {min(delays):.0f}  "
          f"mean {statistics.mean(delays):.0f}  max {max(delays):.0f} ms  (n={TRIALS})")

async def main():
    cell = Cell()
    async with Client(URL) as client:
        for interval_ms in (500, 50):
            await measure(client, cell, interval_ms)
    cell.set(ESTOP_OK, 1); cell.pulse(RESET)   # leave the cell IDLE

asyncio.run(main())
