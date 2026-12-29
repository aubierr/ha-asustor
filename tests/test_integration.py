"""Setup, coordinator data, devices, entities, binary sensors, update entity, pruning."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.asustor.binary_sensor import (
    disk_problem,
    link_up,
    ups_low_battery,
    ups_on_battery,
    volume_problem,
)
from custom_components.asustor.const import (
    DOMAIN,
    OID_AS_ADM_VERSION,
    OID_AS_SERIAL,
    OID_AS_CPU_USAGE,
    OID_DISKIO_DEVICE,
    OID_DISKIO_READ,
    OID_DISKIO_WRITE,
    OID_HR_MEM_AVAILABLE,
    OID_HR_SYSTEM_UPTIME,
    OID_HR_STORAGE_SIZE,
    OID_IF_HC_IN,
    OID_IF_OPER_STATUS,
    OID_SYS_UPTIME,
)
from custom_components.asustor.coordinator import _CPU_RAW_OIDS
from custom_components.asustor.device import prune_stale_devices
from custom_components.asustor.snmp import MAX_OIDS_PER_GET, SnmpError
from custom_components.asustor.update import update_available

from .conftest import V2C_DATA, V3_DATA

DISK_TABLE = "1.3.6.1.4.1.44738.4.1.1"
DISK_HEALTH = "1.3.6.1.4.1.44738.4.1.1.6"
VOLUME_STATUS = "1.3.6.1.4.1.44738.5.1.1.4"
IF_HC_IN = "1.3.6.1.2.1.31.1.1.1.6"
UPS = "1.3.6.1.4.1.44738.6.1.1"


def _entities(hass, entry):
    return {e.unique_id.split("_", 1)[1]: e for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)}


def _state(hass, ents, uid):
    return hass.states.get(ents[uid].entity_id)


async def test_setup_and_unload(hass, make_entry):
    entry = await make_entry()
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_coordinator_data_matches_the_recorded_nas(hass, make_entry):
    data = (await make_entry()).runtime_data.data
    assert data["system"]["cpu_usage"] == 3  # both cores at 3 %
    assert data["system"]["memory_available"] == pytest.approx(6.2, abs=0.01)
    assert data["system"]["memory_usage"] == pytest.approx(17.8, abs=0.1)
    assert data["system"]["memory_total"] == pytest.approx(7.54, abs=0.01)
    assert data["temps"]["1"] == {"cpu": 45, "system": 38}
    assert data["fans"]["1"]["speed"] == 1123
    assert set(data["cpus"]) == {"0", "1"}
    assert data["volumes"]["1"]["level"] == "raid1" and data["volumes"]["1"]["usage"] == pytest.approx(50.4, abs=0.1)
    assert data["disks"]["1"]["temperature"] == 38 and data["disks"]["1"]["health"] == "Healthy"
    assert data["disks"]["2"]["model"] == "ST4000VN006-3CW104"
    assert {i["name"] for i in data["interfaces"].values()} == {"eth0", "eth1", "bond0"}
    assert data["ups"] == {}  # the recorded NAS has no UPS; the phantom row must be ignored
    assert data["networks"]["1"]["ipv4"] == "192.0.2.18"


def _set_cpu_ticks(fake_snmp, user, nice, system, idle, wait):
    for oid, value in zip(_CPU_RAW_OIDS, (user, nice, system, idle, wait), strict=True):
        fake_snmp.set_get(oid, "u", value)


async def test_cpu_usage_is_the_average_since_the_previous_poll(hass, make_entry, fake_snmp):
    _set_cpu_ticks(fake_snmp, 1000, 10, 500, 90000, 100)
    fake_snmp.set_walk(OID_AS_CPU_USAGE, "0", "i", 60)  # a spike must not show in the overall usage
    coordinator = (await make_entry()).runtime_data
    assert coordinator.data["system"]["cpu_usage"] == 6  # no previous poll yet: 94 % idle

    _set_cpu_ticks(fake_snmp, 1060, 15, 530, 90875, 130)  # 95 busy ticks out of 1000, 30 waiting for I/O
    await coordinator.async_refresh()
    assert coordinator.data["system"]["cpu_usage"] == 9.5
    assert coordinator.data["cpus"]["0"]["usage"] == 60

    await coordinator.async_refresh()  # the agent has not updated its counters
    assert coordinator.data["system"]["cpu_usage"] == 6


async def test_cpu_usage_skips_one_sample_when_the_counters_restart(hass, make_entry, fake_snmp):
    _set_cpu_ticks(fake_snmp, 1000, 10, 500, 90000, 100)
    coordinator = (await make_entry()).runtime_data
    _set_cpu_ticks(fake_snmp, 100, 0, 50, 2000, 10)
    await coordinator.async_refresh()
    assert coordinator.data["system"]["cpu_usage"] == 6
    _set_cpu_ticks(fake_snmp, 150, 0, 100, 2900, 10)
    await coordinator.async_refresh()
    assert coordinator.data["system"]["cpu_usage"] == 10


async def test_cpu_ticks_are_requested_in_a_single_pdu(hass, make_entry, fake_snmp):
    requested = []
    original = fake_snmp.get

    async def spy(oids):
        requested.append(oids)
        return await original(oids)

    fake_snmp.get = spy
    await make_entry()
    assert any(set(_CPU_RAW_OIDS) <= set(oids[:MAX_OIDS_PER_GET]) for oids in requested)


async def test_cpu_usage_without_tick_counters_is_the_average_of_the_cores(hass, make_entry, fake_snmp):
    fake_snmp.set_walk(OID_AS_CPU_USAGE, "0", "i", 8)
    fake_snmp.set_walk(OID_AS_CPU_USAGE, "1", "i", 13)
    data = (await make_entry()).runtime_data.data
    assert data["system"]["cpu_usage"] == 10.5


async def test_cpu_and_memory_fall_back_to_the_ucd_values(hass, make_entry, fake_snmp):
    del fake_snmp.walks[OID_AS_CPU_USAGE]
    del fake_snmp.gets[OID_HR_MEM_AVAILABLE]
    system = (await make_entry()).runtime_data.data["system"]
    assert system["cpu_usage"] == 6  # 94 % idle in the recording
    assert system["memory_usage"] == pytest.approx(9.5, abs=0.1)  # free + buffers + cached


async def test_devices_are_grouped_and_linked_to_the_nas(hass, make_entry):
    entry = await make_entry()
    reg = dr.async_get(hass)
    devices = {d.name: d for d in dr.async_entries_for_config_entry(reg, entry.entry_id)}
    assert set(devices) == {"NAS-ASUSTOR", "NAS-ASUSTOR Disk0", "NAS-ASUSTOR Disk1", "NAS-ASUSTOR Volume 1",
                            "NAS-ASUSTOR eth0", "NAS-ASUSTOR eth1", "NAS-ASUSTOR bond0"}
    nas = devices["NAS-ASUSTOR"]
    assert nas.model == "AS5202T" and nas.manufacturer == "ASUSTOR" and nas.sw_version == "5.1.4.RM62"
    for name, dev in devices.items():
        if name != "NAS-ASUSTOR":
            assert dev.via_device_id == nas.id, name
    assert devices["NAS-ASUSTOR Disk0"].model == "ST4000VN006-3CW104"


async def test_entity_names_use_placeholders(hass, make_entry):
    ents = _entities(hass, await make_entry())
    names = {uid: _state(hass, ents, uid).attributes["friendly_name"] for uid in
             ("cpu0", "net1_ipv4", "vol1_usage", "disk1_temp", "ifeth0_rx_rate", "fan1", "temp1_cpu")}
    assert names == {
        "cpu0": "NAS-ASUSTOR CPU core 0 usage",
        "net1_ipv4": "NAS-ASUSTOR LAN 1+2 IPv4 address",
        "vol1_usage": "NAS-ASUSTOR Volume 1 Usage",
        "disk1_temp": "NAS-ASUSTOR Disk0 Temperature",
        "ifeth0_rx_rate": "NAS-ASUSTOR eth0 Receive rate",
        "fan1": "NAS-ASUSTOR Fan speed",
        "temp1_cpu": "NAS-ASUSTOR CPU temperature",
    }


async def test_healthy_nas_has_no_problems_and_update_is_off(hass, make_entry):
    entry = await make_entry()
    ents = _entities(hass, entry)
    for uid in ("disk1_problem", "disk2_problem", "vol1_problem"):
        assert _state(hass, ents, uid).state == "off", uid
    assert _state(hass, ents, "ifeth0_connected").state == "on"
    upd = hass.states.get(next(e.entity_id for e in ents.values() if e.domain == "update"))
    assert upd.state == "off" and upd.attributes["installed_version"] == "5.1.4.RM62"


async def test_faults_turn_binary_sensors_on(hass, make_entry, fake_snmp):
    entry = await make_entry()
    ents = _entities(hass, entry)
    fake_snmp.set_walk(DISK_HEALTH, "2", "s", "Bad")
    fake_snmp.set_walk(VOLUME_STATUS, "1", "s", "degraded")
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, ents, "disk1_problem").state == "off"
    assert _state(hass, ents, "disk2_problem").state == "on"
    assert _state(hass, ents, "vol1_problem").state == "on"
    assert _state(hass, ents, "vol1_problem").attributes["status"] == "degraded"


async def test_update_entity_reports_available(hass, make_entry, fake_snmp):
    entry = await make_entry()
    fake_snmp.set_get("1.3.6.1.4.1.44738.1.7.0", "s", "Available")
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    eid = next(e.entity_id for e in _entities(hass, entry).values() if e.domain == "update")
    assert hass.states.get(eid).state == "on"


async def test_throughput_is_computed_from_counter_deltas(hass, make_entry, fake_snmp):
    entry = await make_entry()
    ents = _entities(hass, entry)
    assert _state(hass, ents, "ifeth0_rx_rate").state == "unknown"  # needs two polls
    assert entry.runtime_data.data["interfaces"]["eth0"]["rx_rate"] is None
    # 2 index of eth0 in the recording is "2": add exactly 125 MB -> 1000 Mbit over the interval
    fake_snmp.add_counter(IF_HC_IN, "2", 125_000_000)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    rate = float(_state(hass, ents, "ifeth0_rx_rate").state)
    assert rate > 0
    assert _state(hass, ents, "ifeth0_rx_rate").attributes["unit_of_measurement"] == "Mbit/s"


async def test_throughput_uses_the_time_the_counters_were_read(hass, make_entry, fake_snmp):
    """A poll that drags on after reading the counters must not lower the throughput."""
    entry = await make_entry()
    clock = [1000.0]
    real_walk = fake_snmp.walk
    delay = 0

    async def slow(base):
        if base == "1.3.6.1.2.1.31.1.1.1.15":  # link speed: read after the counters
            await asyncio.sleep(0.01)
            clock[0] += delay
        return await real_walk(base)

    fake_snmp.walk = slow
    with patch("custom_components.asustor.coordinator.time", SimpleNamespace(monotonic=lambda: clock[0])):
        await entry.runtime_data.async_refresh()
        clock[0] += 60
        delay = 30
        fake_snmp.add_counter(IF_HC_IN, "2", 750_000_000)  # 6000 Mbit in 60 s
        await entry.runtime_data.async_refresh()
    assert entry.runtime_data.data["interfaces"]["eth0"]["rx_rate"] == 100


async def test_counter_reset_skips_one_sample(hass, make_entry, fake_snmp):
    entry = await make_entry()
    await entry.runtime_data.async_refresh()
    fake_snmp.set_walk(IF_HC_IN, "2", "c", 1)  # counter went backwards (NAS rebooted / wrapped)
    await entry.runtime_data.async_refresh()
    assert entry.runtime_data.data["interfaces"]["eth0"]["rx_rate"] is None


async def test_small_asustor_tables_are_read_with_one_walk_each(hass, make_entry, fake_snmp):
    await make_entry()
    walked = fake_snmp.walked
    for table in (DISK_TABLE, UPS, "1.3.6.1.4.1.44738.3.1.1", "1.3.6.1.4.1.44738.5.1.1", "1.3.6.1.4.1.44738.2.5.1"):
        assert walked.count(table) == 1, table
    assert not any(w.startswith(DISK_TABLE + ".") or w.startswith(UPS + ".") for w in walked)
    assert len(walked) <= 20  # was 43 walks per poll before small tables were read whole


async def test_options_limit_interfaces_and_interval(hass, make_entry):
    entry = await make_entry(options={"scan_interval": 30, "interfaces": ["eth1"]})
    assert entry.runtime_data.update_interval.total_seconds() == 30
    assert {i["name"] for i in entry.runtime_data.data["interfaces"].values()} == {"eth1"}


async def test_transient_error_in_volume_table_keeps_previous_data(hass, make_entry, fake_snmp):
    entry = await make_entry()
    before = entry.runtime_data.data["volumes"]
    assert before
    real_walk = fake_snmp.walk

    async def flaky(base):
        if base == OID_HR_STORAGE_SIZE:
            raise SnmpError("timeout")
        return await real_walk(base)

    fake_snmp.walk = flaky
    await entry.runtime_data.async_refresh()
    assert entry.runtime_data.last_update_success
    assert entry.runtime_data.data["volumes"] == before


async def test_transient_error_in_interface_table_keeps_previous_data(hass, make_entry, fake_snmp):
    entry = await make_entry()
    before = entry.runtime_data.data["interfaces"]
    real_walk = fake_snmp.walk

    async def flaky(base):
        if base == OID_IF_HC_IN:
            raise SnmpError("timeout")
        return await real_walk(base)

    fake_snmp.walk = flaky
    await entry.runtime_data.async_refresh()
    assert entry.runtime_data.last_update_success
    assert entry.runtime_data.data["interfaces"] == before


async def test_a_bond_that_goes_down_is_reported_disconnected(hass, make_entry, fake_snmp):
    entry = await make_entry()
    ents = _entities(hass, entry)
    assert _state(hass, ents, "ifbond0_connected").state == "on"
    fake_snmp.set_walk(OID_IF_OPER_STATUS, "4", "i", 2)  # index of bond0 in the recording
    for _ in range(4):
        await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, ents, "ifbond0_connected").state == "off"
    assert await hass.config_entries.async_reload(entry.entry_id)  # e.g. Home Assistant restarts
    await hass.async_block_till_done()
    assert _state(hass, ents, "ifbond0_connected").state == "off"
    assert set(entry.runtime_data.data["interfaces"]) == {"eth0", "eth1", "bond0"}  # unused bonds stay hidden


async def test_unread_link_status_is_unknown_rather_than_down(hass, make_entry, fake_snmp):
    entry = await make_entry()
    ents = _entities(hass, entry)
    real_walk = fake_snmp.walk

    async def flaky(base):
        if base == OID_IF_OPER_STATUS:
            raise SnmpError("timeout")
        return await real_walk(base)

    fake_snmp.walk = flaky
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    for uid in ("ifeth0_connected", "ifbond0_connected"):
        assert _state(hass, ents, uid).state == "unknown", uid


async def test_uptime_is_the_nas_uptime_not_the_snmp_agent_one(hass, make_entry, fake_snmp):
    fake_snmp.set_get(OID_SYS_UPTIME, "t", 500)  # the agent has just restarted
    fake_snmp.set_get(OID_HR_SYSTEM_UPTIME, "t", 360_000)
    entry = await make_entry()
    assert entry.runtime_data.data["system"]["uptime"] == 3600
    del fake_snmp.gets[OID_HR_SYSTEM_UPTIME]  # agent without HOST-RESOURCES uptime
    await entry.runtime_data.async_refresh()
    assert entry.runtime_data.data["system"]["uptime"] == 5


async def test_a_failed_disk_read_keeps_the_previous_values_for_a_while(hass, make_entry, fake_snmp):
    entry = await make_entry()
    ents = _entities(hass, entry)
    real_walk = fake_snmp.walk

    async def flaky(base):
        if base.startswith(DISK_TABLE):
            raise SnmpError("timeout")
        return await real_walk(base)

    fake_snmp.walk = flaky
    for _ in range(2):
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert _state(hass, ents, "disk1_problem").state == "off"
    await entry.runtime_data.async_refresh()  # ...but not forever
    await hass.async_block_till_done()
    assert _state(hass, ents, "disk1_problem").state == "unknown"


def _diskio_walks(fake_snmp, index: str) -> None:
    for oid, kind, value in ((OID_DISKIO_DEVICE, "s", "sda"), (OID_DISKIO_READ, "c", 1000),
                             (OID_DISKIO_WRITE, "c", 2000)):
        fake_snmp.walks[oid] = {index: [kind, value]}


async def test_disk_io_sensors_survive_an_index_change(hass, make_entry, fake_snmp):
    _diskio_walks(fake_snmp, "5")
    entry = await make_entry()
    before = _entities(hass, entry)["iosda_read"].entity_id
    _diskio_walks(fake_snmp, "9")
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    ents = _entities(hass, entry)
    assert ents["iosda_read"].entity_id == before and "io9_read" not in ents
    assert hass.states.get(before).state not in ("unknown", "unavailable")


async def test_disk_io_entities_identified_by_index_are_migrated(hass, fake_snmp):
    _diskio_walks(fake_snmp, "5")
    entry = MockConfigEntry(domain=DOMAIN, data=dict(V2C_DATA), title="NAS-ASUSTOR", unique_id=V2C_DATA["host"])
    entry.add_to_hass(hass)
    old = er.async_get(hass).async_get_or_create(
        "sensor", DOMAIN, f"{entry.entry_id}_io5_read", config_entry=entry, suggested_object_id="old_read")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    ents = _entities(hass, entry)
    assert ents["iosda_read"].entity_id == old.entity_id and "io5_read" not in ents


async def test_devices_cannot_be_deleted_while_the_entry_is_not_set_up(hass, make_entry, fake_snmp):
    from custom_components.asustor import async_remove_config_entry_device

    fake_snmp.fail()
    entry = await make_entry()
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, f"{entry.entry_id}_disk_1")})
    assert not await async_remove_config_entry_device(hass, entry, device)


async def test_ups_creates_a_device_and_binary_sensors(hass, make_entry, fake_snmp):
    for col, kind, value in ((2, "s", "APC"), (3, "s", "Back-UPS"), (7, "s", "OB LB"), (8, "i", 1200),
                             (9, "i", 35), (10, "i", 20), (11, "i", 230)):
        fake_snmp.set_walk(f"{UPS}.{col}", "1", kind, value)
    entry = await make_entry()
    devices = {d.name for d in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)}
    assert "NAS-ASUSTOR APC Back-UPS" in devices
    ents = _entities(hass, entry)
    assert _state(hass, ents, "ups1_on_battery").state == "on"
    assert _state(hass, ents, "ups1_low_battery").state == "on"
    assert _state(hass, ents, "ups1_battery_charge").state == "35"
    assert _state(hass, ents, "ups1_input_voltage").state == "230"


def _ups_walks(fake_snmp, present: bool) -> None:
    for col, kind, value in ((2, "s", "APC"), (3, "s", "Back-UPS"), (7, "s", "OL")):
        fake_snmp.walks[f"{UPS}.{col}"] = {"1": [kind, value]} if present else {}


async def test_failed_ups_read_does_not_look_like_an_unplugged_ups(hass, make_entry, fake_snmp):
    _ups_walks(fake_snmp, True)
    entry = await make_entry()
    assert "1" in entry.runtime_data.data["ups"]
    real_walk = fake_snmp.walk

    async def flaky(base):
        if base.startswith(UPS):
            raise SnmpError("timeout")
        return await real_walk(base)

    fake_snmp.walk = flaky
    for _ in range(2):  # a transient failure keeps the previous rows...
        await entry.runtime_data.async_refresh()
        assert "1" in entry.runtime_data.data["ups"]
    await entry.runtime_data.async_refresh()  # ...but not forever
    assert entry.runtime_data.data["ups"] == {}


async def test_entities_are_recreated_when_a_removed_device_comes_back(hass, make_entry, fake_snmp):
    _ups_walks(fake_snmp, True)
    entry = await make_entry()
    assert "ups1_on_battery" in _entities(hass, entry)
    _ups_walks(fake_snmp, False)
    for _ in range(3):
        await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert "ups1_on_battery" not in _entities(hass, entry)
    _ups_walks(fake_snmp, True)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert "ups1_on_battery" in _entities(hass, entry)


async def test_nas_device_version_follows_adm_upgrades(hass, make_entry, fake_snmp):
    entry = await make_entry()
    fake_snmp.set_get(OID_AS_ADM_VERSION, "s", "9.9.9")
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)
    assert device.sw_version == "9.9.9"


async def test_unreachable_nas_fails_setup_and_retries(hass, make_entry, fake_snmp):
    fake_snmp.fail()
    entry = await make_entry()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_rejected_v3_credentials_start_reauth(hass, make_entry, fake_snmp):
    fake_snmp.fail(auth=True)
    entry = await make_entry(V3_DATA)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert any(f["context"]["source"] == "reauth" for f in flows)
    assert fake_snmp.auth.__class__.__name__ == "UsmUserData"


async def test_legacy_v2c_entry_without_version_key_still_loads(hass, make_entry, fake_snmp):
    legacy = {k: v for k, v in V2C_DATA.items() if k != "snmp_version"}
    entry = await make_entry(legacy)
    assert entry.state is ConfigEntryState.LOADED
    assert fake_snmp.auth.__class__.__name__ == "CommunityData"


async def test_stale_devices_are_removed_after_three_polls(hass, make_entry):
    entry = await make_entry()
    reg = dr.async_get(hass)
    stale = reg.async_get_or_create(config_entry_id=entry.entry_id, name="old UPS",
                                    identifiers={(DOMAIN, f"{entry.entry_id}_ups_1")})
    data, missing = dict(entry.runtime_data.data), {}
    for _ in range(2):
        prune_stale_devices(hass, entry, data, missing)
        assert reg.async_get(stale.id) is not None
    prune_stale_devices(hass, entry, data, missing)
    assert reg.async_get(stale.id) is None


async def test_empty_disk_or_volume_table_never_prunes(hass, make_entry):
    entry = await make_entry()
    reg = dr.async_get(hass)
    before = {d.id for d in dr.async_entries_for_config_entry(reg, entry.entry_id)}
    data, missing = {**entry.runtime_data.data, "disks": {}, "volumes": {}}, {}
    for _ in range(6):
        prune_stale_devices(hass, entry, data, missing)
    assert {d.id for d in dr.async_entries_for_config_entry(reg, entry.entry_id)} == before


async def test_present_devices_cannot_be_deleted_from_the_ui(hass, make_entry):
    from custom_components.asustor import async_remove_config_entry_device

    entry = await make_entry()
    reg = dr.async_get(hass)
    devices = {d.name: d for d in dr.async_entries_for_config_entry(reg, entry.entry_id)}
    assert not await async_remove_config_entry_device(hass, entry, devices["NAS-ASUSTOR"])
    assert not await async_remove_config_entry_device(hass, entry, devices["NAS-ASUSTOR Disk0"])
    gone = reg.async_get_or_create(config_entry_id=entry.entry_id, name="gone",
                                   identifiers={(DOMAIN, f"{entry.entry_id}_disk_9")})
    assert await async_remove_config_entry_device(hass, entry, gone)


def _failing_walk(fake_snmp, oid: str):
    """Make the walks of one subtree fail; returns the working walk, to restore it."""
    real_walk = fake_snmp.walk

    async def flaky(base):
        if base.startswith(oid):
            raise SnmpError("timeout")
        return await real_walk(base)

    fake_snmp.walk = flaky
    return real_walk


@pytest.mark.parametrize(("oid", "group", "uid"), [
    (OID_HR_STORAGE_SIZE, "volumes", "vol1_usage"), (OID_IF_HC_IN, "interfaces", "ifeth0_connected"),
])
async def test_repeated_read_failures_do_not_show_old_values_forever(hass, make_entry, fake_snmp, oid, group, uid):
    entry = await make_entry()
    ents = _entities(hass, entry)
    devices = {d.id for d in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)}
    before = _state(hass, ents, uid).state
    real_walk = _failing_walk(fake_snmp, oid)
    for _ in range(2):
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert _state(hass, ents, uid).state == before
    for _ in range(6):  # long enough for the devices to be removed if this looked like a removal
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert _state(hass, ents, uid).state == "unknown"
    assert entry.runtime_data.last_update_success  # the rest of the NAS is still reported
    assert {d.id for d in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)} == devices

    fake_snmp.walk = real_walk
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, ents, uid).state == before
    _failing_walk(fake_snmp, oid)  # the count starts again after a successful read
    await entry.runtime_data.async_refresh()
    assert entry.runtime_data.data[group]


async def test_a_failed_ups_read_never_removes_its_device(hass, make_entry, fake_snmp):
    _ups_walks(fake_snmp, True)
    entry = await make_entry()
    _failing_walk(fake_snmp, UPS)
    for _ in range(8):
        await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert "ups1_on_battery" in _entities(hass, entry)


# --- a disk that disappears ------------------------------------------------------------------
def _remove_disk(fake_snmp, idx: str) -> dict:
    """Drop one row of the disk table; returns it, to plug the disk back."""
    return {oid: rows.pop(idx) for oid, rows in fake_snmp.walks.items()
            if oid.startswith(DISK_TABLE + ".") and idx in rows}


def _issues(hass) -> list:
    return [i for (domain, _), i in ir.async_get(hass).issues.items() if domain == DOMAIN]


async def _poll(hass, entry, times: int) -> None:
    for _ in range(times):
        await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


async def test_a_missing_disk_raises_an_issue_and_keeps_its_device(hass, make_entry, fake_snmp):
    entry = await make_entry()
    row = _remove_disk(fake_snmp, "1")
    assert row and entry.runtime_data.data["disks"].keys() > {"1"}  # another disk is still there
    await _poll(hass, entry, 2)
    assert _issues(hass) == []
    await _poll(hass, entry, 5)
    (issue,) = _issues(hass)
    assert issue.translation_key == "disk_missing" and issue.severity is ir.IssueSeverity.ERROR
    assert issue.translation_placeholders == {"disk": "NAS-ASUSTOR Disk0"}
    assert "disk1_problem" in _entities(hass, entry)

    for oid, value in row.items():  # the disk comes back
        fake_snmp.walks[oid]["1"] = value
    await _poll(hass, entry, 1)
    assert _issues(hass) == []
    assert _state(hass, _entities(hass, entry), "disk1_problem").state == "off"


async def test_a_disk_missing_since_a_restart_is_still_reported(hass, make_entry, fake_snmp):
    entry = await make_entry()
    _remove_disk(fake_snmp, "1")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await _poll(hass, entry, 3)
    assert len(_issues(hass)) == 1


async def test_deleting_a_missing_disk_or_the_entry_clears_the_issue(hass, make_entry, fake_snmp):
    from custom_components.asustor import async_remove_config_entry_device

    entry = await make_entry()
    _remove_disk(fake_snmp, "1")
    await _poll(hass, entry, 3)
    assert len(_issues(hass)) == 1
    reg = dr.async_get(hass)
    disk = reg.async_get_device_by_identifier((DOMAIN, f"{entry.entry_id}_disk_1"), entry.entry_id)
    assert await async_remove_config_entry_device(hass, entry, disk)
    reg.async_remove_device(disk.id)
    await _poll(hass, entry, 4)
    assert _issues(hass) == []

    _remove_disk(fake_snmp, "2")
    fake_snmp.set_walk(DISK_HEALTH, "3", "s", "Healthy")  # the table must not be empty
    await _poll(hass, entry, 3)
    assert len(_issues(hass)) == 1
    await hass.config_entries.async_remove(entry.entry_id)
    assert _issues(hass) == []


# --- the serial number identifies the NAS -------------------------------------------------------
async def test_entries_identified_by_address_switch_to_the_serial_number(hass, make_entry):
    entry = await make_entry()
    assert entry.unique_id == "ASUSTOR-TEST-SERIAL"


async def test_address_is_kept_as_identifier_without_a_serial_number(hass, make_entry, fake_snmp):
    del fake_snmp.gets[OID_AS_SERIAL]
    entry = await make_entry()
    assert entry.state is ConfigEntryState.LOADED and entry.unique_id == V2C_DATA["host"]


async def test_two_existing_entries_for_the_same_nas_both_load(hass, make_entry, caplog):
    first = await make_entry()
    second = await make_entry({**V2C_DATA, "host": "192.0.2.99"})
    assert first.state is second.state is ConfigEntryState.LOADED
    assert first.unique_id == "ASUSTOR-TEST-SERIAL" and second.unique_id == "192.0.2.99"
    assert "same NAS as another ASUSTOR entry" in caplog.text


async def test_another_nas_at_the_same_address_is_refused(hass, make_entry, fake_snmp):
    entry = await make_entry()
    ents = _entities(hass, entry)
    fake_snmp.set_get(OID_AS_SERIAL, "s", "OTHER-SERIAL")
    fake_snmp.set_get(OID_AS_ADM_VERSION, "s", "9.9.9")
    await _poll(hass, entry, 4)
    (issue,) = _issues(hass)
    assert issue.translation_key == "wrong_nas"
    assert issue.translation_placeholders == {"nas": "NAS-ASUSTOR", "host": V2C_DATA["host"]}
    assert _state(hass, ents, "disk1_problem").state == "unavailable"
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)
    assert device.serial_number == "ASUSTOR-TEST-SERIAL" and device.sw_version != "9.9.9"

    await hass.config_entries.async_reload(entry.entry_id)  # also refused at start-up
    assert entry.state is ConfigEntryState.SETUP_RETRY and entry.unique_id == "ASUSTOR-TEST-SERIAL"

    fake_snmp.set_get(OID_AS_SERIAL, "s", "ASUSTOR-TEST-SERIAL")
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _issues(hass) == [] and entry.state is ConfigEntryState.LOADED


async def test_a_serial_number_that_is_not_read_proves_nothing(hass, make_entry, fake_snmp):
    entry = await make_entry()
    del fake_snmp.gets[OID_AS_SERIAL]
    await _poll(hass, entry, 1)
    assert entry.runtime_data.last_update_success and _issues(hass) == []


async def test_removing_the_entry_clears_the_wrong_nas_issue(hass, make_entry, fake_snmp):
    entry = await make_entry()
    fake_snmp.set_get(OID_AS_SERIAL, "s", "OTHER-SERIAL")
    await _poll(hass, entry, 1)
    assert len(_issues(hass)) == 1
    await hass.config_entries.async_remove(entry.entry_id)
    assert _issues(hass) == []


# --- pure functions --------------------------------------------------------------------------
@pytest.mark.parametrize(("row", "expected"), [
    ({"health": "Healthy", "status": "Good"}, False), ({"health": "Normal", "status": "Idle"}, False),
    ({"health": "Risky"}, True), ({"health": "Dangerous"}, True), ({"health": "Bad"}, True),
    ({"health": "Healthy", "status": "Abnormal"}, True), ({}, None),
])
def test_disk_problem(row, expected):
    assert disk_problem(row) is expected


@pytest.mark.parametrize(("status", "expected"), [
    ("healthy", False), ("clean", False), ("active", False), ("resyncing", False), ("reshaping", False),
    ("degraded", True), ("failed", True), ("Inactive", True), (None, None),
])
def test_volume_problem(status, expected):
    assert volume_problem({"status": status}) is expected


def test_link_and_ups_flags():
    assert link_up({"link": "up"}) is True and link_up({"link": "down"}) is False and link_up({}) is None
    assert ups_on_battery({"status": "OB"}) is True and ups_on_battery({"status": "OL"}) is False
    assert ups_low_battery({"status": "OB LB"}) is True and ups_low_battery({"status": "OL"}) is False
    assert ups_on_battery({}) is None and ups_low_battery({}) is None


@pytest.mark.parametrize(("text", "expected"), [
    ("The ADM is latest version", False), ("Unavailable", False), ("Available", True),
    ("A new version is available", True), ("Not available", False), ("Checking...", None),
    ("Mise à jour disponible", None), ("", None), (None, None),
])
def test_update_available(text, expected):
    assert update_available(text) is expected
