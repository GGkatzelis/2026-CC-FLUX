(*
    FB_TempPID  -  discrete PID for the GC-Sampler Peltier temperature loop.
    Reusable, self-contained (no external library needed).

    Design choices:
      * Derivative-on-measurement (uses PV, not error) -> no "setpoint kick"
        when JAMES changes the setpoint.
      * Integral clamping anti-windup -> integrator can never exceed the output
        limits, so recovery from saturation is immediate.
      * Signed output in per-mille [-1000 .. +1000]:  + = heat, - = cool, 0 = off.
      * Call once per task cycle with the fixed cycle time in rDt (here 0.03 s).

    Sign convention:  error = setpoint - actual.
      too cold  (actual < setpoint) -> error > 0 -> output > 0 -> HEAT.
      too warm  (actual > setpoint) -> error < 0 -> output < 0 -> COOL.
*)
FUNCTION_BLOCK FB_TempPID
VAR_INPUT
    rSetpoint : REAL;                 // desired temperature      [degC]
    rActual   : REAL;                 // measured temperature     [degC]
    rKp       : REAL;                 // proportional gain        [permille / degC]
    rKi       : REAL;                 // integral gain            [permille / (degC*s)]
    rKd       : REAL;                 // derivative gain          [permille*s / degC]
    rDt       : REAL;                 // sample time              [s]
    rOutMin   : REAL := -1000.0;      // lower output limit (full cool)
    rOutMax   : REAL :=  1000.0;      // upper output limit (full heat)
    xEnable   : BOOL;                 // TRUE = run; FALSE = hold reset/output 0
    xReset    : BOOL;                 // TRUE = clear integrator & state
END_VAR
VAR_OUTPUT
    rOutput    : REAL;                // signed control effort  [-1000..1000]
    xSaturated : BOOL;                // TRUE while output is clamped
END_VAR
VAR
    rIntegral   : REAL;
    rActualPrev : REAL;
    xFirst      : BOOL := TRUE;
    rError      : REAL;
    rDeriv      : REAL;
    rRaw        : REAL;
END_VAR

// ---- disabled / reset: hold a clean, safe state ----
IF xReset OR NOT xEnable THEN
    rIntegral   := 0.0;
    rActualPrev := rActual;
    xFirst      := TRUE;
    rOutput     := 0.0;
    xSaturated  := FALSE;
    RETURN;
END_IF

IF rDt <= 0.0 THEN
    RETURN;                          // guard against bad cycle time
END_IF

rError := rSetpoint - rActual;

// ---- derivative on measurement ----
IF xFirst THEN
    rDeriv := 0.0;                   // no derivative kick on the first cycle
    xFirst := FALSE;
ELSE
    rDeriv := (rActual - rActualPrev) / rDt;
END_IF
rActualPrev := rActual;

// ---- integral with clamping anti-windup ----
rIntegral := rIntegral + rKi * rError * rDt;
IF rIntegral > rOutMax THEN
    rIntegral := rOutMax;
ELSIF rIntegral < rOutMin THEN
    rIntegral := rOutMin;
END_IF

// ---- PID sum (note the minus on the derivative term) ----
rRaw := rKp * rError + rIntegral - rKd * rDeriv;

// ---- output clamp ----
xSaturated := FALSE;
IF rRaw > rOutMax THEN
    rOutput := rOutMax;  xSaturated := TRUE;
ELSIF rRaw < rOutMin THEN
    rOutput := rOutMin;  xSaturated := TRUE;
ELSE
    rOutput := rRaw;
END_IF
