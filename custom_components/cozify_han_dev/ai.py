"""Optional help from the user's own AI Task (a Home Assistant AI service).

Off unless the user picks an AI Task entity. When it is on, the words the user wrote about an
appliance (its name, brand and model, and the free text) are sent to that service, and it answers
with what kind of appliance it is, when it is used and how long it runs. The answer is checked
here and only fills what the built-in word list did not understand; it never overrides it. If the
service fails or answers badly, nothing changes. Nothing else leaves Home Assistant: no readings,
no names of rooms, no addresses.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any

from .describe import _words

_LOGGER = logging.getLogger(__name__)

AI_TASK = True                      # tools/make_production.py sets this to False for the production build
LM_URL = "language_model_url"       # option: base URL of an OpenAI-compatible server (llama-server, Ollama); empty = off
LM_NAME = "language_model_name"     # option: model name sent in the request (Ollama needs it)
AI_ENTITY = "ai_task_entity"        # option: an ai_task.* entity id, empty = off
TIMEOUT_S = 40
MAX_TEXT = 600


def _instructions(name: str, model: str, text: str) -> str:
    return (
        "A household electricity appliance is described by its owner. Answer only from what is written; "
        "if something is not written, leave it out. Never guess a brand or a model.\n"
        f"Name: {name[:80]}\nBrand and model: {model[:80]}\nDescription: {text[:MAX_TEXT]}")


def _structure() -> dict:
    kinds = list((_words().get("kinds") or {}))
    return {
        "kind": {"description": "The kind of appliance, one of the listed ones; leave out if none fits.",
                 "required": False, "selector": {"select": {"options": kinds}}},
        "when": {"description": "When it is mostly used: night or day; leave out if not written.",
                 "required": False, "selector": {"select": {"options": ["night", "day"]}}},
        "minutes_min": {"description": "Shortest run in minutes, if written.", "required": False,
                        "selector": {"number": {"min": 1, "max": 1440}}},
        "minutes_max": {"description": "Longest run in minutes, if written.", "required": False,
                        "selector": {"number": {"min": 1, "max": 1440}}},
    }


def clean(data: Any) -> dict:
    """Keep only what is valid: a known kind, night or day, and a sane time span in minutes."""
    out: dict = {}
    if not isinstance(data, dict):
        return out
    if data.get("kind") in (_words().get("kinds") or {}):
        out["kind"] = data["kind"]
    if data.get("when") in ("night", "day"):
        out["when"] = data["when"]
    try:
        lo, hi = float(data.get("minutes_min")), float(data.get("minutes_max") or data.get("minutes_min"))
    except (TypeError, ValueError):
        return out
    if 1 <= lo <= hi <= 1440:
        out["minutes"] = [lo, hi]
    return out


# The own small model (docs/MODEL_HANDOVER.md): one user message, instruction and input joined by a blank line.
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


async def async_understand(hass, entity_id: str | None, name: str, model: str, text: str,
                           lm_url: str | None = None, lm_name: str | None = None) -> dict:
    """What the AI Task, or else the own language model, made of the description, checked;
    {} when off, failed or nothing useful."""
    if not entity_id and lm_url and (text or model):
        return (await async_language_model(hass, lm_url, lm_name or "", " ".join(x for x in (name, model, text) if x)))[0]
    if not entity_id or not (text or model):
        return {}
    try:
        async with asyncio.timeout(TIMEOUT_S):
            result = await hass.services.async_call(
                "ai_task", "generate_data",
                {"entity_id": entity_id, "task_name": "Cozify HAN appliance",
                 "instructions": _instructions(name or "", model or "", text or ""), "structure": _structure()},
                blocking=True, return_response=True)
    except Exception as err:        # a service that is missing, slow or wrong must never break the flow
        _LOGGER.debug("AI Task did not answer: %s", err)
        return {}
    return clean((result or {}).get("data"))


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
