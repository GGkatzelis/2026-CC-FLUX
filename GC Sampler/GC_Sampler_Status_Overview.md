# GC Sampler - Status Overview

*Compiled 2026-07-15 from the release scheme, component list, datasheets and a live check of the PixtEnd connection. Scope note: **CODESYS controls the PID (Peltier temperature) only**; the valve, MFC, pump and sampler sequencing are handled by the separate **JAMES** software.*

---

## 1. Live setup check (verified today)

| Check | Result |
|---|---|
| Laptop NIC dedicated to the PLC | **`Pixtend local LAN`** - Up, 100 Mbps |
| Laptop IP | **192.168.0.5 / 24**, `PrefixOrigin = Manual` (true static) ✅ |
| PixtEnd IP | **192.168.0.133** (MAC `E4:5F:01:BD:A1:79` - Raspberry Pi OUI) ✅ |
| Ping | **3 / 3 replies**, 1-9 ms ✅ |
| CODESYS runtime/gateway port **11740** | **OPEN** ✅ |
| SSH port 22 | OPEN |
| Modbus-TCP port 502 (on the Pi) | OPEN |
| CODESYS on laptop | **3.5.21.50** installed (`C:\Program Files (x86)\CODESYS 3.5.21.50`), process running |
| CODESYS `GatewayService` | running ✅ |
| Project lock (`Zeppelin_GC_Sampler.~u`) | open by **g.gkatzelis** on **IEK8323** (PID 33308) |

**Verdict: the PixtEnd link is correct and healthy.** Static IP on a dedicated adapter, PLC reachable, CODESYS runtime listening, gateway service up. Nothing to fix in the connection.

**Observations worth noting**
- A full sweep of `192.168.0.0/24` found **only two devices**: the laptop (.5) and the PixtEnd (.133). The **Bronkhorst MFC is not currently on the network** (expected if unpowered / not yet wired via the TSW114 switch). Not blocking - it is JAMES scope.
- Wi-Fi (172.21.89.180, DHCP, corporate) is separate from the PLC LAN - a clean split, no routing conflict.
- Two byte-identical project files exist (see §5) - a version-confusion risk.

---

## 2. Control split

| Function | Controller | Interface |
|---|---|---|
| **Peltier temperature (PID)** | **CODESYS on PixtEnd** ← *this is what we finalize first* | PWM → BTS7960 → Peltier; PT100 → transmitter → analog in |
| Valve (VICI actuator) | JAMES | RS-485 / RS-232 |
| MFC (Bronkhorst FLEXI-FLOW) | JAMES | Modbus-TCP |
| Pump (BOXER), sampler timing | JAMES | 24 V DC / relay |

---

## 3. The PID chain (CODESYS scope)

**Measurement**
`tc-direkt PT100 514-103` (3 mm × 100 mm, −50…+250 °C, 4-wire)
→ `PHOENIX CONTACT MINI MCR-SL-PT100-UI-NC` (2864273) transmitter, 24 V DC
→ **PixtEnd analog input AI0** (AI1 spare)

**Actuation**
**PixtEnd PWM0A / PWM0B** → `BTS7960` H-bridge (5.5–27 V, 43 A) → **Peltier `SAAX-115-24-22`** (24 V DC, ~7 A, ~168 W)
BTS7960 signals per the scheme: `5VDC, GND, (44)PWM, (42)LPWM, (40)RPWM, R_EN, L_EN`

**Direction logic (from scheme V2.4)**

| Action | PWM0A (RPWM) | PWM0B (LPWM) | Result |
|---|---|---|---|
| **Cool** | PWM signal | 0 V (LOW) | Peltier cools |
| **Heat** | 0 V (LOW) | PWM signal | Peltier heats |

→ The PID must output a **signed** effort and map it onto this two-channel scheme, never driving both channels high simultaneously.

**Thermal support**: 2 × `PAPST 8414 NL` fans (24 V DC) on the Peltier hot side, fused 250 mA / 2.5 AT.

**Power**: Peltier has its **own** supply - `Weidmüller PRO MAX 180W 24V 7.5A` (fuse 7 AT); everything else on `PRO MAX 240W 24V 10A`. Total system ≈ 575 W, ~2.5 A @ 230 VAC.

---

## 4. Hardware inventory (relevant extract)

