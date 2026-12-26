# Changelog

All notable changes to the Nedap PowerRouter Home Assistant integration.

## [1.3.0] - 2026-12-26

Release for the time after the shutdown of the Nedap cloud on December 31, 2026. It was tested with recorded data and a simulated PowerRouter, not with a device. If a sensor shows implausible values, please open an issue with the debug log.

### Please note before updating

- **Battery energy was swapped:** "Batterie Geladen" showed the discharged energy and "Batterie Entladen" the charged energy. Both are correct now, and the update also swaps the recorded history and statistics once. There is nothing to do, **unless you had worked around this** by exchanging the two sensors in the Energy Dashboard or in templates: then change that back.
- **Three AC voltages are 10 times higher:** "Platform Netzspannung", "Wechselrichter Netzspannung" and "Lokale Spannung" showed about 23 V instead of 230 V. Adjust automations or templates that use them.
- **Measurements become unavailable** if the PowerRouter has not sent anything for 10 minutes. Before, for example, the solar power of the evening stayed in place all night. Energy counters keep their last value.
- **Home Assistant 2024.12 or later** is required.

### Fixed

- **Energy counters that go back:** Especially the counters behind Netzbezug and Netzeinspeisung can return to an older reading, on some devices after every night. Up to now the lower reading was accepted after three messages, which gave negative energy in the Energy Dashboard. Counters now continue from the last value. Zeros are always ignored, however long they last. This also works across restarts of Home Assistant. Statistics recorded in the past are not changed; they can be corrected under Developer Tools → Statistics.
- **Deprecated `via_device`:** The warning in Home Assistant 2026.8 and later is gone; without this change the integration would have stopped working correctly in 2027.8 (#10). The PowerRouter device is now created before its modules, so that they are connected from the start.
- The first message of a PowerRouter after a start is no longer lost.
- If the port is in use, Home Assistant shows the reason and tries again.
- Unexpected messages are confirmed instead of causing errors.
- A failing forward to the Nedap server is logged once instead of every minute.

### Added

- **Status sensors:** The status code of each module as a diagnostic sensor (#9). The codes are passed on unchanged, their meaning is not documented by Nedap.
- **Reconfigure:** The port and the forwarding can be changed without deleting the integration.
- Automated tests.

### Changed

- **Forwarding ends with December 31, 2026 (UTC)** by itself, and is no longer offered afterwards.
- README: operation after the cloud shutdown, entity IDs with serial number, port 80 with Home Assistant OS, FRITZ!Box DNS rebind protection, reverse proxy for all paths, missing options in the English part.

### Correction of the notes for 1.2.1

- The response of the server does not make every PowerRouter send at night. On the test device, breaks at night went on with exactly the response of the Nedap server.
- The test device did not set its clock from the `Date` header either. Check the clock on the display and set it there.

## [1.2.1] - 2026-07-02

### Fixed

- **Correct server response to the PowerRouter:** The integration now replies to POSTs exactly like the real `logging1.powerrouter.com` server – HTTP `201 Created` with the JSON body `{"next-log-level":2,"status":"ok"}` (previously `200 OK` with `{"status":"ok"}`). The PowerRouter evaluates this response: without the `next-log-level` directive it treats itself as "not connected", no longer syncs its clock, and drops to a reduced logging mode in which it sends no data while the converter is idle – for example overnight, when there is no PV yield. With the correct response the device logs around the clock again, shows "internet connection Ok" on its display, and sets its clock from the HTTP `Date` header. This affects both `/logs.json` and `/events.json` (the latter handled by the catch-all route).

### Notes

- Keep the clock of your Home Assistant host correct (NTP) – the PowerRouter takes its time from the `Date` header of the response.
- The response format was determined by comparing against the original Nedap server while it is still reachable.

## [1.2.0] - 2026-07-02

### Fixed

- **Spurious zero values in energy counters:** The PowerRouter occasionally sends a sporadic `0` for lifetime energy counters (e.g. `solar_energy_total`), which Home Assistant interpreted as a meter reset and corrupted the long-term statistics for the whole day. All `total_increasing` sensors (incl. Netzbezug/Netzeinspeisung) are now protected by a plausibility filter: values below the last accepted reading are discarded and logged as a warning. A genuine meter reset is accepted after 3 consecutive consistent readings below the old level.
- **Battery SOC scaling:** Divisor changed from /10 to /1 – `battery_soc` now shows 100 % instead of 10.0 (#3, thanks @WhatGravity). If your model now shows 10× too much, please report it – the scaling may be model-specific.

### Changed

- **`battery_soc_max` (param_6) reinterpreted:** The parameter is presumably the available energy down to the discharge floor, not a "Max SoC". The sensor is now called "Batterie Verfügbare Energie" (Wh, `device_class: energy_storage`, divisor /1). Entity ID/unique ID remain unchanged (from PR #5, thanks @WhatGravity).

### Added

- **New battery diagnostic sensors** (param_9–12, from PR #5, thanks @WhatGravity): Ladespannung (V), Ladestrom (A), Entladespannung (V), Entladestrom (A) – mostly static charge/discharge limits, shown under "Diagnose" on the device page.
- **README – FRITZ!Box Option B:** Redirect via the FRITZ!Box upstream DNS (Internet → Zugangsdaten → DNS-Server), incl. note on PowerRouter DNS caching (#2, thanks @WhatGravity).
- **README – Variante D:** DNS override and port forwarding without Pi-hole/AdGuard using a dedicated Raspberry Pi with dnsmasq + iptables, e.g. for QNAP setups without a port-80 reverse proxy (#6, thanks @Timsche2210).

## [1.1.1] - 2026-04-01

### Fixed

- **Platform & inverter frequency divisor:** Changed from /1000 to /100 – frequency sensors now correctly show ~50 Hz instead of ~5 Hz (affected `platform_frequency` and `dcac_frequency`).
- **Battery param_8 mapping:** Corrected from "Batterie Zyklen" (battery cycles) to "Batterie Modultemperatur" (battery module temperature, °C, divisor /10). Confirmed by community testing on PR50SB-SU/S240.

### Notes

- `battery_soc_max` (param_6) may not be available on all PowerRouter models (e.g. PR50SB-SU/S240). The sensor will simply show "Unknown" if the parameter is not present in the data.
- If you previously relied on `sensor.*_battery_cycles`, this entity will be replaced by `sensor.*_battery_module_temperature` after updating. You may need to update any automations or dashboard cards referencing the old entity.

## [1.1.0] - 2026-03

### Added

- **Multi-device support:** Multiple PowerRouters on the same network are automatically discovered by serial number and created as separate devices with individual sensors.
- Dynamic sensor creation via discovery callbacks.
- Per-device callback architecture in the HTTP server.

## [1.0.0] - 2026-02

### Initial release

- Local HTTP receiver for Nedap PowerRouter data (DNS redirect approach).
- Full sensor set: Platform, DC-AC inverter, Grid (3-phase), Solar (2 inputs), Battery.
- Energy Dashboard compatibility (grid import/export, solar, battery).
- Optional data forwarding to the real Nedap server.
- HACS compatible.
