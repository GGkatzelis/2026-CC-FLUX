# JAMES + GC-Sampler Integration - Full Picture

*Compiled 2026-07-16 after reading `james-main.zip` end-to-end (67 Python files, device model, protocol drivers, tests) plus the CODESYS PLCopen export and the GC-Sampler hardware docs. Purpose: understand how the whole system fits **before** drafting the Peltier PID.*

---

## 1. What JAMES is

**JAMES** = *Jülich Atmospheric Monitoring for Environmental Systems* - the overarching Python supervisor that reads/writes **every instrument on the Zeppelin** and logs to a time-series DB.

- **Language/stack:** Python ≥3.10; **Flask** web UI (`website/`); **InfluxDB** (time-series) + **Grafana** (dashboards) + **MongoDB** (device config) + optional MySQL/eLabFTW, all via **docker-compose**.
- **Entry point:** `james_manager.py` → `JamesManager`. It loads device definitions from Mongo, groups hardware **by IP:port**, and starts **one polling thread per IP:port** that loops `read() → InfluxDB.update()` forever.
- **Config model is data-driven (no code per instrument):** a device is three JSON records - **hardware** (connection), **entities** (the individual read channels), **write_devices/entities** (setpoints). Add an instrument by adding JSON, not Python.
- ⚠️ **This zip is deprecated.** README says the single source of truth is now **JuGit** `jugit.fz-juelich.de/fzj-iek-8/jamesurl` (moved so the Zeppelin doesn't need VPN). **Any code we write must target the JuGit repo, not this zip.**

### Architecture (how a value flows)
```
MongoDB (device JSON) ──> SingleDevices ──> Hardware objects (one per device)
                                              │  grouped by IP:port
   per IP:port thread ── loop() ── hardware.read() ──> Entities hold values
                                   hardware.get_data() ──> InfluxDB ──> Grafana
   Flask UI / API ── hardware.write(entity) ──> setpoint out to device
```

### Protocols supported (`server/protocols/`)
`modbus_tcp`, `modbus_rtu`, **`bronkhorst_rtu`** (Bronkhorst-specific), `tcp_device`(+stream, +picarro, +ozone), `serial`, `opc`, `ecs`, `udp`, cameras (FLIR/MicaSense/block-string), and a bespoke `nose_boom` parser. Selected by a `protocol` string in the hardware JSON → `dict_protocols` maps it to a class.

### The device data model (this is the key to integration)
- **Hardware** (`devices.hardware.json`, 26 devices today) - e.g. a **Wago 750 PLC** on `modbus_tcp`:
  ```json
  {"_id":"Wago 750 Part Two","ip":"192.168.1.90","protocol":"modbus_tcp","portnr":502,
   "slave_id":0,"coil_address_space":[[0,0],[4096,4098]],
   "holding_address_space":[[0,20],[257,257]],"power":"ON"}
  ```
- **Read entity** (`devices.entities.json`, 177 entities / 156 with Modbus addresses):
  ```json
  {"_id":"f_actval_QN9","name":"CEM_QN9","functioncode":3,"registry_address":41216,
   "unit":"ln/min","operation_mode":"read","schematicreference":"QN9"}
  ```
- **Write entity / setpoint** (`write_devices.entities.json`, 20 setpoints):
  ```json
  {"_id":"W_f_SP_QN1","functioncode":16,"registry_address":41240,"unit":"ln/min",
   "operation_mode":"write","borders":[0,25],"setpoint":true}
  ```
  → **`borders` = min/max clamp**, `setpoint:true` marks it writable from the UI. `Modbus.write()` supports FC5 (coil) and FC6 (single register); `ModbusRTU.write()` adds FC16 (multi-register, used by the Bronkhorst setpoints).

---

## 2. The critical finding: the GC-Sampler is **not in JAMES yet**

A full search of JAMES found **zero** references to *pixtend, GC-sampler, peltier, VICI, or CODESYS*. So:

- **The PixtEnd is not a declared JAMES device.** Nothing in JAMES currently talks to it.
- The **Bronkhorst MFCs already in JAMES are the VOCUS/CEM ones**, connected as **`bronkhorst_rtu`** (serial over a terminal server at `192.168.1.222:400x` / `.100:4004`) - **not** the FLEXI-FLOW's **Modbus-TCP** interface.
- JAMES's instrument LAN is **`192.168.1.x`**; the GC-Sampler PixtEnd is on **`192.168.0.133`** (its own isolated dev LAN today).

**→ Integrating the GC-Sampler means adding three JSON records (no new Python needed), and putting the PixtEnd on the Zeppelin's 192.168.1.x network (or routing to it).**

---

## 3. How the three GC-Sampler functions map onto JAMES

Recall the split: **CODESYS on the PixtEnd owns the Peltier PID**; **JAMES owns setpoints + MFC + valve**. The PixtEnd already runs a **Modbus-TCP slave** (`IoDrvModbusTCPServer`, port 502 confirmed open), which is *exactly* JAMES's `modbus_tcp` protocol.

| GC function | Owner | JAMES side | Notes |
|---|---|---|---|
| **Peltier temperature (PID)** | CODESYS (PixtEnd) | JAMES writes **setpoint** °C + reads **actual** °C via Modbus-TCP holding registers | JAMES is *supervisory*: it sends the target, the PLC closes the loop at 30 ms. This is the clean design. |
| **MFC flow** | JAMES directly | Bronkhorst FLEXI-FLOW FF-C10 as a **`modbus_tcp`** device (or `bronkhorst_rtu` if wired serial) | Reuse the existing Bronkhorst setpoint pattern (`borders`, FC16). |
| **Valve position (VICI)** | JAMES directly | `serial`/`modbus_rtu` write of position | Like the existing `Device Server SG-05` velocity/switch writes. |

### The integration contract JAMES needs from the PixtEnd (Modbus-TCP map)
This is the **one thing to define next**, because both sides depend on it. JAMES will treat the PixtEnd like the Wago: a `modbus_tcp` hardware record + read/write entities pointing at holding registers. So we must decide a **register map** on the PixtEnd, e.g.:

| Register (holding) | Dir | Meaning | JAMES entity |
|---|---|---|---|
| `40001` | R | Peltier **actual temperature** (°C ×10) | read entity, FC3 |
| `40002` | W | Peltier **setpoint** (°C ×10) | write entity, FC6/16, `borders:[Tmin,Tmax]` |
| `40003` | R | status/mode (0 off / 1 heat / 2 cool), fault bits | read entity |
| `40004` | W | enable / e-stop | write entity |

*(exact numbers TBD - the current CODESYS code uses `wCmdMode`/`wCmdPower`; those become the Modbus-exposed registers.)*

---

## 4. Consequences for the PID we are about to write

The JAMES review **changes the PID requirements** in three useful ways:

1. **The PID stays in CODESYS, supervised by JAMES.** JAMES is a ~seconds-scale Python poller writing to Influx - **not** a real-time loop. It must **not** run the PID. Correct division: JAMES writes a **temperature setpoint** (and enable); CODESYS runs the 30 ms PID. This is the standard, safe pattern.
2. **The PID must consume a setpoint from a Modbus register, not a hard-coded constant** - so JAMES/UI can change it. Today `PiXtend_TASK_PRG` takes `wCmdMode`/`wCmdPower` (manual power), with **no temperature read and no PID at all** (confirmed from the PLCopen export). We replace that inner manual-power path with: *read PT100 → PID(setpoint, actual) → signed effort → PWM0A/PWM0B*, while the **setpoint + enable come from Modbus holding registers**.
3. **Clamping/units convention should match JAMES.** JAMES uses integer registers with `conversion_factor` and `borders`. Easiest is **°C ×10 as INT** on the wire (JAMES `conversion_factor:0.1`), with the PLC clamping to the same `borders`.

Still-open hardware bug from the CODESYS review that must be fixed regardless: **`byPWM0Ctrl0 := 77` enables channel A only → HEAT produces no PWM. Use `89`** (A+B enabled).

---

## 5. Consolidated open questions (JAMES-aware)

1. **Register map** (§3) - agree the PixtEnd Modbus-TCP holding-register layout. *Blocks both the PID and the JAMES JSON.*
2. **Network** - will the PixtEnd move onto the Zeppelin `192.168.1.x` LAN, or does JAMES route to `192.168.0.x`? (Its IP goes into the JAMES hardware record.)
3. **Setpoint source of truth** - does JAMES own the temperature setpoint (recommended), or a local HMI/visualization on the PixtEnd?
4. **MFC wiring** - FLEXI-FLOW via **Modbus-TCP** (its native, matches §3) or serial `bronkhorst_rtu` like the others? Pick one so the JSON is right.
5. **Repo target** - we write CODESYS + JAMES-JSON against the **JuGit** repo, not this deprecated zip. Confirm access.
6. **PID targets** - setpoint range, tolerance, max heat/cool duty, PT100 fault behaviour, fan interlock - still undocumented.

---

## 6. Suggested sequence

1. **Define the PixtEnd Modbus register map** (§3) - the linchpin.
2. **Draft the CODESYS PID** in `PiXtend_TASK_PRG` (30 ms): PT100→°C, PID(SP,PV)→signed effort→PWM0A/0B with mutual-exclusion, anti-windup, PT100/fan/DC-OK interlocks, setpoint+enable from Modbus. Fix `byPWM0Ctrl0 := 89`.
3. **Add the GC-Sampler to JAMES** as JSON: 1 `modbus_tcp` hardware record + read entity (actual °C) + write entity (setpoint °C, `borders`), following the Wago/Bronkhorst examples - on the JuGit repo.
4. **Add MFC + valve** JSON similarly.
5. Wire Grafana panel for Peltier temp + setpoint.
