# Industrial protocol comparison

| | Modbus TCP | EtherCAT | PROFINET IO | EtherNet/IP |
|---|---|---|---|---|
| Transport | TCP/IP, port 502 | Raw Ethernet, EtherType 0x88A4 | Cyclic RT: raw Ethernet, EtherType 0x8892; setup and acyclic over UDP/IP | CIP over TCP 44818 (explicit) and UDP 2222 (implicit I/O) |
| Roles | Client / server | MainDevice / SubDevices | IO-Controller / IO-Device | Scanner / Adapter |
| Data exchange | Polled request/response | One frame passes all devices; each reads and writes its part on the fly | Cyclic frames per device | Cyclic implicit I/O at the requested packet interval (RPI) |
| Typical cycle time | About 10-100 ms, not deterministic | 1 ms or less, down to about 100 us; distributed clocks sync below 1 us | RT about 1-10 ms; IRT below 1 ms with special switches | About 1-100 ms |
| Device description file | None | ESI (XML) | GSDML (XML) | EDS |
| Addressing | Coil / register numbers | Position, node address, or logical via FMMU | Device name (DCP), slot / subslot | IP + CIP assembly instances |

Table source: project guide, Appendix A.

## What I observed

### Modbus TCP (my own capture, loopback)

| Function code | Address | Response time |
|---|---|---|
| 1, Read Coils | 0 | 0.675 ms |
| 3, Read Holding Registers | 0 | 1.078 ms |
| 6, Write Single Register | 1024 (%MW0) | 0.667 ms |

One request/response pair per function code. Addresses for codes 1 and 3 are from the client code.

### EtherCAT (Wireshark sample capture of Beckhoff devices starting up)

- EtherType 0x88A4 directly over Ethernet, no IP header.
- Broadcast read (BRD) of register 0x130: working counter 0 when sent, 5 on return, so five devices responded.
- Cyclic data uses separate LRD and LWR commands; the capture contains no LRW.
- Cycles about 60 ms apart in the part inspected, far slower than typical EtherCAT operation.
