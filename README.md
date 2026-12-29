<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/asustor-logo-white.svg">
    <img src="assets/asustor-logo-dark.svg" alt="ASUSTOR" width="260">
  </picture>
</p>

<p align="center">
<b>English</b> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <a href="README.it.md">Italiano</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.pt.md">Português</a> · <a href="README.pt-BR.md">Português (Brasil)</a> · <a href="README.sv.md">Svenska</a> · <a href="README.da.md">Dansk</a> · <a href="README.nb.md">Norsk</a> · <a href="README.cs.md">Čeština</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.zh-Hans.md">简体中文</a>
</p>

# ASUSTOR NAS for Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
[![Tests](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml)
[![Validate](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml)
[![Version](https://img.shields.io/github/v/release/aubierr/ha-asustor)](https://github.com/aubierr/ha-asustor/releases)
[![License](https://img.shields.io/github/license/aubierr/ha-asustor)](LICENSE)

Custom integration to monitor an **ASUSTOR** NAS (ADM) from Home Assistant over **SNMP** (ADM has no documented public API). Everything stays local, no cloud.

[![Open the repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=aubierr&repository=ha-asustor&category=integration)

## Features

| Category | Sensors |
|---|---|
| System | CPU usage (overall and per core), memory (usage, total, available), swap, load (1/5/15 min), uptime, CPU model, ADM update status, time zone, time |
| Hardware | CPU and system temperature, fan speed |
| Volumes | Usage (%), free/used/total space, status, RAID level, file system |
| Disks | Temperature, S.M.A.R.T. health, status, size; model and type as attributes |
| Network | For `eth*` / `bond*`: bytes received/sent, **receive/transmit throughput (Mbit/s)**, link state, speed; NAS IPv4/IPv6 and MAC addresses |
| Disk I/O | Bytes read/written per disk, if the NAS exposes UCD-DISKIO |
| UPS | Status, battery charge, runtime, low-battery threshold, input voltage, sensitivity — only when a UPS is connected |
| Device | Model, ADM version, BIOS version, serial number |

### Devices

Entities are grouped by device in Home Assistant:

- **NAS**: system, CPU, memory, temperatures, fans, network (addresses) and the **ADM firmware update** entity
- **One device per disk** (`Disk0`, `Disk1`…): temperature, S.M.A.R.T. health, status, size
- **One device per volume** (`Volume 1`…): usage, space, status, RAID, file system
- **One device per network interface** (`eth0`, `eth1`, `bond0`…): cumulative traffic, link, speed
- **One UPS device**, if a UPS is connected

### Binary sensors

Handy for automations and notifications:

| Device | Sensor | On when… |
|---|---|---|
| Disk | **Problem** | S.M.A.R.T. health `Risky`/`Dangerous`/`Bad`, or status `Abnormal` |
| Volume | **Problem** | status `Degraded`, `Failed` or `Inactive` (an ongoing resync does not count) |
| Interface | **Connected** | the network link is up |
| UPS | **On battery**, **Low battery** | the UPS reports `OB` / `LB` |

Each child device is linked to the NAS ("via the NAS").

### ADM update

The `update` entity shows whether a new ADM version is available (as reported by the NAS over SNMP). Installing it is still done from ADM: the integration is read-only.

Some diagnostic sensors (MAC address, time zone, disk size, etc.) are disabled by default: enable them from the entity settings.

Volumes, disks and interfaces are discovered automatically.

<a name="requirements"></a>
## Requirements: enable SNMP on the NAS

The integration reads the NAS over SNMP, which is **off by default** on ADM. To enable it:

1. Open **ADM** in your browser and sign in with an administrator account.
2. Go to **Services** → **SNMP**.
3. Tick **Enable SNMP service**.
4. Choose how Home Assistant will authenticate (you can tick both):
   - **SNMP Service V1 / SNMP V2**: enter a **Community** (`public` by default; a custom value is better). This is the simplest option.
   - **SNMP Service V3**: enter a **User name** and a **Password** (at least 8 characters), then confirm the password. Safer, see [SNMP v2c or v3](#snmp-version).
5. Leave *SNMP trap level* and *Trap address* as they are: they send alerts to a monitoring server, not to Home Assistant.
6. Click **Apply**. ADM confirms once the service has started.

If ADM's **firewall** is enabled (*Settings* → *Security* → *Firewall*), allow **UDP port 161** from the IP address of Home Assistant.

> To limit exposure, prefer a custom community (or SNMP v3) and restrict access to the IP address of Home Assistant.

<a name="snmp-version"></a>
### SNMP v2c or v3

- **v2c**: a community (sent in clear text on the network). Simple, fine for a trusted local network.
- **v3**: a user name and a password, with authentication and encryption.

**With ADM**, which only asks for a **user name** and a **password**, just enter those two values in Home Assistant: the protocols are **detected automatically**. The integration tries the common combinations (SHA or MD5 authentication; AES, DES or no encryption) with that password and keeps the one your NAS accepts. Encryption reuses the password.

The *Advanced options* (collapsed by default) let you force the protocols (MD5, SHA, SHA-224/256/384/512; DES, 3DES, AES-128/192/256) or a separate privacy password, for another SNMP v3 agent.

If the v3 credentials are rejected later on, Home Assistant offers to enter them again (re-authentication). With v2c, a wrong community looks like a NAS that is switched off: re-authentication is not possible.

## Installation

### With HACS (recommended)

1. Click the button above, or: HACS → ⋮ → **Custom repositories** → add `https://github.com/aubierr/ha-asustor` with the **Integration** type.
2. Download **ASUSTOR NAS** and restart Home Assistant.

### Manual

Copy `custom_components/asustor` into the `config/custom_components/` folder of Home Assistant, then restart.

## Configuration

[![Set up the integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=asustor)

On the same network, Home Assistant normally **discovers the NAS by itself**: choose **Add** on the discovered device. An IP address that changes is then followed automatically, and the page of the device links to ADM. If another NAS answers at the configured address, an alert appears in **Settings → Repairs**.

Or: **Settings → Devices & services → Add integration → ASUSTOR NAS**, then fill in:

1. **Host** (the NAS IP, e.g. `192.168.10.18`), **port** (`161`) and **SNMP version**:
   - **v2c** → the **community** set in ADM (`public` by default);
   - **v3** → the **user name** and **password** set in ADM.

Data is refreshed every 60 seconds.

### Automatic clean-up

If a volume, interface or UPS disappears from the NAS (3 consecutive polls), its device is removed. An **empty** disk or volume table (failed read) never removes anything. You can also delete a device that no longer exists by hand, from its page.

A **disk** that disappears may have failed: its device is kept and an alert appears in **Settings → Repairs**, until the disk comes back or you delete its device.

## Options and reconfiguration

- **Options** (⚙ on the integration): refresh interval (10 s to 1 h, 60 s by default) and network interfaces to track. Saving reloads the integration.
- **Reconfigure** (⋮ → *Reconfigure*): change the IP address, port, SNMP version (v2c ↔ v3) or credentials without removing the integration.

## Diagnostics

On the device page: ⋮ → **Download diagnostics**. The file contains the data read and a dump of the ASUSTOR MIB; the IP address, community, serial number, MAC/IP addresses, time zone and ASUSTOR ID are redacted. Attach it to an issue to get another model supported.

## Languages

User interface and entity names are translated into: English, Français, Deutsch, Español, Italiano, Português (PT and BR), Nederlands, Polski, Русский, Українська, Türkçe, Čeština, Svenska, Dansk, Norsk bokmål, Suomi, Magyar, Română, 日本語, 한국어, 简体中文, 繁體中文, Tiếng Việt.

A translation to fix? The files are in `custom_components/asustor/translations/` (and this README in `README.<language>.md`): a pull request is all it takes.

## Compatibility

Tested on an **AS5202T** (ADM 5.1.4), with the MIB files provided by that NAS. ASUSTOR OIDs (`1.3.6.1.4.1.44738`) may vary between models: missing sensors are simply skipped. The UPS sensors follow the official MIB but could not be tested with a real UPS. To check a model:

```bash
snmpwalk -v2c -c public <nas-ip> 1.3.6.1.4.1.44738
```

The MIB file can be downloaded from ADM (Services → SNMP).

## Troubleshooting

- **Cannot connect**: check that SNMP is enabled in ADM (see [Requirements](#requirements)), the community or v3 user, and that UDP port 161 is reachable from Home Assistant (ADM firewall, VLAN).
- **"Invalid credentials" with v3**: check the user name and password set in ADM (at least 8 characters). Since the protocols are detected automatically, only wrong credentials cause this message.
- **Form texts are in English or outdated**: restart Home Assistant after the update, then reload the page (Ctrl+F5).
- **Missing sensor**: your model may not expose the matching OID (see Compatibility).
- **CPU usage differs from ADM**: the overall sensor is the average since the previous poll, while ADM shows a near-instant value. Compare it with the trend of ADM's graph.

## Contributing

Issues and pull requests are welcome, especially `snmpwalk` outputs (or the diagnostics file) from other models.

### Running the tests

The tests replay recorded SNMP responses from an AS5202T (`tests/fixtures/as5202t.json`, private data replaced): no NAS is needed.

```bash
pip install -r requirements_test.txt
pytest
```

They cover SNMP reads (v2c and v3), devices and entities, binary sensors, throughput, device clean-up, configuration flows (setup, reconfiguration, re-authentication, options), diagnostics and the consistency of the 23 translations. GitHub Actions runs them on every push, together with `hassfest` and HACS validation.

> Home Assistant does not run natively on Windows: use Linux, macOS or WSL to run the tests.

## License

Version 0.1.7 — released under the [MIT](LICENSE) license © 2026 Kévin Aubier.

> ASUSTOR and its logo are trademarks of their owner (ASUSTOR Inc.). This project is independent and is neither affiliated with nor endorsed by ASUSTOR; the logo is only used to identify compatible NAS devices.
