"""What may be shared between users about the appliances: brand, model and type, nothing else.

"Harvia, Kivi PI70, electric sauna heater". Never the user's own name for an appliance, the free
text, rooms, times or readings: those are written for the user's own home. Only a brand and model
that the shipped catalogue knows are listed, in the catalogue's own spelling, so a typed text can
never carry anything private along. What is typed but not known is only counted.
"""
from __future__ import annotations

from typing import Any

from .nilm.signatures import find_model, load_models

TYPE_NAMES = {          # the catalogue's kind -> a plain English type
    "sauna": "electric sauna heater", "ev": "EV charger", "air_heat_pump": "air heat pump",
    "coffee_machine": "coffee machine", "dishwasher": "dishwasher", "dryer": "tumble dryer",
    "fridge": "refrigerator", "freezer": "freezer", "hob": "hob", "microwave": "microwave oven",
    "oven": "oven", "washer": "washing machine",
}


def shared_appliances(options: dict[str, Any]) -> dict:
    """{"appliances": [{"brand", "model", "type"}], "not_in_catalogue": n}: from the household answers and
    from the appliances described in the user's own words."""
    from .describe import DESCRIBED, _all, understand
    from .household import MODELS

    found: dict[tuple, dict] = {}
    unknown = 0

    def add(entry: dict) -> None:
        found[(entry["brand"], entry["model"])] = {
            "brand": entry["brand"], "model": entry["model"], "type": TYPE_NAMES.get(entry.get("kind"), "appliance")}

    for kind, typed in (options.get(MODELS) or {}).items():
        if not typed:
            continue
        entry = find_model(kind, typed)
        add(entry) if entry else None
        unknown += entry is None
    for item in options.get(DESCRIBED) or []:
        entry = understand(item.get("name") or "", _all(item), item.get("ai"))["model"]
        if entry:
            add(entry)
        elif (item.get("model") or "").strip():
            unknown += 1
    return {"appliances": sorted(found.values(), key=lambda a: (a["brand"], a["model"])), "not_in_catalogue": unknown}


async def async_register_service(hass) -> None:
    """cozify_han_dev.export_shared: the list above for one Cozify HAN, to copy or to send on."""
    import voluptuous as vol
    from homeassistant.core import SupportsResponse

    from .const import DOMAIN

    async def _export(call):
        entries = hass.config_entries.async_entries(DOMAIN)
        wanted = call.data.get("entry_id")
        entry = next((e for e in entries if wanted in (None, e.entry_id)), None)
        return shared_appliances(dict(entry.options)) if entry else {"appliances": [], "not_in_catalogue": 0}

    if not hass.services.has_service(DOMAIN, "export_shared"):
        hass.services.async_register(DOMAIN, "export_shared", _export,
                                     vol.Schema({vol.Optional("entry_id"): str}), supports_response=SupportsResponse.ONLY)
