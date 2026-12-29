"""Read what ADM announces about itself over mDNS (service type _ASUSTOR_ADM._tcp)."""

from __future__ import annotations

import json
from typing import Any, NamedTuple

from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .const import CONF_ADM_PORT, CONF_ADM_SSL


class DiscoveredNas(NamedTuple):
    """A NAS found on the local network."""

    name: str
    model: str
    serial: str | None
    host: str
    addresses: set[str]  # every address of the NAS, whichever port the announcement came from
    adm: dict[str, Any]  # config entry data describing ADM's web interface; empty if unknown


def _port_address(value: Any) -> str | None:
    """IPv4 address from the JSON text that describes one network port, if this is one."""
    try:
        return json.loads(value)["v4ip"] or None
    except (KeyError, TypeError, ValueError):
        return None


def _adm_web(props: dict[str, Any]) -> dict[str, Any]:
    for scheme in ("https", "http"):
        port = str(props.get(f"{scheme}port") or "")
        if str(props.get(f"{scheme}enabled")).lower() == "yes" and port.isdecimal():
            return {CONF_ADM_PORT: int(port), CONF_ADM_SSL: scheme == "https"}
    return {}


def parse(info: ZeroconfServiceInfo) -> DiscoveredNas:
    """Interpret an announcement; anything missing or malformed is simply left out."""
    props = info.properties
    # SNMP is usually only served over IPv4.
    host = str(next((ip for ip in info.ip_addresses if ip.version == 4), info.ip_address))
    return DiscoveredNas(
        name=info.name.removesuffix(f".{info.type}"),
        model=props.get("model") or "ASUSTOR",
        serial=(props.get("serialnumber") or "").strip() or None,
        host=host,
        addresses={*info.addresses, *filter(None, map(_port_address, props.values()))},
        adm=_adm_web(props),
    )
