(*
    PiXtend_TASK_PRG  -  runs in the 30 ms PiXtend_TASK.

    Replaces the old open-loop "wCmdMode/wCmdPower" logic with a proper,
    JAMES-supervised temperature loop:

        PT100 (AI0) -> degC  ->  FB_TempPID(setpoint, actual)  ->  signed effort
                              ->  PWM0A (cool) / PWM0B (heat)

    Setpoint, enable, mode, limits and (optional) gains come from Modbus holding
    registers (GVL_MB); telemetry & status are written back for JAMES to read.

    Requires (elsewhere in the project):
      * FB_TempPID   (function block)
      * GVL_MB       (Modbus register variables, mapped in the Modbus TCP Server)
      * GVL_Cfg      (constants)
      * PLC_PRG already enables SPI via RPI_GPIO_OUT24 in the 100 ms MainTask.

    Symbols from the PiXtend V2-S I/O mapping used here:
      analogInput0, digitalInput0, digitalInput1, RPI_GPIO_OUT24,
      byPWM0Ctrl0, wPWM0Ctrl1, wPWM0A, wPWM0B
      (Confirm the exact I/O-mapping names in the device; adjust if needed.)
*)
PROGRAM PiXtend_TASK_PRG
VAR
    xInit    : BOOL := FALSE;

    // measurement
    iRaw     : INT;
    rTempC   : REAL;

    // decoded commands
    rSetpoint : REAL;
    xEnable   : BOOL;

    // interlocks / faults
    xDcOk        : BOOL;
    xPtFault     : BOOL;
    xOverTemp    : BOOL;
    xHbChanged   : BOOL;
    xCommsTimeout: BOOL;
    wLastHb      : WORD;
    tonComms     : TON;

    // control
    fbPID    : FB_TempPID;
    xRunPID  : BOOL;
    rEffort  : REAL;
    rAbs     : REAL;
    wDuty    : WORD;
END_VAR

// ============================================================ one-time setup
IF NOT xInit THEN
    RPI_GPIO_OUT24 := TRUE;                 // keep SPI enabled (as before)
    // 89 = 0b0101_1001 : Duty-Cycle mode (MODE=01), EnableA + EnableB, prescaler /8.
    // (FIX: old value 77 enabled channel A only -> HEAT produced no output.)
    byPWM0Ctrl0 := 89;
    wPWM0Ctrl1  := GVL_Cfg.c_wPwmPeriod;    // PWM period -> duty range 0..1000
    xInit := TRUE;
END_IF

// ============================================================ 1) read PT100
iRaw   := analogInput0;                     // raw AI0 counts (adjust type if WORD)
rTempC := GVL_Cfg.c_rTempMin
        + (INT_TO_REAL(iRaw) - GVL_Cfg.c_rAiRawMin)
        * (GVL_Cfg.c_rTempMax - GVL_Cfg.c_rTempMin)
        / (GVL_Cfg.c_rAiRawMax - GVL_Cfg.c_rAiRawMin);

xPtFault := (INT_TO_REAL(iRaw) < GVL_Cfg.c_rAiFaultLo)
         OR (INT_TO_REAL(iRaw) > GVL_Cfg.c_rAiFaultHi);

// ============================================================ 2) interlocks
// DI0 = DC_OK_7.5A (Peltier supply), DI1 = DC_OK_10A (rest). Both must be healthy.
xDcOk     := digitalInput0 AND digitalInput1;
xOverTemp := (NOT xPtFault) AND (rTempC > GVL_Cfg.c_rOverTemp);

// ============================================================ 3) comms watchdog
// JAMES increments g_wHeartbeatMaster each write cycle. If it stops changing for
// c_tCommsTimeout, flag it - but KEEP regulating to the last setpoint (holding is
// safer than cutting the Peltier mid-flight). Change to disable if you prefer.
xHbChanged := (GVL_MB.g_wHeartbeatMaster <> wLastHb);
wLastHb    := GVL_MB.g_wHeartbeatMaster;
tonComms(IN := NOT xHbChanged, PT := GVL_Cfg.c_tCommsTimeout);
xCommsTimeout := tonComms.Q;

// ============================================================ 4) decode command
rSetpoint := INT_TO_REAL(GVL_MB.g_iSP_temp) / 10.0;
xEnable   := (GVL_MB.g_wEnable = 1);

// fault code priority: supply < comms < overtemp < sensor
GVL_MB.g_wFaultCode := 0;
IF xCommsTimeout THEN GVL_MB.g_wFaultCode := 4; END_IF
IF NOT xDcOk     THEN GVL_MB.g_wFaultCode := 5; END_IF
IF xOverTemp     THEN GVL_MB.g_wFaultCode := 3; END_IF
IF xPtFault      THEN GVL_MB.g_wFaultCode := 1; END_IF

