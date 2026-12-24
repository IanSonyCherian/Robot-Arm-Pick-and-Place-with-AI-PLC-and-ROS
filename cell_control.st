PROGRAM cell_control
  VAR
    (* Virtual inputs, written by the HMI over Modbus (holding registers) *)
    hmi_estop_ok     AT %MW0 : INT;    (* 1 = E-stop released *)
    hmi_door_closed AT %MW1 : INT;     (* 1 = door closed *)
    hmi_start        AT %MW2 : INT;    (* button, rising edge *)
    hmi_reset        AT %MW3 : INT;    (* button *)
    cycle_done       AT %MW4 : INT;    (* pulse from the robot side *)
    (* Outputs *)
    robot_enable     AT %QX0.0 : BOOL;
    lamp_green       AT %QX0.1 : BOOL;
    lamp_red         AT %QX0.2 : BOOL;
    state_out        AT %QW0 : INT;    (* 0 IDLE, 1 RUNNING, 2 FAULT *)
    count_out        AT %QW1 : INT;
    (* Internal *)
    state        : INT := 0;
    safe         : BOOL;
    count_pulse : BOOL;
    start_edge : R_TRIG;
    done_edge    : R_TRIG;
    cycle_timer : TON;
    counter      : CTU;
  END_VAR

  safe := (hmi_estop_ok = 1) AND (hmi_door_closed = 1);
  start_edge(CLK := hmi_start = 1);
  done_edge(CLK := cycle_done = 1);
  cycle_timer(IN := state = 1, PT := T#30s);   (* task B3: set to longest demo + 50 % *)
  count_pulse := FALSE;

  CASE state OF
    0: (* IDLE *)
      IF safe AND start_edge.Q THEN
        state := 1;
      END_IF;
    1: (* RUNNING *)
      IF NOT safe OR cycle_timer.Q THEN
        state := 2;
      ELSIF done_edge.Q THEN
        count_pulse := TRUE;
        state := 0;
      END_IF;
    2: (* FAULT: latched until safe AND reset *)
      IF safe AND (hmi_reset = 1) THEN
        state := 0;
      END_IF;
  END_CASE;

  counter(CU := count_pulse, R := FALSE, PV := 32767);
  robot_enable := (state = 1) AND safe;   (* drops in the same scan as safe *)
  lamp_green := state = 1;
  lamp_red := state = 2;
  state_out := state;
  count_out := counter.CV;
END_PROGRAM
