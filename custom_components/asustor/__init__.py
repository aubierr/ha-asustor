"""ASUSTOR NAS integration (SNMP v2c / v3)."""

from __future__ import annotations

import logging

from yarl import URL

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceEntry

from .const import CONF_ADM_PORT, CONF_ADM_SSL, DOMAIN
from .coordinator import AsustorCoordinator
from .device import (
    clear_entry_issues,
    clear_missing_disk_issue,
    is_child_identifier,
    present_identifiers,
    prune_stale_devices,
)
from .snmp import AsustorSnmp, build_auth, create_engine

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR, Platform.UPDATE]


@callback
def _use_serial_as_unique_id(hass: HomeAssistant, entry: ConfigEntry, serial: str | None) -> None:
    """Entries used to be identified by their address (up to 0.1.7), which can change."""
    if not serial or entry.unique_id not in (None, entry.data[CONF_HOST]):
        return
    if any(e.unique_id == serial for e in hass.config_entries.async_entries(DOMAIN)):
        _LOGGER.warning("%s is the same NAS as another ASUSTOR entry: one of them can be deleted", entry.title)
        return
    hass.config_entries.async_update_entry(entry, unique_id=serial)


def _adm_url(entry: ConfigEntry) -> str | None:
    """Address of ADM's web interface, once its port is known from an announcement."""
    if (port := entry.data.get(CONF_ADM_PORT)) is None:
        return None
    scheme = "https" if entry.data.get(CONF_ADM_SSL) else "http"
    return str(URL.build(scheme=scheme, host=entry.data[CONF_HOST].strip("[]"), port=port))


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    engine = await hass.async_add_executor_job(create_engine)  # preloads MIBs (blocking I/O)
    client = AsustorSnmp(engine, entry.data[CONF_HOST], entry.data[CONF_PORT], build_auth(entry.data))
    coordinator = AsustorCoordinator(hass, entry, client)
    try:
        await coordinator.async_config_entry_first_refresh()
    except BaseException:
        engine.close_dispatcher()  # don't leak the engine when setup fails (NAS offline, bad auth...)
        raise
    entry.runtime_data = coordinator
    entry.async_on_unload(engine.close_dispatcher)
    _use_serial_as_unique_id(hass, entry, coordinator.serial)

    # Create the NAS (parent) device first so disk/volume/interface/UPS devices can link to it.
    registry = dr.async_get(hass)
    parent = registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        manufacturer="ASUSTOR",
        model=coordinator.model,
        sw_version=coordinator.sw_version,
        hw_version=coordinator.hw_version,
        serial_number=coordinator.serial,
        configuration_url=_adm_url(entry),
    )

    @callback
    def _sync_device() -> None:
        """Refresh model / versions on the NAS device (e.g. after an ADM upgrade)."""
        changes = {
            "model": coordinator.model,
            "sw_version": coordinator.sw_version,
            "hw_version": coordinator.hw_version,
            "serial_number": coordinator.serial,
        }
        registry.async_update_device(parent.id, **{k: v for k, v in changes.items() if v is not None})

    entry.async_on_unload(coordinator.async_add_listener(_sync_device))

    # After a few absent polls: drop the devices of volumes / interfaces / UPS, report missing disks.
    missing: dict[str, int] = {}

    @callback
    def _prune() -> None:
        prune_stale_devices(hass, entry, coordinator.data, missing, coordinator.unread_groups)

    entry.async_on_unload(coordinator.async_add_listener(_prune))
    _prune()

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    clear_entry_issues(hass, entry)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: ConfigEntry, device_entry: DeviceEntry
) -> bool:
    """Allow deleting a child device from the UI only if the NAS no longer reports it."""
    coordinator: AsustorCoordinator | None = getattr(entry, "runtime_data", None)
    if coordinator is None:
        return False  # not set up: what the NAS still reports is unknown
    present = present_identifiers(entry, coordinator.data)
    for domain, ident in device_entry.identifiers:
        if domain == DOMAIN and (not is_child_identifier(entry, ident) or ident in present):
            return False
    for domain, ident in device_entry.identifiers:
        if domain == DOMAIN:
            clear_missing_disk_issue(hass, ident)
    return True
