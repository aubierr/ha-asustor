"""Data update coordinator for ASUSTOR NAS."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
import re
import time
from typing import Any

from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from . import const as c
from .const import PRUNE_AFTER_MISSES
from .device import find_device, wrong_nas_issue_id
from .snmp import AsustorSnmp, SnmpAuthError, SnmpError, to_int, to_str, to_text

_LOGGER = logging.getLogger(__name__)

_TEXT_OIDS = {
    "update_status": c.OID_AS_UPDATE,
    "timezone": c.OID_AS_TIMEZONE,
    "adm_uptime": c.OID_AS_UPTIME_TEXT,
    "system_time": c.OID_AS_TIME,
    "cpu_model": c.OID_AS_CPU_MODEL,
}

_CPU_RAW_OIDS = (
    c.OID_CPU_RAW_USER, c.OID_CPU_RAW_NICE, c.OID_CPU_RAW_SYSTEM, c.OID_CPU_RAW_IDLE, c.OID_CPU_RAW_WAIT,
)

# Tables read without _safe_walk: on a transient error their previous value is kept for a few polls.
_KEEP_ON_ERROR = {"volumes", "interfaces"}


class AsustorCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Polls the NAS over SNMP."""

    def __init__(self, hass: HomeAssistant, entry, client: AsustorSnmp) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=c.DOMAIN,
            update_interval=timedelta(
                seconds=entry.options.get(c.CONF_SCAN_INTERVAL, c.DEFAULT_SCAN_INTERVAL)
            ),
        )
        self.client = client
        # None = default rule (eth* always, bond* once seen up); else explicit interface names.
        self.interface_filter: list[str] | None = entry.options.get(c.CONF_INTERFACES)
        # previous byte counters, to derive throughput: {(interface, "rx" or "tx"): (time read, bytes)}
        self._prev_counters: dict[tuple[str, str], tuple[float, int]] = {}
        self._counters_read_at: dict[str, float] = {}  # when each direction was last read
        self._prev_cpu_ticks: dict[str, int] | None = None  # same, for the overall CPU usage
        self.model: str | None = None
        self.sw_version: str | None = None
        self.hw_version: str | None = None
        self.serial: str | None = None
        self._failures: dict[str, int] = {}  # consecutive polls where a table could not be read
        self.last_poll_duration: float | None = None  # seconds, for diagnostics

    @property
    def unread_groups(self) -> set[str]:
        """Groups whose last read failed: what they contain says nothing about the hardware present."""
        return {group for group, count in self._failures.items() if count}

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self._fetch()
        except UpdateFailed:
            raise
        except SnmpAuthError as err:
            raise ConfigEntryAuthFailed(f"SNMPv3 credentials rejected: {err}") from err
        except SnmpError as err:
            raise UpdateFailed(f"SNMP error: {err}") from err
        except Exception as err:  # noqa: BLE001
            raise UpdateFailed(f"Cannot reach NAS: {err}") from err

    def _check_identity(self, serial: str | None) -> None:
        """Refuse the readings of another NAS that now uses the configured address."""
        entry = self.config_entry
        expected = entry.unique_id
        if not serial or expected in (None, entry.data[CONF_HOST]):  # nothing to compare
            return
        issue_id = wrong_nas_issue_id(entry)
        if serial == expected:
            ir.async_delete_issue(self.hass, c.DOMAIN, issue_id)
            return
        ir.async_create_issue(
            self.hass,
            c.DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key="wrong_nas",
            translation_placeholders={"nas": entry.title, "host": entry.data[CONF_HOST]},
        )
        raise UpdateFailed("Another NAS answers at this address")

    async def async_list_interfaces(self) -> list[str]:
        """Physical-looking interface names offered in the options flow."""
        names = [to_str(v) for v in (await self._safe_walk(c.OID_IF_DESCR)).values()]
        skip = ("lo", "veth", "br-", "docker", "virbr", "tun", "tap", "sit", "ip6", "dummy")
        return [n for n in names if not n.startswith(skip)]

    async def _try_walk(self, oid: str) -> dict[str, Any] | None:
        """Walk a subtree; None if the request failed (the error is logged at debug level)."""
        try:
            return await self.client.walk(oid)
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("SNMP walk of %s failed: %s", oid, err)
            return None

    async def _safe_walk(self, oid: str) -> dict[str, Any]:
        """Walk a subtree; unsupported/empty subtrees (or errors) yield {}."""
        return await self._try_walk(oid) or {}

    async def _safe_walks(self, *oids: str) -> list[dict[str, Any]]:
        """Walk several independent subtrees concurrently (the client caps requests in flight)."""
        return list(await asyncio.gather(*(self._safe_walk(o) for o in oids)))

    @staticmethod
    def _columns(rows: dict[str, Any], table: str, oids: tuple[str, ...]) -> list[dict[str, Any]]:
        """Split a whole-table walk ({"col.idx": value}) into {idx: value} for each column OID."""
        by_col: dict[str, dict[str, Any]] = {}
        for key, val in rows.items():
            col, _, idx = key.partition(".")
            by_col.setdefault(col, {})[idx] = val
        return [by_col.get(oid[len(table) + 1 :], {}) for oid in oids]

    async def _safe_table(self, table: str, *oids: str) -> list[dict[str, Any]]:
        """Walk a small table in one go, returning the requested columns ({} when unreadable)."""
        return self._columns(await self._safe_walk(table), table, oids)

    async def _walk_table(self, group: str, table: str, *oids: str) -> list[dict[str, Any]] | None:
        """Walk a small table in one request; None means "keep the previous rows" after a failure.

        A failed read must not blank the entities or look like removed hardware, so the previous
        rows are kept for a couple of polls before the empty result is trusted.
        """
        rows = await self._try_walk(table)
        if rows is None:
            self._failures[group] = self._failures.get(group, 0) + 1
            if self._failures[group] < PRUNE_AFTER_MISSES and self.data and group in self.data:
                return None
            rows = {}
        else:
            self._failures[group] = 0
        return self._columns(rows, table, oids)

    async def _fetch(self) -> dict[str, Any]:
        started = time.monotonic()
        raw = await self.client.get(
            [
                *_CPU_RAW_OIDS,  # first, so that one PDU carries them all: they must be read together
                c.OID_SYS_UPTIME, c.OID_HR_SYSTEM_UPTIME, c.OID_CPU_IDLE,
                c.OID_LOAD_1, c.OID_LOAD_5, c.OID_LOAD_15,
                c.OID_MEM_TOTAL, c.OID_MEM_AVAIL, c.OID_MEM_BUFFER, c.OID_MEM_CACHED,
                c.OID_HR_MEM_AVAILABLE,
                c.OID_MEM_SWAP_TOTAL, c.OID_MEM_SWAP_AVAIL,
                c.OID_AS_MODEL, c.OID_AS_ADM_VERSION, c.OID_AS_SERIAL, c.OID_AS_BIOS,
                *_TEXT_OIDS.values(),
            ]
        )
        system: dict[str, Any] = {}
        text = lambda oid: to_text(raw[oid]) if oid in raw else None  # noqa: E731
        self._check_identity(text(c.OID_AS_SERIAL))  # before anything of this NAS is used
        self.model = text(c.OID_AS_MODEL)
        self.sw_version = text(c.OID_AS_ADM_VERSION)
        self.hw_version = text(c.OID_AS_BIOS)
        self.serial = text(c.OID_AS_SERIAL)
        for key, oid in _TEXT_OIDS.items():
            if txt := text(oid):
                system[key] = txt

        # The host uptime when available; sysUpTime restarts with the SNMP agent.
        uptime = to_int(raw.get(c.OID_HR_SYSTEM_UPTIME))
        if uptime is None:
            uptime = to_int(raw.get(c.OID_SYS_UPTIME))
        if uptime is not None:
            system["uptime"] = uptime // 100
        for key, oid in (("load_1", c.OID_LOAD_1), ("load_5", c.OID_LOAD_5), ("load_15", c.OID_LOAD_15)):
            if (v := to_int(raw.get(oid))) is not None:
                system[key] = v / 100
        total = to_int(raw.get(c.OID_MEM_TOTAL))
        # The kernel's own estimate when the agent has it. Adding up free + buffers + cached
        # overstates it: "cached" includes shared memory, which cannot be reclaimed.
        free = to_int(raw.get(c.OID_HR_MEM_AVAILABLE))
        if not free and (avail := to_int(raw.get(c.OID_MEM_AVAIL))) is not None:
            free = avail + (to_int(raw.get(c.OID_MEM_BUFFER)) or 0) + (to_int(raw.get(c.OID_MEM_CACHED)) or 0)
        if total and free is not None:
            system["memory_total"] = round(total / 1024 / 1024, 2)  # GiB
            system["memory_available"] = round(free / 1024 / 1024, 2)
            system["memory_usage"] = round(max(0, 100 * (total - free) / total), 1)
        swap_t = to_int(raw.get(c.OID_MEM_SWAP_TOTAL))
        swap_a = to_int(raw.get(c.OID_MEM_SWAP_AVAIL))
        if swap_t and swap_a is not None:
            system["swap_usage"] = round(max(0, 100 * (swap_t - swap_a) / swap_t), 1)

        # Independent groups are fetched concurrently; the client caps requests in flight.
        keys = ("cpus", "fans", "temps", "networks", "volumes", "interfaces", "disks", "diskio", "ups")
        results = await asyncio.gather(
            self._cpus(), self._fans(), self._temps(), self._networks(), self._volumes(),
            self._interfaces(), self._disks(), self._diskio(), self._ups(),
            return_exceptions=True,
        )
        data: dict[str, Any] = {}
        stale: set[str] = set()
        for key, res in zip(keys, results, strict=True):
            if isinstance(res, BaseException):
                # A transient SNMP error in one mandatory table must not blank every entity:
                # keep that group's previous value for a couple of polls, then report it as unknown
                # rather than showing old values forever. Auth errors and a first poll still fail.
                if (
                    key in _KEEP_ON_ERROR
                    and self.data
                    and key in self.data
                    and isinstance(res, SnmpError)
                    and not isinstance(res, SnmpAuthError)
                ):
                    self._failures[key] = self._failures.get(key, 0) + 1
                    if self._failures[key] < PRUNE_AFTER_MISSES:
                        _LOGGER.debug("Keeping previous %s data after SNMP error: %s", key, res)
                        data[key] = self.data[key]
                        stale.add(key)
                    else:
                        _LOGGER.debug("Dropping %s data after repeated SNMP errors: %s", key, res)
                        data[key] = {}
                    continue
                raise res
            if key in _KEEP_ON_ERROR:
                self._failures[key] = 0
            data[key] = res
        if "interfaces" not in stale:
            data["interfaces"] = self._with_rates(data["interfaces"])
        if (usage := self._cpu_usage(raw, data["cpus"])) is not None:
            system["cpu_usage"] = usage
        data["system"] = system
        self.last_poll_duration = round(time.monotonic() - started, 2)
        _LOGGER.debug("ASUSTOR poll took %.2f s", self.last_poll_duration)
        return data

    def _cpu_usage(self, raw: dict[str, Any], cpus: dict[str, dict[str, Any]]) -> float | None:
        """Overall CPU usage: the average since the previous poll, from the cumulative tick counters.

        The per-core values are near-instantaneous: a brief spike caught by a poll would be shown
        until the next one. They are only averaged when the agent has no tick counters.
        """
        ticks = {oid: v for oid in _CPU_RAW_OIDS if (v := to_int(raw.get(oid))) is not None}
        has_ticks = len(ticks) == len(_CPU_RAW_OIDS)
        if has_ticks:
            prev, self._prev_cpu_ticks = self._prev_cpu_ticks, ticks
            if prev is not None:
                deltas = {oid: ticks[oid] - prev[oid] for oid in _CPU_RAW_OIDS}
                total = sum(deltas.values())
                # a negative delta means a counter wrapped or the NAS rebooted: skip one sample
                if total > 0 and min(deltas.values()) >= 0:
                    # waiting for the disks is not CPU usage (an AS5202T's per-core values are closer without it)
                    unused = deltas[c.OID_CPU_RAW_IDLE] + deltas[c.OID_CPU_RAW_WAIT]
                    return round(100 * (total - unused) / total, 1)
        idle = to_int(raw.get(c.OID_CPU_IDLE))
        average = None if idle is None else max(0, 100 - idle)  # the agent's own one-minute average
        if has_ticks and average is not None:
            return average
        cores = [cpu["usage"] for cpu in cpus.values() if cpu["usage"] is not None]
        return round(sum(cores) / len(cores), 1) if cores else average

    async def _cpus(self) -> dict[str, dict[str, Any]]:
        walked = await self._safe_walk(c.OID_AS_CPU_USAGE)
        return {k: {"usage": to_int(v)} for k, v in walked.items()}

    async def _fans(self) -> dict[str, dict[str, Any]]:
        walked = await self._safe_walk(c.OID_AS_FAN_TABLE)
        return {k: {"speed": to_int(v)} for k, v in walked.items()}

    async def _temps(self) -> dict[str, dict[str, Any]]:
        cpu, sys_ = await self._safe_table(c.OID_AS_TEMP_TABLE, c.OID_AS_CPU_TEMP_TABLE, c.OID_AS_SYS_TEMP_TABLE)
        return {
            idx: {"cpu": to_int(cpu.get(idx)), "system": to_int(sys_.get(idx))}
            for idx in sorted(set(cpu) | set(sys_))
        }

    async def _networks(self) -> dict[str, dict[str, Any]]:
        names, mac, v4, v6, sent, recv = await self._safe_table(
            c.OID_AS_NET_TABLE, c.OID_AS_NET_NAME, c.OID_AS_NET_MAC, c.OID_AS_NET_IPV4, c.OID_AS_NET_IPV6,
            c.OID_AS_NET_SENT, c.OID_AS_NET_RECEIVED,
        )
        out: dict[str, dict[str, Any]] = {}
        for idx, n in names.items():
            out[idx] = {
                "name": to_text(n),
                "mac": to_text(mac[idx]) if idx in mac else None,
                "ipv4": (to_text(v4[idx]) or None) if idx in v4 else None,
                "ipv6": (to_text(v6[idx]) or None) if idx in v6 else None,
                "sent": to_int(sent.get(idx)),
                "received": to_int(recv.get(idx)),
            }
        return out

    async def _volumes(self) -> dict[str, dict[str, Any]]:
        cl = self.client
        (types, descr, units, size, used), (status, level, fs) = await asyncio.gather(
            asyncio.gather(*(cl.walk(o) for o in (
                c.OID_HR_STORAGE_TYPE, c.OID_HR_STORAGE_DESCR, c.OID_HR_STORAGE_UNITS,
                c.OID_HR_STORAGE_SIZE, c.OID_HR_STORAGE_USED,
            ))),
            self._safe_table(
                c.OID_AS_VOLUME_TABLE, c.OID_AS_VOLUME_STATUS, c.OID_AS_VOLUME_LEVEL, c.OID_AS_VOLUME_FS
            ),
        )
        out: dict[str, dict[str, Any]] = {}
        for idx, t in types.items():
            name = to_str(descr.get(idx, ""))
            m = re.fullmatch(r"/volume([1-9]\d*)", name)  # skip /volume0 (system) and subfolders
            if to_str(t) != c.HR_STORAGE_FIXED_DISK or not m:
                continue
            u, s, us = to_int(units.get(idx)), to_int(size.get(idx)), to_int(used.get(idx))
            if not (u and s):
                continue
            n = m.group(1)
            total_b, used_b = s * u, (us or 0) * u
            out[n] = {  # keyed by volume number: hrStorage indexes are not stable across reboots
                "name": f"Volume {n}",
                "status": to_text(status[n]) if n in status else None,
                "level": to_text(level[n]) if n in level else None,
                "filesystem": to_text(fs[n]) if n in fs else None,
                "total": round(total_b / 1e12, 3),
                "used": round(used_b / 1e12, 3),
                "free": round((total_b - used_b) / 1e12, 3),
                "usage": round(100 * used_b / total_b, 1),
            }
        return out

    async def _walk_counter(self, direction: str, oid: str) -> dict[str, Any]:
        """Walk byte counters and note when: throughput must not depend on how long the poll takes."""
        rows = await self.client.walk(oid)
        self._counters_read_at[direction] = time.monotonic()
        return rows

    async def _interfaces(self) -> dict[str, dict[str, Any]]:
        cl = self.client
        (descr, rx, tx), (oper, speed) = await asyncio.gather(
            asyncio.gather(
                cl.walk(c.OID_IF_DESCR),
                self._walk_counter("rx", c.OID_IF_HC_IN),
                self._walk_counter("tx", c.OID_IF_HC_OUT),
            ),
            self._safe_walks(c.OID_IF_OPER_STATUS, c.OID_IF_HIGH_SPEED),
        )
        out: dict[str, dict[str, Any]] = {}
        for idx, d in descr.items():
            name = to_str(d)
            status = to_int(oper.get(idx))  # None = not read: unknown, not "down"
            up = status == 1
            if self.interface_filter is not None:
                if name not in self.interface_filter:
                    continue
            elif not (name.startswith("eth") or (name.startswith("bond") and (up or self._has_device(name)))):
                continue
            out[name] = {  # keyed by interface name (stable)
                "name": name,
                "link": None if status is None else "up" if up else "down",
                "speed": to_int(speed.get(idx)),
                "rx": to_int(rx.get(idx)),
                "tx": to_int(tx.get(idx)),
            }
        return out

    def _has_device(self, interface: str) -> bool:
        """Whether this interface already has a device: a bond that goes down must stay tracked."""
        entry_id = self.config_entry.entry_id
        return find_device(self.hass, entry_id, f"{entry_id}_if_{interface}") is not None

    def _with_rates(self, rows: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
        """Add rx_rate / tx_rate (Mbit/s) from the counter delta since the previous poll."""
        previous, self._prev_counters = self._prev_counters, {}
        for name, row in rows.items():
            for direction in ("rx", "tx"):
                row[f"{direction}_rate"] = None
                if (count := row.get(direction)) is None:
                    continue
                read_at = self._counters_read_at[direction]
                self._prev_counters[name, direction] = (read_at, count)
                old_read_at, old_count = previous.get((name, direction), (read_at, count))
                # a negative delta means the counter wrapped or the NAS rebooted: skip one sample
                if read_at > old_read_at and count >= old_count:
                    row[f"{direction}_rate"] = round((count - old_count) * 8 / 1e6 / (read_at - old_read_at), 3)
        return rows

    async def _disks(self) -> dict[str, dict[str, Any]]:
        walked = await self._walk_table(
            "disks",
            c.OID_AS_DISK_TABLE,
            c.OID_AS_DISK_TEMP, c.OID_AS_DISK_HEALTH, c.OID_AS_DISK_SMART, c.OID_AS_DISK_MODEL,
            c.OID_AS_DISK_NAME, c.OID_AS_DISK_TYPE, c.OID_AS_DISK_SIZE,
        )
        if walked is None:
            return self.data["disks"]
        temps, health, smart, models, names, types, sizes = walked
        out: dict[str, dict[str, Any]] = {}
        for idx in sorted(set(temps) | set(health) | set(smart), key=lambda x: int(x) if x.isdigit() else 0):
            t = to_int(temps.get(idx))
            gb = to_int(sizes.get(idx))
            out[idx] = {
                "name": to_text(names[idx]) if idx in names else f"Disk {idx}",
                "temperature": t if t is not None and 0 < t < 100 else None,
                "health": to_text(health[idx]) if idx in health else None,  # S.M.A.R.T.
                "status": to_text(smart[idx]) if idx in smart else None,  # Good/Idle/Abnormal
                "size": round(gb / 1000, 3) if gb else None,  # TB
                "model": to_text(models[idx]) if idx in models else None,
                "type": to_text(types[idx]) if idx in types else None,
            }
        return out

    async def _diskio(self) -> dict[str, dict[str, Any]]:
        dev, rd, wr = await self._safe_walks(c.OID_DISKIO_DEVICE, c.OID_DISKIO_READ, c.OID_DISKIO_WRITE)
        out: dict[str, dict[str, Any]] = {}
        for idx, d in dev.items():
            name = to_text(d)
            if re.fullmatch(r"(sd[a-z]+|nvme\d+n\d+)", name):
                # Keyed by device name: diskIOIndex shifts when any block device is added or removed.
                # The index is only kept to migrate entities that were identified by it.
                out[name] = {"name": name, "index": idx, "read": to_int(rd.get(idx)), "write": to_int(wr.get(idx))}
        return out

    async def _ups(self) -> dict[str, dict[str, Any]]:
        walked = await self._walk_table(
            "ups", c.OID_AS_UPS, *(f"{c.OID_AS_UPS}.{col}" for col in c.UPS_COLUMNS.values())
        )
        if walked is None:
            return self.data["ups"]
        cols = dict(zip(c.UPS_COLUMNS, walked, strict=True))
        out: dict[str, dict[str, Any]] = {}
        for idx in cols["manufacturer"].keys() | cols["model"].keys() | cols["status"].keys():
            manu = to_text(cols["manufacturer"].get(idx, ""))
            model = to_text(cols["model"].get(idx, ""))
            if not (manu or model):  # phantom row: no UPS actually connected
                continue
            row: dict[str, Any] = {"name": " ".join(x for x in (manu, model) if x)}
            for key in ("status", "input_sensitivity", "vendor_id", "product_id"):
                if txt := to_text(cols[key].get(idx, "")):
                    row[key] = txt
            for key in ("battery_remaining", "battery_charge", "battery_low", "input_voltage"):
                if (v := to_int(cols[key].get(idx))) is not None:
                    row[key] = v
            out[idx] = row
        return out
