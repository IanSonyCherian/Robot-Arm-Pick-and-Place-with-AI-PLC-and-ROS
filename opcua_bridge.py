"""Block D: OPC UA server that mirrors the PLC cell state (PLC -> Modbus -> OPC UA)."""
import asyncio, sys
from asyncua import Server, ua
from cellio import Cell

PLC_HOST = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"

async def main():
    cell = Cell(PLC_HOST)
    server = Server()
    await server.init()
    server.set_endpoint("opc.tcp://0.0.0.0:4840/neura/")
    server.set_server_name("Gym Cell")
    idx = await server.register_namespace("urn:neura:gymcell")

    def nid(name): return ua.NodeId(name, idx)          # gives ns=2;s=<name>
    def bname(name): return ua.QualifiedName(name, idx)

    obj = await server.nodes.objects.add_object_with_id(nid("Cell"), bname("Cell"))
    state = await obj.add_variable_with_id(nid("Cell.State"), bname("State"), ua.Variant("IDLE", ua.VariantType.String))
    enabled = await obj.add_variable_with_id(nid("Cell.RobotEnabled"), bname("RobotEnabled"), ua.Variant(False, ua.VariantType.Boolean))
    count = await obj.add_variable_with_id(nid("Cell.CycleCount"), bname("CycleCount"), ua.Variant(0, ua.VariantType.Int64))
    last = await obj.add_variable_with_id(nid("Cell.LastResult"), bname("LastResult"), ua.Variant("none", ua.VariantType.String))

    async with server:
        print(f"OPC UA server on opc.tcp://localhost:4840/neura/ (namespace index {idx})")
        prev = cell.status()
        while True:
            s, o = cell.status(), cell.outputs()
            if s["cycle_count"] > prev["cycle_count"]:      # a cycle finished
                await last.write_value("success")
            elif s["state"] == "FAULT" and prev["state"] != "FAULT":
                await last.write_value("fail")
            prev = s
            await state.write_value(s["state"])
            await enabled.write_value(o["robot_enable"])
            await count.write_value(s["cycle_count"])
            await asyncio.sleep(0.2) # 5 Hz poll of the PLC

if __name__ == "__main__":
    asyncio.run(main())
