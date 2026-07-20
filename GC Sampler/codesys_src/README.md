# GC-Sampler Peltier PID - CODESYS source (draft v1)

Plain-text Structured Text for the PixtEnd Peltier temperature loop, written
against `../PixtEnd_Modbus_Register_Map.md`. **This is a review draft - read the
"Before you download" section before touching the hardware.**

## Files

| File | CODESYS object | What it is |
|---|---|---|
| `FB_TempPID.st` | Function Block `FB_TempPID` | Reusable discrete PID (anti-windup, derivative-on-measurement). No library needed. |
| `GVL_MB.st` | GVL `GVL_MB` | The Modbus holding registers (setpoint, actual, status, …) that JAMES reads/writes. |
| `GVL_Cfg.st` | GVL `GVL_Cfg` | Fixed constants: PT100 scaling, safety limits, PWM period, cycle time. |
| `PiXtend_TASK_PRG.st` | Program `PiXtend_TASK_PRG` | The 30 ms loop: read PT100 → PID → PWM0A/0B, interlocks, telemetry. **Replaces the current open-loop body.** |

## How to put it into CODESYS

1. **Back up first** - `File → Save Project As…` a copy (the current project has no version history).
2. Under **Application**:
   - Right-click → *Add Object → GVL* → name **`GVL_MB`** → paste `GVL_MB.st`.
   - Same for **`GVL_Cfg`** ← `GVL_Cfg.st`.
   - Right-click → *Add Object → POU → Function Block* → **`FB_TempPID`** (ST) → paste `FB_TempPID.st` (declaration + body).
   - Open the existing **`PiXtend_TASK_PRG`** and replace its declaration+body with `PiXtend_TASK_PRG.st`.
3. **Add the Modbus TCP Server (slave):** under the **Ethernet** device add a *Modbus TCP Server / Slave*, and map its **holding-register** area to the `GVL_MB` variables at the addresses in the register map (telemetry 0–7, commands 20–32). Port 502 (already open).
4. **Confirm the PiXtend I/O symbols:** open the PiXtend device's *I/O mapping* and check the real names of `analogInput0`, `digitalInput0/1`, `wPWM0A/B`, `byPWM0Ctrl0`, `wPWM0Ctrl1`. Adjust the code if they differ. (This is also what the "No devdesc" error was about - you need the PiXtend V2-S package installed to build/download.)
5. **Build** (`F11`) and fix any symbol mismatches.

## Before you download (safety)

- ⚠️ **Set the TODOs in `GVL_Cfg.st` first** - PT100 scaling (`c_rTempMin/Max`, raw range) and `c_rOverTemp`. With wrong scaling the temperature reading and the over-temp cut-off are meaningless.
- ⚠️ **First test with the Peltier power DISCONNECTED.** Force a known temperature on the PT100 and check `GVL_MB.g_iPV_temp` reads correctly (°C ×10). Only then connect the Peltier.
- **Gains need tuning.** The defaults (`Kp=40, Ki=2, Kd=0` in `GVL_MB.st`) are placeholders. Start with P-only (`Ki=Kd=0`), a small setpoint step, and increase `Kp` until it responds without oscillating; then add a little `Ki`. Tune live via registers 30–32, or fix them in the GVL.
- The direction mapping matches scheme V2.4: **effort > 0 → HEAT (PWM0B)**, **effort < 0 → COOL (PWM0A)**, and both channels are never driven together.

## What JAMES does with it (later, on the JuGit repo)

JAMES only writes a **setpoint** (reg 20) + **enable** (reg 21) and reads **actual/status** (regs 0,2). It does *not* run the loop. The JSON records are in `../PixtEnd_Modbus_Register_Map.md` §"How JAMES consumes this".

## Known TODO / open items

- PT100 scaling + over-temp limit (from the PHOENIX transmitter config).
- PID gains (tune on the bench).
- `fan_ok` (status bit 8): no fan-feedback signal is wired - decide if needed.
- Comms-timeout action: currently **holds last setpoint**; switch to disable if preferred (see comment in `PiXtend_TASK_PRG.st` §3).
- Signed decode: JAMES read entity for temperature must decode 16-bit **signed** (values can be negative).
