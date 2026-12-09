"""Thin async SNMP client built on pysnmp (v7 API)."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import logging
from typing import Any

from pysnmp.error import PySnmpError
from pysnmp.hlapi.v3arch.asyncio import (
    CommunityData,
    ContextData,
    ObjectIdentity,
    ObjectType,
    SnmpEngine,
    Udp6TransportTarget,
    UdpTransportTarget,
    UsmUserData,
    get_cmd,
    usm3DESEDEPrivProtocol,
    usmAesCfb128Protocol,
    usmAesCfb192Protocol,
    usmAesCfb256Protocol,
    usmDESPrivProtocol,
    usmHMAC128SHA224AuthProtocol,
    usmHMAC192SHA256AuthProtocol,
    usmHMAC256SHA384AuthProtocol,
    usmHMAC384SHA512AuthProtocol,
    usmHMACMD5AuthProtocol,
    usmHMACSHAAuthProtocol,
    usmNoAuthProtocol,
    usmNoPrivProtocol,
    bulk_walk_cmd,
    walk_cmd,
)

from .const import (
    CONF_AUTH_KEY,
    CONF_AUTH_PROTOCOL,
    CONF_COMMUNITY,
    CONF_PRIV_KEY,
    CONF_PRIV_PROTOCOL,
    CONF_SNMP_VERSION,
    CONF_USERNAME,
    SNMP_V2C,
    SNMP_V3,
)

_LOGGER = logging.getLogger(__name__)

AUTH_PROTOCOLS = {
    "none": usmNoAuthProtocol,
    "md5": usmHMACMD5AuthProtocol,
    "sha": usmHMACSHAAuthProtocol,
    "sha224": usmHMAC128SHA224AuthProtocol,
    "sha256": usmHMAC192SHA256AuthProtocol,
    "sha384": usmHMAC256SHA384AuthProtocol,
    "sha512": usmHMAC384SHA512AuthProtocol,
}
PRIV_PROTOCOLS = {
    "none": usmNoPrivProtocol,
    "des": usmDESPrivProtocol,
    "3des": usm3DESEDEPrivProtocol,
    "aes": usmAesCfb128Protocol,
    "aes192": usmAesCfb192Protocol,
    "aes256": usmAesCfb256Protocol,
}


def build_auth(data: Mapping[str, Any]) -> CommunityData | UsmUserData:
    """Build the pysnmp credentials from a config entry's data (v2c by default)."""
    if data.get(CONF_SNMP_VERSION, SNMP_V2C) == SNMP_V3:
        auth = data.get(CONF_AUTH_PROTOCOL, "none")
        priv = data.get(CONF_PRIV_PROTOCOL, "none")
        return UsmUserData(
            data[CONF_USERNAME],
            authKey=data.get(CONF_AUTH_KEY) if auth != "none" else None,
            privKey=data.get(CONF_PRIV_KEY) if priv != "none" else None,
            authProtocol=AUTH_PROTOCOLS[auth],
            privProtocol=PRIV_PROTOCOLS[priv],
        )
    return CommunityData(data[CONF_COMMUNITY], mpModel=1)


def create_engine() -> SnmpEngine:
    """Create an SnmpEngine with all bundled MIB modules preloaded.

    pysnmp otherwise loads MIB files lazily on the first request, i.e. inside
    the event loop. Call this from an executor thread.
    """
    engine = SnmpEngine()
    engine.get_mib_builder().load_modules()
    return engine


class SnmpError(Exception):
    """SNMP request failed."""


class SnmpAuthError(SnmpError):
    """SNMPv3 credentials were rejected (unknown user, wrong key, wrong security level)."""


# pysnmp error indications are rendered either as the SNMPv3 name or as a sentence.
_AUTH_INDICATIONS = (
    "unknownusername", "unknown usm user",
    "wrongdigest", "wrong snmp pdu digest",
    "unsupportedsecuritylevel", "unsupported snmp security level",
    "decryptionerror", "decryption error", "ciphertext is broken",  # wrong privacy key
)


def _raise_indication(err_ind: Any) -> None:
    text = str(err_ind)
    if any(k in text.lower() for k in _AUTH_INDICATIONS):
        raise SnmpAuthError(text)
    raise SnmpError(text)


MAX_CONCURRENT_REQUESTS = 4
MAX_OIDS_PER_GET = 8  # varbinds per GET PDU
MAX_REPETITIONS = 20  # rows requested per GETBULK; the agent may return fewer
_NO_VALUE = ("NoSuchObject", "NoSuchInstance", "EndOfMibView")


