"""Home Assistant glue for the appliance learning engine (opt-in, local only)."""
from __future__ import annotations

import logging
import time

import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.helpers.event import async_track_state_change_event

from .const import DOMAIN
from .nilm import Model, NilmEngine, Store

_LOGGER = logging.getLogger(__name__)

EVENT_UNKNOWN = f"{DOMAIN}_unknown_appliance"
EVENT_DETECTED = f"{DOMAIN}_appliance_detected"
CHARGING_STATES = {"charging", "on", "true"}

def _now() -> float:
    return time.time()


SERVICE_LABEL = vol.Schema({
    vol.Required("cycle_id"): vol.Coerce(int),
    vol.Required("name"): str,
    vol.Optional("category", default="other"): str,
})
SERVICE_IGNORE = vol.Schema({vol.Required("cycle_id"): vol.Coerce(int)})


class NilmRuntime:
    """Owns the engine for one config entry."""

    def __init__(self, hass: HomeAssistant, entry, store: Store, model: Model | None = None):
        self.hass = hass
        self.entry = entry
        self.store = store
        self._mask_open: dict[str, float] = {}
        self._mask_spans: list[tuple[float, float]] = []
        self.engine = NilmEngine(store, mask_pred=self._masked, model=model)
        self.last: dict | None = None
        self.listeners: list = []     # sensors to refresh
        self._unsub: list = []

    # --- masking of loads we already know (e.g. EV chargers) --------------
    def _masked(self, ts: float) -> bool:
        if self._mask_open and min(self._mask_open.values()) <= ts:
            return True
        return any(a <= ts <= b for a, b in self._mask_spans[-200:])

    @callback
    def _on_mask(self, event) -> None:
        eid = event.data["entity_id"]
        new = event.data.get("new_state")
        on = new is not None and str(new.state).lower() in CHARGING_STATES
        now = _now()
        if on and eid not in self._mask_open:
            self._mask_open[eid] = now - 60
        elif not on and eid in self._mask_open:
            self._mask_spans.append((self._mask_open.pop(eid), now + 60))

    @callback
    def _on_context(self, event) -> None:
        new = event.data.get("new_state")
        old = event.data.get("old_state")
        if new is None or (old is not None and old.state == new.state):
            return
        self.hass.async_add_executor_job(
            self.store.add_context, _now(), event.data["entity_id"], str(new.state))

    # --- data in ---------------------------------------------------------
    async def async_process(self, data: dict) -> None:
        rt = (data or {}).get("realtime") or {}
        try:
            pi, pe, r = rt.get("pi") or rt.get("p"), rt.get("pe") or [0, 0, 0, 0], rt.get("r")
            p = [float(pi[i]) - float(pe[i] if len(pe) > i else 0) for i in (1, 2, 3)]
            q = [float(r[i]) for i in (1, 2, 3)] if r and len(r) > 3 else None
        except (TypeError, ValueError, IndexError):
            return
        results = await self.hass.async_add_executor_job(self.engine.feed, _now(), p, q)
        for res in results:
            payload = {
                "cycle_id": res.cycle_id,
                "power_w": round(res.cycle.total_w),
                "duration_s": round(res.cycle.duration or 0),
                "phases": res.cycle.n_phases,
                "label": res.label,
                "score": round(res.score, 2),
                "alternatives": [{"name": s.name, "score": round(v, 2)} for s, v in res.alternatives],
            }
            if res.label == "masked":
                continue
            self.last = payload
            self.hass.bus.async_fire(EVENT_DETECTED if res.label else EVENT_UNKNOWN, payload)
        if results:
            for ent in self.listeners:
                ent.async_write_ha_state()

    # --- lifecycle -----------------------------------------------------
    def start(self) -> None:
        mask = list(self.entry.options.get("appliance_mask_entities") or [])
        ctx = list(self.entry.options.get("appliance_context_entities") or [])
        if mask:
            self._unsub.append(async_track_state_change_event(self.hass, mask, self._on_mask))
            for eid in mask:
                st = self.hass.states.get(eid)
                if st is not None and str(st.state).lower() in CHARGING_STATES:
                    self._mask_open[eid] = _now() - 60
        if ctx:
            self._unsub.append(async_track_state_change_event(self.hass, ctx, self._on_context))

    async def async_stop(self) -> None:
        for u in self._unsub:
            u()
        self._unsub.clear()
        await self.hass.async_add_executor_job(self.store.close)


MODEL_FILE = f"{DOMAIN}_appliance_model.json"


def _load_model(path: str) -> Model | None:
    """Load the trained model if the user has put one in the config folder."""
    try:
        m = Model.load(path)
    except FileNotFoundError:
        return None
    except Exception as err:  # bad file must never break the integration
        _LOGGER.warning("Ignoring appliance model %s: %s", path, err)
        return None
    _LOGGER.info("Loaded appliance model (%s classes)", len(m.classes))
    return m


async def async_setup_nilm(hass: HomeAssistant, entry) -> NilmRuntime | None:
    if not entry.options.get("appliance_learning", False):
        return None
    path = hass.config.path(f".storage/{DOMAIN}_appliances.db")
    store = await hass.async_add_executor_job(Store, path)
    model = await hass.async_add_executor_job(_load_model, hass.config.path(MODEL_FILE))
    # Building the engine reads the seed library and the local database: keep it off the event loop.
    rt = await hass.async_add_executor_job(NilmRuntime, hass, entry, store, model)
    rt.start()
    hass.data.setdefault(DOMAIN, {})[f"nilm_{entry.entry_id}"] = rt

    async def _label(call: ServiceCall) -> None:
        await hass.async_add_executor_job(
            rt.engine.label, call.data["cycle_id"], call.data["name"], call.data["category"])
        for ent in rt.listeners:
            ent.async_write_ha_state()

    async def _ignore(call: ServiceCall) -> None:
        await hass.async_add_executor_job(store.ignore, call.data["cycle_id"])
        for ent in rt.listeners:
            ent.async_write_ha_state()

    if not hass.services.has_service(DOMAIN, "label_cycle"):
        hass.services.async_register(DOMAIN, "label_cycle", _label, SERVICE_LABEL)
        hass.services.async_register(DOMAIN, "ignore_cycle", _ignore, SERVICE_IGNORE)
    return rt
