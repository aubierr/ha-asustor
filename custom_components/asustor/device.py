"""Device registry helpers: the NAS is the parent of disk/volume/interface/UPS devices."""

from __future__ import annotations

from collections.abc import Collection
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, issue_registry as ir
from homeassistant.helpers.device_registry import DeviceEntry, DeviceInfo

from .const import DOMAIN, PRUNE_AFTER_MISSES

if TYPE_CHECKING:  # the coordinator imports this module
    from .coordinator import AsustorCoordinator

# coordinator data group -> (device kind used in the identifier, display prefix)
_CHILD_GROUPS = {
    "disks": "disk",
    "volumes": "volume",
    "interfaces": "if",
    "ups": "ups",
}


def find_device(hass: HomeAssistant, entry_id: str, identifier: str) -> DeviceEntry | None:
    """Return the registered device with this identifier, if any."""
    registry = dr.async_get(hass)
    key = (DOMAIN, identifier)
    if hasattr(registry, "async_get_device_by_identifier"):  # HA >= 2026.x (async_get_device is deprecated)
        return registry.async_get_device_by_identifier(key, entry_id)
    return registry.async_get_device(identifiers={key})


def device_info(
    coordinator: AsustorCoordinator, entry: ConfigEntry, group: str, idx: str | None
) -> DeviceInfo:
    """Return the device a (group, idx) entity belongs to."""
    kind = _CHILD_GROUPS.get(group)
    if kind is None or idx is None:
        return DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="ASUSTOR",
            model=coordinator.model,
            sw_version=coordinator.sw_version,
            hw_version=coordinator.hw_version,
            serial_number=coordinator.serial,
        )

    row = coordinator.data[group].get(idx, {})
    # Collect every field first: mutating a DeviceInfo after creation is deprecated.
    info: dict[str, Any] = {
        "identifiers": {(DOMAIN, f"{entry.entry_id}_{kind}_{idx}")},
        "name": f"{entry.title} {row.get('name', f'{kind} {idx}')}",
    }
    # `via_device` (identifier tuple) is deprecated: link to the parent by registry id.
    parent = find_device(coordinator.hass, entry.entry_id, entry.entry_id)
    if parent is not None:
        info["via_device_id"] = parent.id
    if group == "disks":
        info["model"] = row.get("model")
    elif group == "volumes":
        info["manufacturer"] = "ASUSTOR"
        info["model"] = " ".join(x for x in (row.get("level"), row.get("filesystem")) if x) or None
    elif group == "interfaces":
        info["manufacturer"] = "ASUSTOR"
        info["model"] = "Network interface"
    elif group == "ups":
        info["model"] = row.get("name")
    return DeviceInfo(**info)


def present_identifiers(entry: ConfigEntry, data: dict) -> set[str]:
    """Identifier strings of every child device currently reported by the NAS."""
    return {
        f"{entry.entry_id}_{kind}_{idx}"
        for group, kind in _CHILD_GROUPS.items()
        for idx in data.get(group, {})
    }


def is_child_identifier(entry: ConfigEntry, ident: str) -> bool:
    return ident != entry.entry_id and ident.startswith(f"{entry.entry_id}_")


# A NAS always has at least one disk and one volume: an empty table means a failed
# read, not a removal, so those groups are never pruned from an empty result.
_NEVER_EMPTY_GROUPS = {"disk", "volume"}


def _missing_disk_issue_id(ident: str) -> str:
    return f"disk_missing_{ident}"


def clear_missing_disk_issue(hass: HomeAssistant, ident: str) -> None:
    """Drop the repair issue of this disk, if there is one."""
    ir.async_delete_issue(hass, DOMAIN, _missing_disk_issue_id(ident))


def wrong_nas_issue_id(entry: ConfigEntry) -> str:
    return f"wrong_nas_{entry.entry_id}"


def clear_entry_issues(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Drop every repair issue of a config entry."""
    ir.async_delete_issue(hass, DOMAIN, wrong_nas_issue_id(entry))
    prefix = _missing_disk_issue_id(f"{entry.entry_id}_")
    for domain, issue_id in list(ir.async_get(hass).issues):
        if domain == DOMAIN and issue_id.startswith(prefix):
            ir.async_delete_issue(hass, domain, issue_id)


def prune_stale_devices(
    hass: HomeAssistant,
    entry: ConfigEntry,
    data: dict,
    missing: dict[str, int],
    unread: Collection[str] = (),
) -> None:
    """Remove volume/interface/UPS devices that vanished for several polls in a row.

    A disk that vanishes may have failed: its device is kept and a repair issue is raised instead.
    Groups in ``unread`` could not be read, so nothing is concluded from their content.
    """
    present = present_identifiers(entry, data)
    registry = dr.async_get(hass)
    for dev in dr.async_entries_for_config_entry(registry, entry.entry_id):
        for domain, ident in dev.identifiers:
            if domain != DOMAIN or not is_child_identifier(entry, ident):
                continue
            if ident in present:
                missing.pop(ident, None)
                clear_missing_disk_issue(hass, ident)
                continue
            kind = ident[len(entry.entry_id) + 1 :].split("_", 1)[0]
            group = next((g for g, k in _CHILD_GROUPS.items() if k == kind), None)
            if group is None or group in unread or (kind in _NEVER_EMPTY_GROUPS and not data.get(group)):
                continue
            missing[ident] = missing.get(ident, 0) + 1
            if kind == "disk":
                if missing[ident] == PRUNE_AFTER_MISSES:
                    ir.async_create_issue(
                        hass,
                        DOMAIN,
                        _missing_disk_issue_id(ident),
                        is_fixable=False,
                        severity=ir.IssueSeverity.ERROR,
                        translation_key="disk_missing",
                        translation_placeholders={"disk": dev.name_by_user or dev.name or ident},
                    )
            elif missing[ident] >= PRUNE_AFTER_MISSES:
                registry.async_remove_device(dev.id)
                missing.pop(ident, None)
