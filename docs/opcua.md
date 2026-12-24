# OPC UA bridge

`opcua_bridge.py` polls the PLC over Modbus TCP every 200 ms and serves the values at `opc.tcp://localhost:4840/neura/`.

## Address space

```text
Objects
└── Cell                ns=2;s=Cell
    ├── State           ns=2;s=Cell.State          String
    ├── RobotEnabled    ns=2;s=Cell.RobotEnabled   Boolean
    ├── CycleCount      ns=2;s=Cell.CycleCount     Int64
    └── LastResult      ns=2;s=Cell.LastResult     String
```

## E-stop to subscription event (20 trials each)

| Publishing interval | Min | Mean | Max |
|---|---|---|---|
| 500 ms | 107 ms | 360 ms | 663 ms |
| 50 ms | 41 ms | 137 ms | 249 ms |

Main delay sources: the bridge's poll period and the publishing interval.

## One read on the wire (loopback)

| | Modbus TCP | OPC UA |
|---|---|---|
| Application messages | 2 | 13 (connect, session, read, close) |
| Read request / response frame | 78 / 79 bytes | 207 / 156 bytes |
| Request to response | 1.08 ms | 0.20 ms |

The times are not like for like: the PLC answers Modbus, while the bridge answers OPC UA from memory.

## What each knows

- A Modbus register holds a 16-bit number at an address; its meaning lives in separate documentation.
- An OPC UA node carries its name, NodeId and data type, and its value comes with a timestamp and status.
