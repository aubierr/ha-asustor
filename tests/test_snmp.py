"""SNMP helpers: credentials, error mapping, text decoding (pure unit tests)."""

import pytest
from pysnmp.hlapi.v3arch.asyncio import CommunityData, UsmUserData
from pysnmp.proto.rfc1902 import Integer32, OctetString

from custom_components.asustor import snmp as snmp_module
from custom_components.asustor.snmp import (
    AUTH_PROTOCOLS,
    MAX_OIDS_PER_GET,
    AsustorSnmp,
    PRIV_PROTOCOLS,
    SnmpAuthError,
    SnmpError,
    _raise_indication,
    build_auth,
    to_int,
    to_text,
)


def test_build_auth_defaults_to_v2c_for_legacy_entries():
    """Entries created before v3 existed have no snmp_version key."""
    auth = build_auth({"host": "x", "port": 161, "community": "public"})
    assert isinstance(auth, CommunityData)
    assert auth.communityName == "public" or str(auth.communityName) == "public"


def test_build_auth_v3_full():
    auth = build_auth({"snmp_version": "3", "username": "ha", "auth_protocol": "sha256",
                       "auth_key": "authpass12", "priv_protocol": "aes256", "priv_key": "privpass12"})
    assert isinstance(auth, UsmUserData)
    assert auth.userName == "ha"
    assert auth.authentication_protocol == AUTH_PROTOCOLS["sha256"]
    assert auth.privacy_protocol == PRIV_PROTOCOLS["aes256"]


def test_build_auth_v3_auth_only_and_noauth():
    auth_only = build_auth({"snmp_version": "3", "username": "ha", "auth_protocol": "md5",
                            "auth_key": "authpass12", "priv_protocol": "none", "priv_key": ""})
    assert auth_only.privacy_protocol == PRIV_PROTOCOLS["none"]
    no_auth = build_auth({"snmp_version": "3", "username": "ha", "auth_protocol": "none",
                          "priv_protocol": "none"})
    assert no_auth.authentication_protocol == AUTH_PROTOCOLS["none"]


@pytest.mark.parametrize("protocol", sorted(AUTH_PROTOCOLS))
def test_every_auth_protocol_builds(protocol):
    key = "" if protocol == "none" else "authpass12"
    build_auth({"snmp_version": "3", "username": "u", "auth_protocol": protocol, "auth_key": key,
                "priv_protocol": "none"})


@pytest.mark.parametrize("protocol", sorted(PRIV_PROTOCOLS))
def test_every_priv_protocol_builds(protocol):
    key = "" if protocol == "none" else "privpass12"
    build_auth({"snmp_version": "3", "username": "u", "auth_protocol": "sha", "auth_key": "authpass12",
                "priv_protocol": protocol, "priv_key": key})


@pytest.mark.parametrize("text", [
    "Wrong SNMP PDU digest", "wrongDigest", "Unknown USM user", "unknownUserName",
    "Unsupported SNMP security level", "Decryption error",
    "Ciphering services not available or ciphertext is broken",
])
def test_credential_rejections_become_auth_errors(text):
    with pytest.raises(SnmpAuthError):
        _raise_indication(text)


@pytest.mark.parametrize("text", ["No SNMP response received before timeout", "requestTimedOut"])
def test_timeouts_are_plain_errors(text):
    with pytest.raises(SnmpError) as err:
        _raise_indication(text)
    assert not isinstance(err.value, SnmpAuthError)


def test_to_text_decodes_utf8_bytes():
    assert to_text(OctetString("Intel® Celeron™ CPU".encode())) == "Intel® Celeron™ CPU"
    assert to_text(OctetString(b"  padded\x00")) == "padded"


def test_to_int():
    assert to_int(Integer32(5)) == 5
    assert to_int(None) is None
    assert to_int(OctetString(b"abc")) is None


class _FakeTarget:
    created = 0

    @classmethod
    async def create(cls, *args, **kwargs):
        cls.created += 1
        return object()


async def test_get_is_split_into_small_requests(monkeypatch):
    sizes = []

    async def fake_get_cmd(engine, auth, transport, ctx, *objects):
        sizes.append(len(objects))
        return None, None, 0, [(f"1.3.6.1.{len(sizes)}.{i}", Integer32(i)) for i in range(len(objects))]

    monkeypatch.setattr(snmp_module, "UdpTransportTarget", _FakeTarget)
    monkeypatch.setattr(snmp_module, "get_cmd", fake_get_cmd)
    client = AsustorSnmp(object(), "192.0.2.1", 161, object())
    result = await client.get([f"1.3.6.1.2.1.1.{i}.0" for i in range(MAX_OIDS_PER_GET * 2 + 3)])
    assert sorted(sizes) == [3, MAX_OIDS_PER_GET, MAX_OIDS_PER_GET]
    assert len(result) == MAX_OIDS_PER_GET * 2 + 3


