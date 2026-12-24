# Gripper firmware (ESP32, simulated in Wokwi)

Code: `gripper.ino`

| Test | Result |
|---|---|
| CLOSE, no contact | EMPTY |
| CLOSE, contact | HOLDING |
| OPEN | OPEN |
| Jam (STEP_DEG = 0) | FAULT |
| OPEN while in FAULT | ERR |
| RESET | OPEN |
| Normal loop, idle | overruns 0, not growing |
| delay(15) added | overruns 347 to 657 |
