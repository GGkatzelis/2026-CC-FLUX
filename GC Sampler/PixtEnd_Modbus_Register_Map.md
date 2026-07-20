# PixtEnd ↔ JAMES - Modbus-TCP Register Map (proposal v1)

*The contract between the CODESYS PID (Peltier) and JAMES. The PixtEnd is the **Modbus-TCP slave/server**; JAMES is the **master/client** (its `modbus_tcp` protocol, exactly like the existing Wago 750). Once approved, this drives both the PLC code and the JAMES JSON.*

---

## Conventions

- **All values are 16-bit registers (holding registers, "4xxxx").**
- **Addressing is 0-based** (what pymodbus / JAMES `registry_address` uses). The "4xxxx" label is documentation only. So "address 0" = the first holding register.
- **Temperatures = signed INT16 in °C × 10** (0.1 °C resolution). JAMES stores `conversion_factor = 0.1`. Example: 235 on the wire = 23.5 °C. Range of INT16 (−3276.8…+3276.7 °C) is far beyond anything physical.
- **Duty/effort = signed INT16, −1000…+1000** (‰ of full PWM; sign = direction: + heat, − cool). 0 = off.
- **Two zones for clarity** (not required by Modbus, just tidy):
  - **0–19 = telemetry** the PLC writes, JAMES **reads** (FC3).
  - **20–39 = commands** JAMES **writes** (FC6 single / FC16 multi), PLC reads.
- A holding register is physically read/write by either side; the split above is **convention**, enforced by who writes what in each program.

---

## Register table

### Telemetry — PLC → JAMES (read, FC3)

| Addr | Name | Type | Scale/unit | Meaning |
|---|---|---|---|---|
| 0 | `PV_temp` | INT16 | °C ×10 | **Actual Peltier/plate temperature** (from PT100) |
| 1 | `SP_temp_echo` | INT16 | °C ×10 | Setpoint currently in effect (echo of reg 20, after clamping) |
| 2 | `status` | WORD | bitfield | see **Status bits** below |
| 3 | `effort` | INT16 | −1000…1000 | Signed PID output actually applied (+heat/−cool) |
| 4 | `pv_raw` | INT16 | counts | Raw PT100/AI0 reading (diagnostics, unscaled) |
| 5 | `fault_code` | WORD | enum | 0 ok, 1 PT100 open, 2 PT100 short, 3 over-temp, 4 comms-timeout, 5 supply, 6 fan |
| 6 | `fw_version` | WORD | int | PLC program version (e.g. 100 = v1.00) |
| 7 | `heartbeat_plc` | WORD | counter | increments every PLC cycle-block; JAMES can detect "PLC alive" |

### Commands — JAMES → PLC (write, FC6/FC16)

| Addr | Name | Type | Scale/unit | Meaning | `borders` (JAMES clamp) |
|---|---|---|---|---|---|
| 20 | `SP_temp` | INT16 | °C ×10 | **Temperature setpoint** | e.g. `[-100, 600]` = −10…60 °C |
| 21 | `enable` | WORD | 0/1 | 1 = PID runs & drives Peltier; 0 = outputs off (safe) | `[0, 1]` |
| 22 | `mode` | WORD | enum | 0 = auto-PID (normal); 1 = force-heat; 2 = force-cool; 3 = off (manual/test) | `[0, 3]` |
| 23 | `manual_effort` | INT16 | −1000…1000 | Only used when `mode`≠0 (bench testing) | `[-1000, 1000]` |
| 24 | `max_duty` | WORD | 0…1000 | Clamp on |effort| (protect Peltier) | `[0, 1000]` |
| 25 | `heartbeat_master` | WORD | counter | JAMES increments each write cycle; PLC watches it (comms watchdog) | `[0, 65535]` |
| 30 | `Kp_x100` | WORD | ×100 | PID gain (tuning from JAMES, optional) | `[0, 65535]` |
| 31 | `Ki_x100` | WORD | ×100 | integral gain | `[0, 65535]` |
| 32 | `Kd_x100` | WORD | ×100 | derivative gain | `[0, 65535]` |

