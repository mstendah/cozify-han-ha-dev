"""Home Assistant glue for the appliance learning engine (opt-in, local only)."""
from __future__ import annotations

import logging
import time
from collections import Counter
from datetime import datetime, timedelta
from functools import partial

import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .nilm import Model, NilmEngine, Store
from .nilm.history import context_changes, context_state, on_spans, resample, to_float

_LOGGER = logging.getLogger(__name__)

EVENT_UNKNOWN = f"{DOMAIN}_unknown_appliance"
EVENT_DETECTED = f"{DOMAIN}_appliance_detected"
CHARGING_STATES = {"charging", "on", "true"}
HOLD_S = 300   # a named appliance counts as running this long after its last cycle

def _now() -> float:
    return time.time()


SERVICE_LABEL = vol.Schema({
    vol.Required("cycle_id"): vol.Coerce(int),
    vol.Required("name"): str,
    vol.Optional("category", default="other"): str,
})
SERVICE_IGNORE = vol.Schema({vol.Required("cycle_id"): vol.Coerce(int)})
SERVICE_HISTORY = vol.Schema({
    vol.Optional("days", default=7): vol.All(vol.Coerce(int), vol.Range(min=1, max=30)),
    vol.Optional("phase_entities"): vol.All(cv.entity_ids, vol.Length(min=3, max=3)),
})


