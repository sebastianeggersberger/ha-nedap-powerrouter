## Nedap PowerRouter Integration

Receive real-time data from your Nedap PowerRouter directly in Home Assistant – fully local, no cloud required.

**Nedap discontinues the mypowerrouter.com cloud platform as of December 31, 2026.** This integration provides a local alternative.

### Features

- Receives PowerRouter data via local HTTP (DNS redirect)
- **Multi-device support**: Multiple PowerRouters automatically discovered by serial number
- Full Energy Dashboard compatibility (grid import/export, solar, battery)
- Energy counters that stay correct when the PowerRouter reports zeros or goes back to an older reading
- Status code of each module
- Optional forwarding to the real Nedap server until its shutdown
- 50+ sensors per PowerRouter across all modules

### How it works

The PowerRouter sends data every minute to `logging1.powerrouter.com`. By redirecting DNS to your Home Assistant host, this integration intercepts the data locally.

See the [README](https://github.com/sebastianeggersberger/ha-nedap-powerrouter) for full setup instructions.

### Tested with

- Nedap PowerRouter PR50SBi-BS (firmware 8.0.10), versions before 1.3.0
- Version 1.3.0: recorded data and a simulated PowerRouter on Home Assistant 2024.12, 2026.10 and 2026.12
