"""Development only: the own small language model (docs/MODEL_HANDOVER.md), an optional helper in the dev copy.

Not part of the production build (tools/make_production.py leaves this file out and strips the lines that
call it). A local server that speaks the OpenAI format (llama-server, Ollama) turns the words the user wrote
about an appliance into a checked profile. Used only when no AI Task is picked.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time

from .ai import clean

_LOGGER = logging.getLogger(__name__)

LM_URL = "language_model_url"       # option: base URL of an OpenAI-compatible server (llama-server, Ollama); empty = off
LM_NAME = "language_model_name"     # option: model name sent in the request (Ollama needs it)

# One user message: instruction and input joined by a blank line. The instruction is the one the model was trained on.
LM_INSTRUCTION = (
    "Du gör om en användares fria beskrivning av en hushållsapparat till JSON. Svara ENBART med ett JSON-objekt med "
    "exakt dessa fält: category (en av: sauna, ev_charger, coffee_machine, dishwasher, washing_machine, "
    "tumble_dryer, fridge, freezer, oven, hob, microwave, heat_pump, kettle, toaster, water_heater, other), brand, "
    "model, power_w, phases, typical_minutes. Använd null för allt som inte står i texten. Gissa aldrig effekt, eller "
    "faser. brand är tillverkaren och model är modellbeteckningen, kopierade precis som de står i texten. power_w är "
    "watt som heltal: räkna om från kW när texten anger kW.")
LM_KINDS = {            # the model's categories -> the kinds of nilm/library/words.json
    "sauna": "sauna_heater", "ev_charger": "ev_charger_3ph", "dishwasher": "dishwasher_heat",
    "washing_machine": "washer_heat", "tumble_dryer": "dryer", "fridge": "fridge", "freezer": "fridge",
    "oven": "oven", "hob": "stove_plate", "microwave": "microwave", "heat_pump": "heatpump_compressor",
    "kettle": "kettle", "water_heater": "water_heater_3ph"}
LM_TIMEOUT_S = 90
LM_MAX_TEXT = 400


def parse_profile(answer: str) -> dict:
    """The model's one-line JSON, checked: only a known kind and a sane run length are kept."""
    try:
        data = json.loads((answer or "").strip().split("\n")[0].split("<|im_end|>")[0])
    except ValueError:
        return {}
    if not isinstance(data, dict):
        return {}
    out = {}
    kind = LM_KINDS.get(data.get("category"))
    if kind:
        out["kind"] = kind
    minutes = data.get("typical_minutes")
    if isinstance(minutes, int) and not isinstance(minutes, bool) and 1 <= minutes <= 1440:
        out["minutes_min"] = out["minutes_max"] = minutes
    return clean(out)


async def _post(hass, url: str, name: str, content: str) -> str:
    from homeassistant.helpers.aiohttp_client import async_get_clientsession
    body = {"model": name or "", "messages": [{"role": "user", "content": content}], "temperature": 0,
            "max_tokens": 160, "stop": ["\n", "<|im_end|>"], "stream": False}
    async with asyncio.timeout(LM_TIMEOUT_S):
        resp = await async_get_clientsession(hass).post(url.rstrip("/") + "/v1/chat/completions", json=body)
        resp.raise_for_status()
        data = await resp.json()
    return (data["choices"][0]["message"]["content"] or "").strip()


async def async_language_model(hass, url: str, name: str, text: str) -> tuple[dict, str, float]:
    """(checked profile, raw answer, seconds). The profile is {} when the server fails or answers badly."""
    started = time.monotonic()
    try:
        raw = await _post(hass, url, name, f"{LM_INSTRUCTION}\n\n{(text or '')[:LM_MAX_TEXT]}")
    except Exception as err:        # unreachable, slow or wrong: nothing changes
        _LOGGER.debug("Language model did not answer: %s", err)
        return {}, "", time.monotonic() - started
    return parse_profile(raw), raw, time.monotonic() - started



async def async_understand_local(hass, options, name: str, model: str, text: str) -> dict:
    """What the own language model made of the description, checked; {} when off, failed or nothing useful."""
    url = options.get(LM_URL)
    if not url or not (text or model):
        return {}
    return (await async_language_model(hass, url, options.get(LM_NAME) or "", " ".join(x for x in (name, model, text) if x)))[0]


async def async_register_service(hass) -> None:
    """cozify_han_dev.test_language_model: one profile request to the server, with the answer and the time taken."""
    import voluptuous as vol
    from homeassistant.core import SupportsResponse

    async def _test(call):
        url, name = call.data.get("url") or "", call.data.get("name") or ""
        got, raw, secs = await async_language_model(hass, url, name, call.data["text"])
        return {"ok": bool(raw), "seconds": round(secs, 1), "answer": raw, "understood": got}

    if not hass.services.has_service("cozify_han_dev", "test_language_model"):
        hass.services.async_register(
            "cozify_han_dev", "test_language_model", _test,
            vol.Schema({vol.Required("url"): str, vol.Optional("name", default=""): str,
                        vol.Optional("text", default="Mikrovågsugn, Bosch FFL023MS2, en fas, ungefär 1,2 kw."): str}),
            supports_response=SupportsResponse.ONLY)
