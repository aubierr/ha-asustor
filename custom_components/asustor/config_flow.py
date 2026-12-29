"""Config, reconfigure, reauth and options flows for ASUSTOR NAS (SNMP v2c / v3)."""

from __future__ import annotations

from collections.abc import Mapping
from ipaddress import ip_address
from typing import Any, NamedTuple

import voluptuous as vol
from homeassistant.config_entries import (
    SOURCE_REAUTH,
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .const import (
    AUTO,
    CONF_ADM_PORT,
    CONF_ADM_SSL,
    CONF_AUTH_KEY,
    CONF_AUTH_PROTOCOL,
    CONF_COMMUNITY,
    CONF_INTERFACES,
    CONF_PRIV_KEY,
    CONF_PRIV_PROTOCOL,
    CONF_SCAN_INTERVAL,
    CONF_SNMP_VERSION,
    CONF_USERNAME,
    DEFAULT_COMMUNITY,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    OID_AS_ADM_VERSION,
    OID_AS_MODEL,
    OID_AS_SERIAL,
    OID_SYS_DESCR,
    OID_SYS_NAME,
    SNMP_V2C,
    SNMP_V3,
)
from .discovery import DiscoveredNas, parse
from .snmp import (
    AUTH_PROTOCOLS,
    PRIV_PROTOCOLS,
    AsustorSnmp,
    SnmpAuthError,
    build_auth,
    create_engine,
    to_str,
    to_text,
)

ADVANCED = "advanced"  # collapsed section: protocols + encryption password
MIN_KEY_LENGTH = 8  # RFC 3414: authentication / privacy passphrases are >= 8 characters


class CannotConnect(Exception):
    """The NAS did not answer over SNMP."""


class InvalidAuth(Exception):
    """SNMPv3 credentials were rejected."""


class NotAsustor(Exception):
    """The device answers over SNMP but is not an ASUSTOR NAS."""


class NasInfo(NamedTuple):
    """What identifies the NAS that answered."""

    name: str
    serial: str | None


async def _validate(
    hass: HomeAssistant, conn: Mapping[str, Any], timeout: float = 5, retries: int = 1
) -> NasInfo:
    """Query the NAS once; return its SNMP system name and serial number."""
    engine = await hass.async_add_executor_job(create_engine)
    try:
        client = AsustorSnmp(
            engine, conn[CONF_HOST], conn[CONF_PORT], build_auth(conn), timeout=timeout, retries=retries
        )
        res = await client.get(
            [OID_SYS_DESCR, OID_SYS_NAME, OID_AS_MODEL, OID_AS_ADM_VERSION, OID_AS_SERIAL]
        )
    except SnmpAuthError as err:
        raise InvalidAuth from err
    except Exception as err:  # noqa: BLE001
        raise CannotConnect from err
    finally:
        engine.close_dispatcher()
    if not res:
        raise CannotConnect
    # OIDs may vary between models: any one of them is enough to recognise an ASUSTOR NAS.
    if not any(oid in res and to_text(res[oid]) for oid in (OID_AS_MODEL, OID_AS_ADM_VERSION, OID_AS_SERIAL)):
        raise NotAsustor
    return NasInfo(
        name=to_str(res[OID_SYS_NAME]) if OID_SYS_NAME in res else conn[CONF_HOST],
        serial=(to_text(res[OID_AS_SERIAL]) or None) if OID_AS_SERIAL in res else None,
    )


# ADM's SNMP v3 form only asks for a user name and ONE password, so the protocols are unknown.
# Candidates are tried from most to least likely; the first that the NAS accepts is stored.
AUTO_AUTH = ["sha", "md5"]
AUTO_PRIV = ["aes", "des", "none"]
PROBE_TIMEOUT = 2.5  # seconds per candidate while probing (worst case ~15 s when the NAS is unreachable)


async def _resolve_v3(hass: HomeAssistant, conn: dict[str, Any]) -> tuple[dict[str, Any], NasInfo]:
    """Return (connection with concrete protocols, NAS). Raises InvalidAuth / CannotConnect / NotAsustor.

    Not every agent answers a mismatching combination with an SNMP report: some stay silent. A timeout
    therefore only rules out that candidate. At the end, if at least one candidate was explicitly
    rejected the NAS is reachable and the credentials are wrong (InvalidAuth); if every candidate timed
    out the NAS is unreachable or SNMP v3 is off (CannotConnect).
    """
    auths = AUTO_AUTH if conn[CONF_AUTH_PROTOCOL] == AUTO else [conn[CONF_AUTH_PROTOCOL]]
    privs = AUTO_PRIV if conn[CONF_PRIV_PROTOCOL] == AUTO else [conn[CONF_PRIV_PROTOCOL]]
    candidates = [(a, p) for a in auths for p in privs if not (p != "none" and a == "none")]
    probing = len(candidates) > 1
    timeout, retries = (PROBE_TIMEOUT, 0) if probing else (5, 1)
    reachable = False
    for auth, priv in candidates:
        candidate = {
            **conn,
            CONF_AUTH_PROTOCOL: auth,
            CONF_PRIV_PROTOCOL: priv,
            CONF_AUTH_KEY: conn[CONF_AUTH_KEY] if auth != "none" else "",
            CONF_PRIV_KEY: conn[CONF_PRIV_KEY] if priv != "none" else "",
        }
        try:
            return candidate, await _validate(hass, candidate, timeout, retries)
        except InvalidAuth:
            reachable = True
        except CannotConnect:
            continue
    raise InvalidAuth if reachable else CannotConnect


def _is_ip(host: str) -> bool:
    try:
        ip_address(host.strip("[]"))
    except ValueError:
        return False
    return True


def _protocol_selector(options: list[str], translation_key: str) -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(
            options=options, mode=SelectSelectorMode.DROPDOWN, translation_key=translation_key
        )
    )