| Component | Model | Notes |
|---|---|---|
| PLC | **PiXtend V2-S** + Raspberry Pi 4 B | 24 V; IO used: AI0/AI1, AO0/AO1, DO0-DO3, DI0/DI1, RELAY0, PWM0A/0B (+PWM1A/1B spare) |
| Peltier | SAAX-115-24-22 | 24 V, ~7 A |
| H-bridge | BTS7960 (43 A PWM) | Peltier driver |
| Temp transmitter | PHOENIX MINI MCR-SL-PT100-UI-NC | PT100 → U/I |
| Temp sensor | tc-direkt PT100 514-103 | 4-wire |
| MFC *(JAMES)* | Bronkhorst FLEXI-FLOW Compact **FF-C10** | Modbus-TCP |
| Valve *(JAMES)* | **EUTFXP-CST16MWRSLF** (VICI universal actuator) | RS-485/232 |
| Pump *(JAMES)* | BOXER 3KQ 3114.252 | 24 V |
| UPS | JOY-IT StromPi 3 + Akkupack | powers the Pi (6-61 V in) |
| Switch | Teltonika TSW114 | 4-port |
| Sampler | Markes **MTS-32** manifold (32 sorbent-tube fittings) | legacy timer today |

---

## 5. Files & where things live

| What | Path |
|---|---|
| **CODESYS project (to edit)** | `…/02_1_GC-sampler/software_pixtend/**Zeppelin_GC_Sampler.project**` |
| Duplicate | `…/software_pixtend/Zeppelin_GC_Sampler - LARS_version.project` - **byte-identical** (435 104 B, same timestamp) |
| Scheme (V2.4, 20.03.2025) | `GC Sampler/Documentation/2025_03_20_GC-Sampler_V2_4.pdf` |
| Component list | `…/02_1_GC-sampler/documents/2024_Bauteilliste_GC-sampler.xlsx` (v2.1, *in progress*) |
| Datasheets | `…/02_1_GC-sampler/datasheets/…` (PiXtend, Peltier, BTS7960, PHOENIX, Bronkhorst, VICI, StromPi3) |
| Autosampler guide | `…/documents/Autosampler feedback and guide.docx` |

---

## 6. Status & open questions

**Ready**
- Physical/electrical design frozen at **scheme V2.4 "Finale Version"**; PID signal chain fully specified end-to-end.
- PLC link verified working (see §1) - development can proceed immediately.

**Open / to clarify before finalising the PID**
1. **PR-59 vs CODESYS PID.** The datasheets folder contains a **Laird PR-59 TEC controller** (`PR-59-datasheet.pdf`, `LTS-PR-59-Serial-Command-Interface-Manual.pdf`, `pr59.PNG`) - a *dedicated* Peltier PID controller with serial interface. It is **not** in the component list, and scheme V2.4 shows the BTS7960 + PixtEnd-PWM route. Confirm the PR-59 is abandoned (else the PID moves off CODESYS entirely).
2. **PID setpoint & tuning targets** - target temperature, allowed overshoot, settling time, and sampling period are not documented anywhere found.
3. **Duplicate project files** - which is authoritative, `Zeppelin_GC_Sampler.project` or `- LARS_version`? They are byte-identical today, so they will silently diverge.
4. **Interlocks/safety** - no documented behaviour for PT100 break/short (transmitter NAMUR "NC" suggests a defined fault state), Peltier over-temp, or fan failure. `DC_OK_10A` / `DC_OK_7,5A` supply-OK signals are wired to **DI0/DI1** - confirm they are evaluated in code.
5. **PWM1A/1B** - scheme shows a second PWM pair; component list has only **one** Peltier and **one** BTS7960. Confirm spare vs. second channel.
6. **Handover to JAMES** - define the interface (who owns the setpoint, how status/faults are exchanged).

**Cannot be answered from files alone**
> The `.project` file is a **proprietary, encrypted CODESYS container** (no readable or deflate-compressed streams). The PLC logic therefore **cannot be reviewed statically** - I can only inspect it with the project open in CODESYS, or from an export (`.export` / PLCopen XML / library), or a screenshot of the POU tree.

---

## 7. Suggested next steps

1. Answer open question **#1** (PR-59 vs CODESYS) - it decides the whole PID architecture.
2. Export the current POU tree / PID code from CODESYS (**Project → Export PLCopen XML**) so the logic can be reviewed and version-controlled in git.
3. Resolve the duplicate project file; keep one authoritative copy.
4. Define setpoint + tuning targets and the fault behaviour (#2, #4).
5. Implement/verify the signed-PID → PWM0A/PWM0B mapping with a hard mutual-exclusion guard.