*(30–32 optional. If you'd rather fix PID gains in the PLC and re-download to tune, drop them and the map ends at 25.)*

### Status word (register 2) — bit definitions

| Bit | Name | Meaning |
|---|---|---|
| 0 | `enabled` | PID active & driving |
| 1 | `heating` | effort > 0 (PWM on channel B) |
| 2 | `cooling` | effort < 0 (PWM on channel A) |
| 3 | `at_setpoint` | |PV − SP| ≤ hysteresis |
| 4 | `pt100_fault` | sensor open/short detected |
| 5 | `overtemp` | PV above safety limit → outputs forced off |
| 6 | `dc_ok_10A` | 24 V/10 A supply healthy (DI1) |
| 7 | `dc_ok_7v5A` | 24 V/7.5 A Peltier supply healthy (DI0) |
| 8 | `fan_ok` | Peltier hot-side fans running/allowed |
| 9 | `comms_timeout` | JAMES heartbeat stale → holding safe state |
| 10–15 | reserved | 0 |

---

## Safety / watchdog behaviour (built into the PLC, not JAMES)

1. **Comms watchdog:** if `heartbeat_master` (reg 25) doesn't change for *T* seconds (e.g. 10 s), the PLC sets `comms_timeout`, and either **holds the last setpoint** or **disables** (recommend: keep regulating to last SP but raise the flag — a Peltier off mid-flight may be worse than holding). Decide per use-case.
2. **Enable gate:** `enable = 0` (reg 21) → both PWM channels 0, regardless of PID.
3. **PT100 fault / over-temp:** force outputs off, set fault + status bits, require re-enable.
4. **DC-OK interlocks:** if either supply-OK input drops, disable Peltier drive.
5. **Clamp:** effort limited to ±`max_duty`; SP clamped to `borders`.

*(These make the current CODESYS `di0/di1` reads — presently ignored — actually do something.)*

---

## How JAMES consumes this (concrete JSON, once we hit the JuGit repo)

**Hardware record** (`devices.hardware.json`):
```json
{
  "_id": "GC_Sampler_PixtEnd",
  "ip": "192.168.1.XXX",           // after routing/move onto instrument LAN
  "protocol": "modbus_tcp",
  "portnr": 502,
  "slave_id": 0,
  "holding_address_space": [[0, 7], [20, 25]],
  "power": "ON"
}
```

**Read entity** — actual temperature (`devices.entities.json`):
```json
{
  "_id": "gc_peltier_actval",
  "name": "GC_Peltier_T",
  "functionalgroup": "GC_Sampler",
  "hardware": "GC_Sampler_PixtEnd",
  "unit": "degC",
  "conversion_factor": 0.1,
  "functioncode": 3,
  "registry_address": 0,
  "operation_mode": "read"
}
```

**Write entity** — setpoint (`write_devices.entities.json`):
```json
{
  "_id": "W_gc_peltier_SP",
  "name": "GC_Peltier_SP",
  "functionalgroup": "GC_Sampler",
  "hardware": "GC_Sampler_PixtEnd",
  "unit": "degC",
  "conversion_factor": 0.1,
  "functioncode": 6,
  "registry_address": 20,
  "operation_mode": "write",
  "borders": [-100, 600],
  "setpoint": true
}
```
*(Add more read entities for `status`/`effort`, and a write for `enable`, following the same pattern.)*

---

## CODESYS side (what this implies for the PLC)

- Under the **Ethernet** device, add a **Modbus TCP Server / Slave** and map a holding-register area covering **0–7** and **20–32** to PLC variables.
- The existing `wCmdMode` / `wCmdPower` become **derived from** the map: `SP_temp` (20) + `enable` (21) feed the new PID; `PV_temp` (0) etc. are written back.
- Keep the 30 ms `PiXtend_TASK` for the loop.
- Apply the **`byPWM0Ctrl0 := 89`** heat-channel fix (from the CODESYS review).

---

## Decisions needed to finalise this map

1. **Include PID tuning registers (30–32)?** Yes = tune live from JAMES; No = simpler, tune in CODESYS.
2. **`borders` for SP** — what real temperature range does the Peltier need? (default guess −10…60 °C.)
3. **Comms-timeout action** — hold last setpoint, or disable? (see §Safety 1.)
4. **Over-temp limit** — the safety cut-off temperature.
5. **Confirm 0-based addressing** is fine (it's our own device, so yes unless you have a reason to offset).