// PID runs only in auto mode with all hard interlocks satisfied
xRunPID := xEnable AND xDcOk AND (NOT xPtFault) AND (NOT xOverTemp)
           AND (GVL_MB.g_wMode = 0);

// ============================================================ 5) PID
fbPID(
    rSetpoint := rSetpoint,
    rActual   := rTempC,
    rKp       := WORD_TO_REAL(GVL_MB.g_wKp_x100) / 100.0,
    rKi       := WORD_TO_REAL(GVL_MB.g_wKi_x100) / 100.0,
    rKd       := WORD_TO_REAL(GVL_MB.g_wKd_x100) / 100.0,
    rDt       := GVL_Cfg.c_rDt,
    rOutMin   := -1.0 * WORD_TO_REAL(GVL_MB.g_wMaxDuty),
    rOutMax   :=        WORD_TO_REAL(GVL_MB.g_wMaxDuty),
    xEnable   := xRunPID,
    xReset    := NOT xEnable
);

CASE GVL_MB.g_wMode OF
    0:  rEffort :=        fbPID.rOutput;                             // auto PID
    1:  rEffort :=        ABS(INT_TO_REAL(GVL_MB.g_iManualEffort));  // force heat (+)
    2:  rEffort := -1.0 * ABS(INT_TO_REAL(GVL_MB.g_iManualEffort));  // force cool (-)
ELSE
        rEffort := 0.0;                                             // off / test
END_CASE

// hard safety override - always wins
IF (NOT xEnable) OR (NOT xDcOk) OR xPtFault OR xOverTemp THEN
    rEffort := 0.0;
END_IF

// ============================================================ 6) effort -> PWM
rAbs := ABS(rEffort);
IF rAbs > WORD_TO_REAL(GVL_MB.g_wMaxDuty) THEN
    rAbs := WORD_TO_REAL(GVL_MB.g_wMaxDuty);
END_IF
wDuty := REAL_TO_WORD(rAbs / 1000.0 * WORD_TO_REAL(GVL_Cfg.c_wPwmPeriod));

IF rEffort > 0.0 THEN            // HEAT : PWM on B, 0 on A
    wPWM0A := 0;
    wPWM0B := wDuty;
ELSIF rEffort < 0.0 THEN         // COOL : PWM on A, 0 on B
    wPWM0A := wDuty;
    wPWM0B := 0;
ELSE                            // OFF  : both channels low  (safe state)
    wPWM0A := 0;
    wPWM0B := 0;
END_IF

// ============================================================ 7) telemetry
GVL_MB.g_iPV_temp := REAL_TO_INT(rTempC * 10.0);
GVL_MB.g_iSP_echo := GVL_MB.g_iSP_temp;
GVL_MB.g_iEffort  := REAL_TO_INT(rEffort);
GVL_MB.g_iPvRaw   := iRaw;
GVL_MB.g_wFwVersion := 100;

GVL_MB.g_wStatus := 0;
IF xEnable                                  THEN GVL_MB.g_wStatus := GVL_MB.g_wStatus OR 16#0001; END_IF // enabled
IF rEffort > 0.0                            THEN GVL_MB.g_wStatus := GVL_MB.g_wStatus OR 16#0002; END_IF // heating
IF rEffort < 0.0                            THEN GVL_MB.g_wStatus := GVL_MB.g_wStatus OR 16#0004; END_IF // cooling
IF ABS(rSetpoint - rTempC) <= GVL_Cfg.c_rAtSpBand THEN GVL_MB.g_wStatus := GVL_MB.g_wStatus OR 16#0008; END_IF // at setpoint
IF xPtFault                                 THEN GVL_MB.g_wStatus := GVL_MB.g_wStatus OR 16#0010; END_IF // pt100 fault
IF xOverTemp                                THEN GVL_MB.g_wStatus := GVL_MB.g_wStatus OR 16#0020; END_IF // overtemp
IF digitalInput1                            THEN GVL_MB.g_wStatus := GVL_MB.g_wStatus OR 16#0040; END_IF // dc_ok_10A
IF digitalInput0                            THEN GVL_MB.g_wStatus := GVL_MB.g_wStatus OR 16#0080; END_IF // dc_ok_7.5A
// bit8 fan_ok : no fan feedback wired yet -> TODO
IF xCommsTimeout                            THEN GVL_MB.g_wStatus := GVL_MB.g_wStatus OR 16#0200; END_IF // comms timeout

GVL_MB.g_wHeartbeatPLC := GVL_MB.g_wHeartbeatPLC + 1;   // "PLC alive"