class AsustorSnmp:
    """SNMP v2c/v3 client for one NAS."""

    def __init__(
        self,
        engine: SnmpEngine,
        host: str,
        port: int,
        auth: CommunityData | UsmUserData,
        timeout: float = 5,
        retries: int = 1,
    ) -> None:
        self._engine = engine
        self._host = host
        self._port = port
        self._auth = auth
        self._timeout = timeout
        self._retries = retries
        self._target: UdpTransportTarget | Udp6TransportTarget | None = None
        self._ctx = ContextData()
        # NAS agents are fragile: cap the number of requests in flight at once.
        self._gate = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
        self._bulk = True  # walk with GETBULK; False once the agent proved it only speaks GETNEXT
        self._bulk_ok = False  # a GETBULK walk has succeeded at least once

    async def _transport(self) -> UdpTransportTarget | Udp6TransportTarget:
        """IPv4 when the host has an IPv4 address, else IPv6 (literal address or AAAA-only name)."""
        if self._target is None:
            address = (self._host.strip("[]"), self._port)
            options = {"timeout": self._timeout, "retries": self._retries}
            try:
                self._target = await UdpTransportTarget.create(address, **options)
            except PySnmpError as err:
                try:
                    self._target = await Udp6TransportTarget.create(address, **options)
                except PySnmpError:
                    raise err from None  # neither family: report the IPv4 error
        return self._target

    async def get(self, oids: list[str]) -> dict[str, Any]:
        """GET several scalar OIDs. Missing OIDs are omitted.

        Large requests are split so that no single PDU risks exceeding an agent's message size.
        """
        chunks = [oids[i : i + MAX_OIDS_PER_GET] for i in range(0, len(oids), MAX_OIDS_PER_GET)]
        out: dict[str, Any] = {}
        for part in await asyncio.gather(*(self._get_chunk(chunk) for chunk in chunks)):
            out.update(part)
        return out

    async def _get_chunk(self, oids: list[str]) -> dict[str, Any]:
        try:
            transport = await self._transport()
            async with self._gate:
                err_ind, err_stat, _idx, var_binds = await get_cmd(
                    self._engine,
                    self._auth,
                    transport,
                    self._ctx,
                    *[ObjectType(ObjectIdentity(o)) for o in oids],
                )
            if err_ind:
                _raise_indication(err_ind)
            if err_stat:
                raise SnmpError(err_stat.prettyPrint())
        except SnmpError:
            self._target = None  # re-resolve the host on the next request (its IP may have changed)
            raise
        out: dict[str, Any] = {}
        for oid, val in var_binds:
            if val.__class__.__name__ in _NO_VALUE:
                continue
            out[str(oid)] = val
        return out

    async def walk(self, base: str) -> dict[str, Any]:
        """Walk a subtree; returns {index_suffix: value}.

        Uses GETBULK (up to MAX_REPETITIONS rows per round trip) instead of one GETNEXT per row.
        If the very first bulk walk fails, the walk is retried with GETNEXT, and when that works
        the client sticks to GETNEXT: the agent does not support GETBULK.
        """
        try:
            transport = await self._transport()
            async with self._gate:
                if not self._bulk:
                    return await self._walk(transport, base, bulk=False)
                try:
                    out = await self._walk(transport, base, bulk=True)
                except SnmpAuthError:
                    raise
                except SnmpError as err:
                    if self._bulk_ok:
                        raise
                    _LOGGER.debug("GETBULK walk of %s failed (%s), trying GETNEXT", base, err)
                    out = await self._walk(transport, base, bulk=False)  # raises if that fails too
                    self._bulk = False
                else:
                    self._bulk_ok = True
                return out
        except SnmpError:
            self._target = None  # re-resolve the host on the next request (its IP may have changed)
            raise

    async def _walk(self, transport: Any, base: str, *, bulk: bool) -> dict[str, Any]:
        out: dict[str, Any] = {}
        prefix = base + "."
        target = ObjectType(ObjectIdentity(base))
        if bulk:
            rows = bulk_walk_cmd(
                self._engine, self._auth, transport, self._ctx, 0, MAX_REPETITIONS, target,
                lexicographicMode=False,
            )
        else:
            rows = walk_cmd(
                self._engine, self._auth, transport, self._ctx, target, lexicographicMode=False
            )
        async for err_ind, err_stat, _idx, var_binds in rows:
            if err_ind:
                _raise_indication(err_ind)
            if err_stat:
                raise SnmpError(err_stat.prettyPrint())
            for oid, val in var_binds:
                s = str(oid)
                if s.startswith(prefix) and val.__class__.__name__ not in _NO_VALUE:
                    out[s[len(prefix):]] = val
        return out


def to_int(val: Any) -> int | None:
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def to_text(val: Any) -> str:
    """Decode an OCTET STRING (incl. UTF-8 bytes) to a clean string."""
    try:
        return val.asOctets().decode("utf-8", "replace").strip("\x00 ").strip()
    except AttributeError:
        return to_str(val).strip()


def to_str(val: Any) -> str:
    try:
        return val.prettyPrint()
    except AttributeError:
        return str(val)