async def test_host_is_resolved_again_after_a_failed_request(monkeypatch):
    async def timeout_get_cmd(engine, auth, transport, ctx, *objects):
        return "No SNMP response received before timeout", None, 0, []

    _FakeTarget.created = 0
    monkeypatch.setattr(snmp_module, "UdpTransportTarget", _FakeTarget)
    monkeypatch.setattr(snmp_module, "get_cmd", timeout_get_cmd)
    client = AsustorSnmp(object(), "nas.local", 161, object())
    for _ in range(2):
        with pytest.raises(SnmpError):
            await client.get(["1.3.6.1.2.1.1.1.0"])
    assert _FakeTarget.created == 2


@pytest.mark.parametrize(("host", "family"), [
    ("192.0.2.1", "UdpTransportTarget"),
    ("2001:db8::1", "Udp6TransportTarget"),
    ("[2001:db8::1]", "Udp6TransportTarget"),
])
async def test_transport_follows_the_address_family(host, family):
    client = AsustorSnmp(object(), host, 161, object())
    assert type(await client._transport()).__name__ == family


def _walker(rows, calls, name, error=None):
    """Fake bulk_walk_cmd / walk_cmd: yields the rows once (or an error indication)."""

    async def gen(*args, **kwargs):
        calls.append(name)
        if error is not None:
            yield error, None, 0, []
            return
        yield None, None, 0, [(f"1.3.6.1.9.{i}", Integer32(v)) for i, v in rows]
        yield None, None, 0, [("1.3.6.1.99.1", Integer32(0))]  # first row beyond the subtree

    return gen


async def test_walk_uses_getbulk_and_ignores_rows_outside_the_subtree(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(snmp_module, "UdpTransportTarget", _FakeTarget)
    monkeypatch.setattr(snmp_module, "bulk_walk_cmd", _walker([(1, 10), (2, 20)], calls, "bulk"))
    monkeypatch.setattr(snmp_module, "walk_cmd", _walker([], calls, "next"))
    client = AsustorSnmp(object(), "192.0.2.1", 161, object())
    out = await client.walk("1.3.6.1.9")
    assert {k: int(v) for k, v in out.items()} == {"1": 10, "2": 20}
    assert calls == ["bulk"]


async def test_walk_falls_back_to_getnext_when_the_agent_has_no_getbulk(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(snmp_module, "UdpTransportTarget", _FakeTarget)
    monkeypatch.setattr(snmp_module, "bulk_walk_cmd", _walker([], calls, "bulk", error="requestTimedOut"))
    monkeypatch.setattr(snmp_module, "walk_cmd", _walker([(1, 10)], calls, "next"))
    client = AsustorSnmp(object(), "192.0.2.1", 161, object())
    assert {k: int(v) for k, v in (await client.walk("1.3.6.1.9")).items()} == {"1": 10}
    await client.walk("1.3.6.1.9")
    assert calls == ["bulk", "next", "next"]  # bulk is not tried again


async def test_a_walk_failing_both_ways_keeps_getbulk_enabled(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(snmp_module, "UdpTransportTarget", _FakeTarget)
    monkeypatch.setattr(snmp_module, "bulk_walk_cmd", _walker([], calls, "bulk", error="requestTimedOut"))
    monkeypatch.setattr(snmp_module, "walk_cmd", _walker([], calls, "next", error="requestTimedOut"))
    client = AsustorSnmp(object(), "192.0.2.1", 161, object())
    with pytest.raises(SnmpError):
        await client.walk("1.3.6.1.9")
    assert client._bulk  # the NAS was simply unreachable


async def test_getbulk_errors_after_a_success_are_not_retried(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(snmp_module, "UdpTransportTarget", _FakeTarget)
    monkeypatch.setattr(snmp_module, "bulk_walk_cmd", _walker([(1, 10)], calls, "bulk"))
    client = AsustorSnmp(object(), "192.0.2.1", 161, object())
    await client.walk("1.3.6.1.9")
    monkeypatch.setattr(snmp_module, "bulk_walk_cmd", _walker([], calls, "bulk", error="requestTimedOut"))
    monkeypatch.setattr(snmp_module, "walk_cmd", _walker([(1, 10)], calls, "next"))
    with pytest.raises(SnmpError):
        await client.walk("1.3.6.1.9")
    assert calls == ["bulk", "bulk"]


async def test_credential_errors_are_not_retried_with_getnext(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(snmp_module, "UdpTransportTarget", _FakeTarget)
    monkeypatch.setattr(snmp_module, "bulk_walk_cmd", _walker([], calls, "bulk", error="Wrong SNMP PDU digest"))
    monkeypatch.setattr(snmp_module, "walk_cmd", _walker([], calls, "next"))
    client = AsustorSnmp(object(), "192.0.2.1", 161, object())
    with pytest.raises(SnmpAuthError):
        await client.walk("1.3.6.1.9")
    assert calls == ["bulk"]
