"""Config flow: the HAN is found automatically (mDNS / DHCP), or added by IP address."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .pricing import DEFAULTS as PRICE_DEFAULTS, TRANSFER_TYPES, parse_day_month
from .const import DEFAULT_PREFER_SSE, DOMAIN

_LOGGER = logging.getLogger(__name__)

# Oletusarvo
DEFAULT_INTERVAL = 5


DECIMAL_KEYS = ("price_margin", "fee_energy_month", "transfer_price", "transfer_price_other",
                "electricity_tax", "fee_transfer_month", "price_low", "price_high")


def parse_decimal(value):
    """Read a number typed with either a decimal comma or a decimal point."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    try:
        return float(str(value).strip().replace(" ", "").replace(",", "."))
    except ValueError:
        return None


def format_decimal(value) -> str:
    """Show a number without a trailing .0 (7.0 -> 7, 2.5 -> 2.5)."""
    number = float(value)
    return str(int(number)) if number == int(number) else str(number)


class CannotConnect(Exception):
    """The HAN did not answer on /han."""


async def async_fetch_han_info(hass: HomeAssistant, host: str) -> dict[str, Any]:
    """Read /han, which also proves that the address is a Cozify HAN."""
    session = async_get_clientsession(hass)
    try:
        async with asyncio.timeout(5):
            resp = await session.get(f"http://{host}/han", ssl=False)
            if resp.status != 200:
                raise CannotConnect(f"HTTP {resp.status}")
            info = await resp.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise CannotConnect(str(err)) from err
    if not isinstance(info, dict):
        raise CannotConnect("unexpected answer")
    return info


def unique_id_from_info(info: dict[str, Any]) -> str | None:
    """The HAN's serial number (or MAC address) identifies it even when its IP changes."""
    serial = info.get("serial")
    if serial:
        return str(serial)
    mac = info.get("mac")
    return str(mac).lower() if mac else None


class CozifyHanConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Cozify HAN asennusvalikko."""
    VERSION = 1

    def __init__(self) -> None:
        self._host: str | None = None
        self._name: str | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Palauttaa asetusten hallinnan."""
        return CozifyOptionsFlowHandler(config_entry)

    async def async_step_user(self, user_input=None):
        """Pyydetään käyttäjältä IP-osoite."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            try:
                info = await async_fetch_han_info(self.hass, host)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            else:
                if uid := unique_id_from_info(info):
                    await self.async_set_unique_id(uid)
                    self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                return self.async_create_entry(title=f"Cozify HAN Dev ({host})", data={CONF_HOST: host})

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_HOST): str}),
            errors=errors,
        )

    async def async_step_zeroconf(self, discovery_info):
        """Found over mDNS (the HAN announces itself as Cozify-HAN-*)."""
        name = discovery_info.name.split(".")[0] or discovery_info.hostname.split(".")[0]
        return await self._async_discovered(discovery_info.host, name)

    async def async_step_dhcp(self, discovery_info):
        """Seen on the network by its DHCP host name (cozify-han-*)."""
        return await self._async_discovered(discovery_info.ip, discovery_info.hostname)

    async def _async_discovered(self, host: str, name: str):
        try:
            info = await async_fetch_han_info(self.hass, host)
        except CannotConnect:
            return self.async_abort(reason="cannot_connect")
        uid = unique_id_from_info(info) or name.lower()
        await self.async_set_unique_id(uid)
        # Already added: follow a changed IP address instead of asking again.
        self._abort_if_unique_id_configured(updates={CONF_HOST: host})
        # Added before 1.4.0 (no unique id yet): recognise it by its address.
        for entry in self._async_current_entries(include_ignore=False):
            if entry.unique_id is None and entry.data.get(CONF_HOST) == host:
                self.hass.config_entries.async_update_entry(entry, unique_id=uid)
                return self.async_abort(reason="already_configured")
        self._host = host
        self._name = info.get("hostname") or name
        self.context["title_placeholders"] = {"name": self._name}
        return await self.async_step_discovery_confirm()

    async def async_step_discovery_confirm(self, user_input=None):
        """Ask once before adding a discovered HAN."""
        if user_input is not None:
            return self.async_create_entry(
                title=f"Cozify HAN Dev ({self._host})", data={CONF_HOST: self._host})
        self._set_confirm_only()
        return self.async_show_form(
            step_id="discovery_confirm",
            description_placeholders={"name": self._name, "host": self._host},
        )


class CozifyOptionsFlowHandler(config_entries.OptionsFlow):
    """Käsittelee integraation asetusten muuttamista."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Alustetaan asetusten hallinta."""
        super().__init__()

    async def async_step_init(self, user_input=None):
        """Choose what to change: the integration itself, or price and tariffs."""
        return self.async_show_menu(step_id="init", menu_options=["general", "pricing"])

    def _save(self, user_input):
        # each step changes its own settings and keeps the others
        return self.async_create_entry(title="", data={**self.config_entry.options, **user_input})

    async def async_step_pricing(self, user_input=None):
        """Margin, transfer tariff, tax and fees: what the HAN's price does not include."""
        errors = {}
        if user_input is not None:
            user_input = dict(user_input)
            # decimals are typed as text so both "," (Finnish/Swedish keyboards) and "." work
            for key in DECIMAL_KEYS:
                if key in user_input:
                    number = parse_decimal(user_input[key])
                    if number is None or number < 0:
                        errors[key] = "invalid_number"
                    else:
                        user_input[key] = number
            for key in ("transfer_winter_start", "transfer_winter_end"):
                try:
                    parse_day_month(user_input[key])
                except (ValueError, TypeError, KeyError):
                    errors[key] = "invalid_date"
            if not errors and user_input.get("price_low", 0) >= user_input.get("price_high", 0):
                errors["price_high"] = "low_not_below_high"
            if not errors:
                return self._save(user_input)
        o = {**PRICE_DEFAULTS, **{k: v for k, v in self.config_entry.options.items() if k in PRICE_DEFAULTS},
             **(user_input or {})}

        def price(maximum=100):
            return selector.TextSelector(selector.TextSelectorConfig(
                type=selector.TextSelectorType.TEXT, autocomplete="off"))

        def shown(key):
            value = o[key]
            return value if isinstance(value, str) else format_decimal(value)

        def hour():
            return selector.NumberSelector(selector.NumberSelectorConfig(
                min=0, max=24, step=1, mode=selector.NumberSelectorMode.BOX))

        return self.async_show_form(step_id="pricing", errors=errors, data_schema=vol.Schema({
            vol.Optional("price_margin", default=shown("price_margin")): price(),
            vol.Optional("fee_energy_month", default=shown("fee_energy_month")): price(1000),
            vol.Optional("transfer_type", default=o["transfer_type"]): selector.SelectSelector(
                selector.SelectSelectorConfig(options=TRANSFER_TYPES, translation_key="transfer_type",
                                              mode=selector.SelectSelectorMode.DROPDOWN)),
            vol.Optional("transfer_price", default=shown("transfer_price")): price(),
            vol.Optional("transfer_price_other", default=shown("transfer_price_other")): price(),
            vol.Optional("transfer_day_start", default=o["transfer_day_start"]): hour(),
            vol.Optional("transfer_day_end", default=o["transfer_day_end"]): hour(),
            vol.Optional("transfer_winter_start", default=o["transfer_winter_start"]): str,
            vol.Optional("transfer_winter_end", default=o["transfer_winter_end"]): str,
            vol.Optional("electricity_tax", default=shown("electricity_tax")): price(),
            vol.Optional("fee_transfer_month", default=shown("fee_transfer_month")): price(1000),
            vol.Optional("cheap_hours", default=o["cheap_hours"]): selector.NumberSelector(
                selector.NumberSelectorConfig(min=1, max=23, step=1, mode=selector.NumberSelectorMode.BOX)),
            vol.Optional("price_low", default=shown("price_low")): price(1000),
            vol.Optional("price_high", default=shown("price_high")): price(1000),
        }))

    async def async_step_general(self, user_input=None):
        """Update interval, live stream and appliance learning."""
        if user_input is not None:
            return self._save(user_input)

        opts = self.config_entry.options
        current_interval = opts.get("update_interval", DEFAULT_INTERVAL)

        return self.async_show_form(
            step_id="general",
            data_schema=vol.Schema({
                vol.Optional(
                    "update_interval",
                    default=current_interval
                ): vol.All(vol.Coerce(int), vol.Range(min=5, max=60)),
                vol.Optional(
                    "prefer_sse",
                    default=opts.get("prefer_sse", DEFAULT_PREFER_SSE)
                ): bool,
                vol.Optional(
                    "appliance_learning",
                    default=opts.get("appliance_learning", False)
                ): bool,
                vol.Optional(
                    "appliance_mask_entities",
                    default=opts.get("appliance_mask_entities", [])
                ): selector.EntitySelector(selector.EntitySelectorConfig(multiple=True)),
                vol.Optional(
                    "appliance_context_entities",
                    default=opts.get("appliance_context_entities", [])
                ): selector.EntitySelector(selector.EntitySelectorConfig(multiple=True)),
                vol.Optional(
                    "appliance_auto_hints",
                    default=opts.get("appliance_auto_hints", True)
                ): bool,
                vol.Optional(
                    "appliance_exclude_areas",
                    default=opts.get("appliance_exclude_areas", [])
                ): selector.AreaSelector(selector.AreaSelectorConfig(multiple=True)),
                vol.Optional(
                    "appliance_exclude_entities",
                    default=opts.get("appliance_exclude_entities", [])
                ): selector.EntitySelector(selector.EntitySelectorConfig(multiple=True)),
            })
        )
