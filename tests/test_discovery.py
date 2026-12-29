"""NAS announced over mDNS: discovery flow, address changes, link to ADM."""

from __future__ import annotations

from ipaddress import ip_address

import pytest
from homeassistant.config_entries import SOURCE_IGNORE, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.asustor.const import DOMAIN
from custom_components.asustor.diagnostics import async_get_config_entry_diagnostics
from custom_components.asustor.discovery import parse

from .conftest import HOST, V2C_DATA, V3_DATA

SERIAL = "ASUSTOR-TEST-SERIAL"  # the one of the SNMP recording
ADM = {"adm_port": 8081, "adm_ssl": True}
NEW_HOST = "192.0.2.50"


def announcement(host: str = HOST, others: tuple[str, ...] = (), **props) -> ZeroconfServiceInfo:
    """What an AS5202T on ADM 5.1.5 announces (private values replaced)."""
    addresses = [ip_address(a) for a in (host, *others)]
    return ZeroconfServiceInfo(
        ip_address=addresses[0], ip_addresses=addresses, port=8080,
        hostname="NAS-ASUSTOR.local.", type="_ASUSTOR_ADM._tcp.local.",
        name="NAS-ASUSTOR._ASUSTOR_ADM._tcp.local.",
        properties={
            "data_version": "1.1.1", "httpport": "8080", "httpenabled": "Yes", "httpsport": "8081",
            "httpsenabled": "Yes", "model": "AS5202T", "version": "5.1.5.RNU1", "hostid": "02-00-00-00-00-01",
            "serialnumber": SERIAL, "qrserialnumber": "", "wol": "Yes",
            "netif": '[{"name":"LAN 1+2","mac":"02:00:00:00:00:01"}]', "ifnames": '["LAN 1+2"]',
            "LAN 1+2": f'{{"mac":"02:00:00:00:00:01","wol":"Yes","v4ip":"{host}"}}',
            "admupdate": "", "bios": "1.25", **props,
        },
    )


async def _discover(hass, info: ZeroconfServiceInfo):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "zeroconf"}, data=info)
    await hass.async_block_till_done()
    return result


def _nas_device(hass, entry):
    return dr.async_get(hass).async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)


# --- reading the announcement -------------------------------------------------------------------
def test_announcement_of_a_real_nas():
    nas = parse(announcement())
    assert nas == ("NAS-ASUSTOR", "AS5202T", SERIAL, HOST, {HOST}, ADM)


@pytest.mark.parametrize(("props", "adm"), [
    ({"httpsenabled": "No"}, {"adm_port": 8080, "adm_ssl": False}),
    ({"httpsenabled": "No", "httpenabled": "No"}, {}),
    ({"httpsport": "", "httpport": None}, {}),
])
def test_web_interface_port(props, adm):
    assert parse(announcement(**props)).adm == adm


def test_incomplete_or_malformed_announcement():
    info = announcement()
    info.properties = {"LAN 1": "{broken", "netif": "[1]", "x": None, "y": "3"}
    assert parse(info) == ("NAS-ASUSTOR", "ASUSTOR", None, HOST, {HOST}, {})


def test_ipv4_is_preferred_and_all_ports_are_known():
    info = announcement("2001:db8::1", others=(HOST,), **{"LAN 2": '{"v4ip":"192.0.2.19"}'})
    nas = parse(info)
    assert nas.host == HOST and {"2001:db8::1", HOST, "192.0.2.19"} == nas.addresses


# --- adding a discovered NAS ------------------------------------------------------------------------
@pytest.mark.parametrize(("version", "credentials", "data"), [
    ("2c", {"community": "public"}, V2C_DATA),
    ("3", {"username": "ha", "auth_key": "authpass12",
           "advanced": {"auth_protocol": "sha", "priv_protocol": "aes", "priv_key": "privpass12"}}, V3_DATA),
])
async def test_add_a_discovered_nas(hass, fake_snmp, version, credentials, data):
    result = await _discover(hass, announcement())
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "zeroconf_confirm"
    assert {str(k) for k in result["data_schema"].schema} == {"port", "snmp_version"}
    assert result["description_placeholders"] == {"name": "NAS-ASUSTOR", "model": "AS5202T", "host": HOST}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"port": 161, "snmp_version": version})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], credentials)
    assert result["type"] is FlowResultType.CREATE_ENTRY and result["title"] == "NAS-ASUSTOR"
    assert result["data"] == {**data, **ADM} and result["result"].unique_id == SERIAL
    await hass.async_block_till_done()
    assert _nas_device(hass, result["result"]).configuration_url == f"https://{HOST}:8081"


async def test_adding_by_hand_replaces_the_pending_discovery(hass, fake_snmp):
    await _discover(hass, announcement())
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"host": HOST, "port": 161, "snmp_version": "2c"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"community": "public"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.config_entries.flow.async_progress_by_handler(DOMAIN) == []


async def test_an_ignored_nas_is_not_proposed_again(hass, fake_snmp):
    MockConfigEntry(domain=DOMAIN, source=SOURCE_IGNORE, unique_id=SERIAL, data={}).add_to_hass(hass)
    result = await _discover(hass, announcement())
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"


# --- a NAS that is already configured ------------------------------------------------------------------
async def test_a_known_nas_gets_a_link_to_adm(hass, make_entry):
    entry = await make_entry()
    assert _nas_device(hass, entry).configuration_url is None  # the port is unknown: no guess
    result = await _discover(hass, announcement())
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"
    assert entry.data == {**V2C_DATA, **ADM} and entry.state is ConfigEntryState.LOADED
    assert _nas_device(hass, entry).configuration_url == f"https://{HOST}:8081"
    coordinator = entry.runtime_data
    await _discover(hass, announcement())  # nothing new: no reload
    assert entry.runtime_data is coordinator
    assert HOST not in str(await async_get_config_entry_diagnostics(hass, entry))


async def test_an_offline_nas_is_followed_to_its_new_address(hass, make_entry, fake_snmp):
    entry = await make_entry()
    fake_snmp.fail()
    await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    fake_snmp.error = None
    await _discover(hass, announcement(NEW_HOST))
    assert entry.data["host"] == NEW_HOST and entry.state is ConfigEntryState.LOADED
    assert _nas_device(hass, entry).configuration_url == f"https://{NEW_HOST}:8081"


async def test_a_host_name_is_not_replaced_by_an_address(hass, make_entry):
    entry = await make_entry({**V2C_DATA, "host": "nas.example"})
    await _discover(hass, announcement(NEW_HOST))
    assert entry.data["host"] == "nas.example" and entry.data["adm_port"] == 8081


async def test_an_address_the_nas_still_has_is_kept(hass, make_entry):
    entry = await make_entry()
    await _discover(hass, announcement(NEW_HOST, others=(HOST,)))
    assert entry.data["host"] == HOST


async def test_reconfiguring_another_address_forgets_the_adm_port(hass, make_entry):
    entry = await make_entry({**V2C_DATA, **ADM})
    for host, expected in ((HOST, {**V2C_DATA, **ADM}), (NEW_HOST, {**V2C_DATA, "host": NEW_HOST})):
        result = await entry.start_reconfigure_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"host": host, "port": 161, "snmp_version": "2c"})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"community": "public"})
        assert result["reason"] == "reconfigure_successful"
        await hass.async_block_till_done()
        assert entry.data == expected
