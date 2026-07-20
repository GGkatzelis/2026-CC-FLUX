(*
    GVL_MB  -  Modbus-TCP holding registers, per PixtEnd_Modbus_Register_Map.md.

    These variables ARE the register contents. In the device tree, add a
    "Modbus TCP Server / Slave" under the Ethernet adapter and map its holding-
    register area to these variables at the addresses shown (0-based):

        Telemetry (PLC writes, JAMES reads, FC3):   0..7
        Commands  (JAMES writes, PLC reads, FC6/16): 20..32

    Temperatures & effort are signed INT (degC x10 / per-mille).  JAMES read
    entities use conversion_factor 0.1 and must decode 16-bit *signed*.
*)
VAR_GLOBAL
    // ---- Telemetry : PLC -> JAMES (read) ----
    g_iPV_temp         : INT;          // reg  0 : actual temperature  [degC x10]
    g_iSP_echo         : INT;          // reg  1 : setpoint in effect   [degC x10]
    g_wStatus          : WORD;         // reg  2 : status bitfield (see map)
    g_iEffort          : INT;          // reg  3 : applied PID effort  [-1000..1000]
    g_iPvRaw           : INT;          // reg  4 : raw AI0 counts (diag)
    g_wFaultCode       : WORD;         // reg  5 : 0 ok,1 PT100,3 overtemp,4 comms,5 supply
    g_wFwVersion       : WORD := 100;  // reg  6 : PLC program version (100 = v1.00)
    g_wHeartbeatPLC    : WORD;         // reg  7 : increments every cycle ("PLC alive")

    // ---- Commands : JAMES -> PLC (write) ----
    g_iSP_temp         : INT;          // reg 20 : temperature setpoint [degC x10]
    g_wEnable          : WORD;         // reg 21 : 1 = run PID, 0 = safe/off
    g_wMode            : WORD;         // reg 22 : 0 auto-PID, 1 force-heat, 2 force-cool, 3 off
    g_iManualEffort    : INT;          // reg 23 : bench effort when mode<>0 [-1000..1000]
    g_wMaxDuty         : WORD := 1000; // reg 24 : clamp on |effort| (0..1000)
    g_wHeartbeatMaster : WORD;         // reg 25 : JAMES increments each write (comms watchdog)

    // ---- Optional live PID tuning (drop if tuning in CODESYS) ----
    g_wKp_x100         : WORD := 4000; // reg 30 : Kp x100  (default 40.0)
    g_wKi_x100         : WORD := 200;  // reg 31 : Ki x100  (default  2.0)
    g_wKd_x100         : WORD := 0;    // reg 32 : Kd x100  (default  0.0)
END_VAR