class NilmRuntime:
    """Owns the engine for one config entry."""

    def __init__(self, hass: HomeAssistant, entry, store: Store, model: Model | None = None):
        self.hass = hass
        self.entry = entry
        self.store = store
        self._mask_open: dict[str, float] = {}
        self._mask_spans: list[tuple[float, float]] = []
        self.engine = NilmEngine(store, mask_pred=self._masked, model=model)
        # name earlier unknown cycles that match the user's own signatures
        self.engine.reclassify()
        self.last: dict | None = None
        self.listeners: list = []     # sensors to refresh
        self._unsub: list = []
        self._replaying = False
        # Per named appliance: latest cycle and energy today (for the appliance entities)
        self.seen: dict[str, dict] = store.last_by_label()
        self.energy_today: dict[str, float] = {}
        self._energy_day: str | None = None
        self.refresh_energy()
        self.on_new_appliance = None   # set by the binary_sensor platform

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
        s_new = context_state(new.state if new is not None else None)
        s_old = context_state(old.state if old is not None else None)
        # power sensors count as on/off, so their constant small changes are not hints
        if s_new is None or s_new == s_old:
            return
        self.hass.async_add_executor_job(
            self.store.add_context, _now(), event.data["entity_id"], s_new)

    # --- named appliances ------------------------------------------------------
    def appliances(self) -> dict[str, str]:
        """Appliances the user has named: name -> category."""
        out: dict[str, str] = {}
        for sig in self.engine.library.sigs:
            if sig.source == "personal":
                out.setdefault(sig.name, sig.category)
        return out

    def running(self, name: str, now: float | None = None) -> bool:
        """On while a matching on-step is open, and for HOLD_S after its last cycle.

        The hold keeps pulsing loads (a sauna or a heater switching every minute) on
        between pulses instead of flickering.
        """
        now = now or _now()
        last = self.seen.get(name)
        if last and now - last["end"] < HOLD_S:
            return True
        for ev, sig, sc in self.engine.active_estimates():
            if sig is not None and sig.source == "personal" and sig.name == name and sc >= 0.55:
                return True
        return False

    def refresh_energy(self) -> None:
        """Energy today per named appliance (run in the executor)."""
        midnight = dt_util.start_of_local_day().timestamp()
        self.energy_today = {k: round(v / 1000.0, 3) for k, v in self.store.energy_by_label(midnight).items()}
        self._energy_day = dt_util.now().date().isoformat()

    async def async_appliances_changed(self) -> None:
        """After labelling: refresh entities and add one for a new name."""
        self.seen = await self.hass.async_add_executor_job(self.store.last_by_label)
        await self.hass.async_add_executor_job(self.refresh_energy)
        if self.on_new_appliance:
            self.on_new_appliance()
        for ent in self.listeners:
            ent.async_write_ha_state()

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
            if res.label and res.status in ("auto", "labelled"):
                self.seen[res.label] = {"start": res.cycle.start, "end": res.cycle.end or _now(),
                                        "power_w": round(res.cycle.total_w)}
            self.last = payload
            self.hass.bus.async_fire(EVENT_DETECTED if res.label else EVENT_UNKNOWN, payload)
        if results or self._energy_day != dt_util.now().date().isoformat():
            await self.hass.async_add_executor_job(self.refresh_energy)
        if results:
            for ent in self.listeners:
                ent.async_write_ha_state()

    # --- learning from recorded history ------------------------------------
    def _own_entity(self, key: str, idx: int) -> str | None:
        return er.async_get(self.hass).async_get_entity_id(
            "sensor", DOMAIN, f"{self.entry.entry_id}_{key}_{idx}")

    async def _async_states(self, start: datetime, end: datetime, entity_ids: list[str]):
        from homeassistant.components.recorder import get_instance, history

        return await get_instance(self.hass).async_add_executor_job(partial(
            history.get_significant_states, self.hass, start, end, entity_ids,
            include_start_time_state=True, significant_changes_only=False,
            minimal_response=True, no_attributes=True))

    async def async_learn_from_history(self, days: int = 7,
                                       phase_entities: list[str] | None = None) -> dict:
        """Replay recorded history through the engine to find past appliance cycles.

        Runs in the background, stores what it finds like live detection does, and
        fires no events, so no notifications are sent for old cycles.
        """
        if self._replaying:
            raise HomeAssistantError("Learning from history is already running")
        if phase_entities:
            power, export, reactive = list(phase_entities), [], []
        else:
            power = [self._own_entity("pi", i) for i in (1, 2, 3)]
            export = [self._own_entity("pe", i) for i in (1, 2, 3)]
            reactive = [self._own_entity("r", i) for i in (1, 2, 3)]
            export = export if all(export) else []
            reactive = reactive if all(reactive) else []
        if not all(power):
            raise HomeAssistantError("Could not find the power sensors for L1-L3")
        mask = list(self.entry.options.get("appliance_mask_entities") or [])
        ctx = list(self.entry.options.get("appliance_context_entities") or [])
        step = float(self.entry.options.get("update_interval", 10))
        end = dt_util.utcnow()
        start = end - timedelta(days=days)
        self._replaying = True
        summary: Counter = Counter()
        try:
            # Small entities first: when the EV charged, and when hint devices changed.
            spans: list[tuple[float, float]] = []
            if mask or ctx:
                small = await self._async_states(start, end, mask + ctx)
                spans, hints = await self.hass.async_add_executor_job(
                    self._prepare_small, small, mask, ctx, end.timestamp())
                summary["hints"] = hints
            engine = await self.hass.async_add_executor_job(self._history_engine, spans)
            # Power one day at a time, to keep memory low on small machines.
            chunk_start = start
            while chunk_start < end:
                chunk_end = min(chunk_start + timedelta(days=1), end)
                states = await self._async_states(chunk_start, chunk_end, power + export + reactive)
                await self.hass.async_add_executor_job(
                    self._replay_chunk, engine, states, power, export, reactive,
                    chunk_start.timestamp(), chunk_end.timestamp(), step, summary)
                chunk_start = chunk_end
        finally:
            self._replaying = False
        for ent in self.listeners:
            ent.async_write_ha_state()
        result = {
            "days": days,
            "from": start.isoformat(),
            "to": end.isoformat(),
            "cycles_found": summary["cycles"],
            "unknown": summary["new"],
            "with_suggestion": summary["suggested"],
            "recognised": summary["auto"],
            "masked": summary["masked"],
            "already_known": summary["duplicates"],
            "hint_changes": summary["hints"],
        }
        _LOGGER.info("Learned from history: %s", result)
        return result

    @staticmethod
    def _points(items) -> list[tuple[float, str]]:
        out = []
        for it in items or []:
            if isinstance(it, dict):
                state, lc = it.get("state"), it.get("last_changed")
                if isinstance(lc, (int, float)):
                    ts = float(lc)
                else:
                    parsed = dt_util.parse_datetime(str(lc)) if lc is not None else None
                    if parsed is None:
                        continue
                    ts = parsed.timestamp()
            else:
                state, ts = it.state, it.last_changed.timestamp()
            out.append((ts, state))
        return out

    def _prepare_small(self, states, mask, ctx, end_ts):
        spans: list[tuple[float, float]] = []
        for eid in mask:
            spans += on_spans(self._points(states.get(eid)), CHARGING_STATES, end_ts)
        rows = []
        for eid in ctx:
            rows += [(ts, eid, s) for ts, s in context_changes(self._points(states.get(eid)))]
        added = self.store.add_context_many(rows) if rows else 0
        return spans, added

    def _history_engine(self, spans):
        engine = NilmEngine(self.store, library=self.engine.library,
                            mask_pred=lambda ts: any(a <= ts <= b for a, b in spans),
                            model=self.engine.model)
        engine.skip_existing = True
        return engine

    def _replay_chunk(self, engine, states, power, export, reactive, start, end, step, summary):
        def series(eid):
            return [(ts, to_float(s)) for ts, s in self._points(states.get(eid))]

        found = 0
        for ts, p, q in resample([series(e) for e in power], start, end, step,
                                 [series(e) for e in export] or None,
                                 [series(e) for e in reactive] or None):
            summary["samples"] += 1
            for res in engine.feed(ts, p, q):
                found += 1
                summary[res.status] += 1
                if res.source == "context":
                    summary["suggested"] += 1
        summary["cycles"] += found
        # cycles not stored again because live detection or an earlier run already has them
        summary["duplicates"] = engine.skipped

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

    # The services are registered once but the runtime is replaced every time the
    # entry reloads (e.g. after changing options), so look it up at call time.
    def _runtime() -> NilmRuntime:
        runtimes = [v for k, v in hass.data.get(DOMAIN, {}).items() if k.startswith("nilm_")]
        if not runtimes:
            raise HomeAssistantError("Appliance learning is not turned on")
        return runtimes[-1]

    async def _label(call: ServiceCall) -> None:
        cur = _runtime()
        await hass.async_add_executor_job(
            cur.engine.label, call.data["cycle_id"], call.data["name"], call.data["category"])
        await cur.async_appliances_changed()

    async def _ignore(call: ServiceCall) -> None:
        cur = _runtime()
        await hass.async_add_executor_job(cur.store.ignore, call.data["cycle_id"])
        for ent in cur.listeners:
            ent.async_write_ha_state()

    async def _history(call: ServiceCall) -> ServiceResponse:
        return await _runtime().async_learn_from_history(
            call.data["days"], call.data.get("phase_entities"))

    if not hass.services.has_service(DOMAIN, "label_cycle"):
        hass.services.async_register(DOMAIN, "label_cycle", _label, SERVICE_LABEL)
        hass.services.async_register(DOMAIN, "ignore_cycle", _ignore, SERVICE_IGNORE)
    if not hass.services.has_service(DOMAIN, "learn_from_history"):
        hass.services.async_register(DOMAIN, "learn_from_history", _history, SERVICE_HISTORY,
                                     supports_response=SupportsResponse.OPTIONAL)
    return rt