def _secret() -> TextSelector:
    return TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


class AsustorConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the config flow."""

    VERSION = 1

    def __init__(self) -> None:
        self._conn: dict[str, Any] = {}
        self._name: str | None = None
        self._discovered: DiscoveredNas | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> AsustorOptionsFlow:
        return AsustorOptionsFlow()

    # --- step 1: where is the NAS and which SNMP version ---------------------------
    def _address_schema(
        self, defaults: Mapping[str, Any], with_name: bool = False, with_host: bool = True
    ) -> vol.Schema:
        fields: dict[Any, Any] = {}
        if with_host:
            fields[vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, ""))] = str
        if with_name:
            fields[vol.Optional(CONF_NAME)] = str
        fields[vol.Required(CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT))] = int
        fields[
            vol.Required(CONF_SNMP_VERSION, default=defaults.get(CONF_SNMP_VERSION, SNMP_V2C))
        ] = SelectSelector(
            SelectSelectorConfig(
                options=[SNMP_V2C, SNMP_V3],
                mode=SelectSelectorMode.LIST,
                translation_key="snmp_version",
            )
        )
        return vol.Schema(fields)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._async_abort_entries_match({CONF_HOST: user_input[CONF_HOST]})
            self._name = user_input.get(CONF_NAME)
            self._conn = {k: user_input[k] for k in (CONF_HOST, CONF_PORT, CONF_SNMP_VERSION)}
            return await self._async_next_credentials()
        return self.async_show_form(
            step_id="user", data_schema=self._address_schema(user_input or {}, with_name=True)
        )

    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        """ADM announced itself on the local network."""
        nas = parse(discovery_info)
        for entry in self._async_current_entries(include_ignore=False):
            if (nas.serial and entry.unique_id == nas.serial) or entry.data[CONF_HOST] in nas.addresses:
                return self._async_update_known_nas(entry, nas)
        await self.async_set_unique_id(nas.serial or nas.host)
        self._abort_if_unique_id_configured()  # ignored by the user
        self._discovered = nas
        self.context["title_placeholders"] = {"name": nas.name}
        return await self.async_step_zeroconf_confirm()

    def _async_update_known_nas(self, entry: ConfigEntry, nas: DiscoveredNas) -> ConfigFlowResult:
        """Follow a NAS whose IP address changed, and learn where its web interface is."""
        updates = dict(nas.adm)
        host = entry.data[CONF_HOST]
        if _is_ip(host) and host not in nas.addresses:  # a host name is the user's choice: keep it
            updates[CONF_HOST] = nas.host
        changed = self.hass.config_entries.async_update_entry(entry, data={**entry.data, **updates})
        if entry.state is ConfigEntryState.SETUP_RETRY or (changed and entry.state is ConfigEntryState.LOADED):
            self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return self.async_abort(reason="already_configured")

    async def async_step_zeroconf_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        nas = self._discovered
        assert nas is not None
        if user_input is not None:
            self._name = nas.name
            self._conn = {CONF_HOST: nas.host, **user_input, **nas.adm}
            return await self._async_next_credentials()
        return self.async_show_form(
            step_id="zeroconf_confirm",
            data_schema=self._address_schema({}, with_host=False),
            description_placeholders={"name": nas.name, "model": nas.model, "host": nas.host},
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change host, port, SNMP version or credentials without removing the integration."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST]
            if host != entry.data[CONF_HOST] and any(
                e.data.get(CONF_HOST) == host for e in self._async_current_entries(include_ignore=False)
            ):
                errors["base"] = "already_configured"
            else:
                # Start from the stored credentials so the next step is pre-filled with them.
                self._conn = {
                    **entry.data,
                    **{k: user_input[k] for k in (CONF_HOST, CONF_PORT, CONF_SNMP_VERSION)},
                }
                if host != entry.data[CONF_HOST]:  # maybe another NAS: wait for its own announcement
                    self._conn.pop(CONF_ADM_PORT, None)
                    self._conn.pop(CONF_ADM_SSL, None)
                return await self._async_next_credentials()
        defaults = user_input or {**entry.data, CONF_SNMP_VERSION: entry.data.get(CONF_SNMP_VERSION, SNMP_V2C)}
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self._address_schema(defaults),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """SNMPv3 credentials were rejected."""
        self._conn = dict(entry_data)
        return await self._async_next_credentials()

    async def _async_next_credentials(self) -> ConfigFlowResult:
        if self._conn.get(CONF_SNMP_VERSION, SNMP_V2C) == SNMP_V3:
            return await self.async_step_v3()
        return await self.async_step_v2c()

    # --- step 2a: SNMP v2c community -------------------------------------------------
    async def async_step_v2c(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            conn = {**self._conn, CONF_COMMUNITY: user_input[CONF_COMMUNITY]}
            for key in (CONF_USERNAME, CONF_AUTH_PROTOCOL, CONF_AUTH_KEY, CONF_PRIV_PROTOCOL, CONF_PRIV_KEY):
                conn.pop(key, None)
            try:
                nas = await _validate(self.hass, conn)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except NotAsustor:
                errors["base"] = "not_asustor"
            else:
                self._conn = conn
                return await self._async_finish(nas)
        default = (user_input or self._conn).get(CONF_COMMUNITY, DEFAULT_COMMUNITY)
        return self.async_show_form(
            step_id="v2c",
            data_schema=vol.Schema({vol.Required(CONF_COMMUNITY, default=default): str}),
            errors=errors,
        )

    # --- step 2b: SNMP v3 user ---------------------------------------------------------
    async def async_step_v3(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """User name + password (what ADM asks for); protocols are an advanced, collapsed option."""
        errors: dict[str, str] = {}
        if user_input is not None:
            advanced = user_input.get(ADVANCED) or {}
            auth = advanced.get(CONF_AUTH_PROTOCOL, AUTO)
            priv = advanced.get(CONF_PRIV_PROTOCOL, AUTO)
            password = user_input.get(CONF_AUTH_KEY) or ""
            # ADM has a single password field: encryption reuses it unless another one is given.
            priv_key = advanced.get(CONF_PRIV_KEY) or password
            if auth == "none" and priv not in ("none", AUTO):
                errors["base"] = "priv_requires_auth"
            elif (auth != "none" and len(password) < MIN_KEY_LENGTH) or (
                priv not in ("none",) and auth != "none" and len(priv_key) < MIN_KEY_LENGTH
            ):
                errors["base"] = "key_too_short"
            else:
                conn = {
                    **self._conn,
                    CONF_USERNAME: user_input[CONF_USERNAME],
                    CONF_AUTH_PROTOCOL: auth,
                    CONF_AUTH_KEY: password,
                    CONF_PRIV_PROTOCOL: priv,
                    CONF_PRIV_KEY: priv_key,
                }
                conn.pop(CONF_COMMUNITY, None)
                try:
                    conn, nas = await _resolve_v3(self.hass, conn)
                except InvalidAuth:
                    errors["base"] = "invalid_auth"
                except CannotConnect:
                    errors["base"] = "cannot_connect"
                except NotAsustor:
                    errors["base"] = "not_asustor"
                else:
                    self._conn = conn
                    return await self._async_finish(nas)

        d = self._conn if user_input is None else {
            **user_input, **(user_input.get(ADVANCED) or {})
        }
        # Only show an encryption password that differs from the main one. A reused password must stay
        # empty, otherwise re-authentication keeps the old one after a password change. It is passed as a
        # suggested value, with an empty default, so that clearing the field really clears it.
        priv_key = d.get(CONF_PRIV_KEY, "")
        if priv_key == d.get(CONF_AUTH_KEY):
            priv_key = ""
        schema = vol.Schema(
            {
                vol.Required(CONF_USERNAME, default=d.get(CONF_USERNAME, "")): str,
                vol.Required(CONF_AUTH_KEY, default=d.get(CONF_AUTH_KEY, "")): _secret(),
                vol.Required(ADVANCED): section(
                    vol.Schema(
                        {
                            vol.Required(
                                CONF_AUTH_PROTOCOL, default=d.get(CONF_AUTH_PROTOCOL, AUTO)
                            ): _protocol_selector([AUTO, *AUTH_PROTOCOLS], "auth_protocol"),
                            vol.Required(
                                CONF_PRIV_PROTOCOL, default=d.get(CONF_PRIV_PROTOCOL, AUTO)
                            ): _protocol_selector([AUTO, *PRIV_PROTOCOLS], "priv_protocol"),
                            vol.Optional(
                                CONF_PRIV_KEY, default="", description={"suggested_value": priv_key}
                            ): _secret(),
                        }
                    ),
                    {"collapsed": True},
                ),
            }
        )
        return self.async_show_form(step_id="v3", data_schema=schema, errors=errors)

    # --- done ---------------------------------------------------------------------------
    async def _async_finish(self, nas: NasInfo) -> ConfigFlowResult:
        if self.source == SOURCE_REAUTH:
            return self.async_update_reload_and_abort(self._get_reauth_entry(), data=self._conn)
        # The serial number identifies the NAS even when its address changes.
        unique_id = nas.serial or self._conn[CONF_HOST]
        if self.source == SOURCE_RECONFIGURE:
            entry = self._get_reconfigure_entry()
            if any(
                e.unique_id == unique_id and e.entry_id != entry.entry_id
                for e in self._async_current_entries(include_ignore=False)
            ):
                return self.async_abort(reason="already_configured")
            return self.async_update_reload_and_abort(entry, unique_id=unique_id, data=self._conn)
        # The same NAS may also be waiting in the discovered devices: this flow replaces that one.
        await self.async_set_unique_id(unique_id, raise_on_progress=False)
        # Same NAS at a new address: the existing entry follows it instead of being duplicated.
        self._abort_if_unique_id_configured(
            updates={CONF_HOST: self._conn[CONF_HOST], CONF_PORT: self._conn[CONF_PORT]}
        )
        return self.async_create_entry(title=self._name or nas.name, data=self._conn)


class AsustorOptionsFlow(OptionsFlowWithReload):
    """Polling interval and tracked network interfaces (reloads the entry on save)."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        coordinator = getattr(self.config_entry, "runtime_data", None)
        stored = self.config_entry.options.get(CONF_INTERFACES)  # None = default rule

        # Without a running coordinator (NAS offline, setup retrying) the interface list is unknown:
        # the field is hidden and the stored value is left untouched instead of being overwritten.
        default_selection: list[str] | None = None
        if coordinator is not None:
            default_selection = [i["name"] for i in coordinator.data["interfaces"].values()]

        if user_input is not None:
            options: dict[str, Any] = {CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL])}
            chosen = user_input.get(CONF_INTERFACES, stored)
            # Keep following the default rule if the user did not change the displayed selection.
            if stored is None and chosen is not None and sorted(chosen) == sorted(default_selection or []):
                chosen = None
            if chosen is not None:
                options[CONF_INTERFACES] = chosen
            return self.async_create_entry(data=options)

        fields: dict[Any, Any] = {
            vol.Required(
                CONF_SCAN_INTERVAL,
                default=self.config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
            ): NumberSelector(
                NumberSelectorConfig(
                    min=MIN_SCAN_INTERVAL,
                    max=MAX_SCAN_INTERVAL,
                    step=1,
                    unit_of_measurement="s",
                    mode=NumberSelectorMode.BOX,
                )
            )
        }
        if coordinator is not None:
            available = await coordinator.async_list_interfaces()
            selected = stored if stored is not None else default_selection
            choices = sorted(set(available) | set(selected or []))
            fields[vol.Required(CONF_INTERFACES, default=selected or [])] = SelectSelector(
                SelectSelectorConfig(options=choices, multiple=True, mode=SelectSelectorMode.DROPDOWN)
            )
        return self.async_show_form(step_id="init", data_schema=vol.Schema(fields))
