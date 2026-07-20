(*
    GVL_Cfg  -  fixed configuration constants for the Peltier loop.

    !!! The values marked TODO must be set from the real hardware before you
        download to the Peltier, otherwise the temperature reading and the
        safety cut-offs will be wrong. Verify with the Peltier DISCONNECTED
        first (watch g_iPV_temp track a known temperature).
*)
VAR_GLOBAL CONSTANT
    // ---- PT100 / AI0 scaling : raw AI0 counts  ->  degC ----------------------
    // Linear:  T = c_rTempMin + (raw - c_rAiRawMin)*(c_rTempMax-c_rTempMin)
    //                                              /(c_rAiRawMax-c_rAiRawMin)
    //
    // These 4 values ARE NOT DOCUMENTED anywhere in the project files. The PHOENIX
    // MINI MCR-SL-PT100-UI-NC (2864273) ships UNCONFIGURED - its temperature range
    // and output type (0-10 V vs 4-20 mA) are set only by DIP switches S1/S2/S3 on
    // the unit. Get the numbers one of two ways:
    //
    //  (A) Read the DIP switches on the transmitter and decode with the datasheet
    //      "Konfigurationstabelle" (db_de_mini_mcr_sl_pt100_ui_nc_101949_de_08.pdf,
    //      section 7). S1 = range-start + output; S2 = range-end; S3 = U/I output.
    //      ALSO confirm the PiXtend AI0 jumper (0-10 V vs 0-20 mA) matches S3.
    //
    //  (B) RECOMMENDED - live 2-point calibration (bypasses all of the above and
    //      also cancels wiring/ADC offset). With the PLC online, substitute a
    //      precision resistor for the PT100 (IEC 60751): 100.00 ohm = 0 degC,
    //      119.40 ohm = 50 degC, 138.51 ohm = 100 degC. Note the raw counts in
    //      GVL_MB.g_iPvRaw at two points and fit the line below.
    //
    // Placeholder values (0..1023 -> -50..250) - MUST be replaced before use.
    c_rAiRawMin : REAL := 0.0;        // AI0 counts at c_rTempMin   (from A or B)
    c_rAiRawMax : REAL := 1023.0;     // AI0 counts at c_rTempMax   (from A or B)
    c_rTempMin  : REAL := -50.0;      // TODO degC at raw min
    c_rTempMax  : REAL := 250.0;      // TODO degC at raw max

    // ---- PT100 break/short detection (NAMUR "NC" transmitter) ---------------
    // Raw values just outside the valid band flag a sensor fault.
    c_rAiFaultLo : REAL := 5.0;       // below this -> sensor fault (open/under-range)
    c_rAiFaultHi : REAL := 1018.0;    // above this -> sensor fault (short/over-range)

    // ---- Safety --------------------------------------------------------------
    c_rOverTemp     : REAL := 70.0;   // TODO degC hard cut-off (outputs forced off)
    c_rAtSpBand     : REAL := 0.5;    // +/- degC for the "at setpoint" status bit
    c_tCommsTimeout : TIME := T#10S;  // JAMES heartbeat stale -> flag comms_timeout

    // ---- PWM -----------------------------------------------------------------
    c_wPwmPeriod : WORD := 1000;      // duty range 0..1000; must equal wPWM0Ctrl1
    c_rDt        : REAL := 0.03;      // task cycle = 30 ms (PiXtend_TASK interval)
END_VAR
