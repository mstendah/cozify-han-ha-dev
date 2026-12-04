"""Ties detector, pairing, matching and store together."""
from __future__ import annotations

import logging
from itertools import combinations
from dataclasses import dataclass

from .detector import Event, StepDetector
from .model import Model
from .signatures import Cycle, Library, Signature
from .store import Store, signature_id

_LOGGER = logging.getLogger(__name__)

MODEL_CONFIDENT = 0.6   # the trained model must be at least this sure to override the rules
CONFIDENT = 0.55        # at or above: auto-labelled
MAX_OPEN_S = 12 * 3600  # an unmatched on-step older than this is dropped
STAGGER_S = 60          # on-steps this close together may belong to one 3-phase load
PAIR_TOL = 0.2          # relative tolerance for pairing on and off steps


@dataclass
class Result:
    cycle_id: int
    cycle: Cycle
    sig: Signature | None
    score: float
    label: str | None
    alternatives: list[tuple[Signature, float]]
    status: str = "new"            # new / auto / masked
    source: str | None = None      # where the label came from (auto:seed, auto:personal, auto:model, context)


class NilmEngine:
    def __init__(self, store: Store, library: Library | None = None, threshold_w: float = 80.0,
                 mask_pred=None, model: Model | None = None):
        self.store = store
        self.library = library or Library.load_seed()
        self.detector = StepDetector(threshold_w=threshold_w)
        self.open: list[Event] = []
        self.model = model
        self.mask_pred = mask_pred          # callable(ts) -> bool, true while a known load runs (EV)
        self.skip_existing = False          # history replay: do not store a cycle twice
        self.skipped = 0                    # cycles not stored because they already were
        self.refresh_personal()

    def refresh_personal(self) -> None:
        personal = self.store.personal_signatures()
        self.library.sigs = [s for s in self.library.sigs if s.source != "personal"] + personal

    # ------------------------------------------------------------------
    def feed(self, ts: float, p: list[float], q: list[float] | None = None) -> list[Result]:
        results: list[Result] = []
        for ev in self.detector.feed(ts, p, q):
            r = self._handle(ev)
            if r:
                results.append(r)
        self.open = [e for e in self.open if ts - e.ts < MAX_OPEN_S]
        return results

    def _pairs(self, on: Event, off: Event) -> bool:
        for a, b in zip(on.dp, off.dp):
            if abs(a) < 1 and abs(b) < 1:
                continue
            if abs(a + b) > max(40.0, PAIR_TOL * max(abs(a), abs(b))):
                return False
        return True

    def _handle(self, ev: Event) -> Result | None:
        if ev.is_on:
            self.open.append(ev)
            return None
        # off-step: find the most recent open on-step that it undoes
        for i in range(len(self.open) - 1, -1, -1):
            if self._pairs(self.open[i], ev):
                on = self.open.pop(i)
                return self._close(Cycle(on.ts, ev.ts, on.dp, on.dq, on.rise_s))
        # Three-phase loads often start phase by phase a few seconds apart:
        # try to undo the off-step with 2-3 recent on-steps taken together.
        recent = [e for e in self.open if ev.ts - e.ts < MAX_OPEN_S][-6:]
        for k in (2, 3):
            for combo in combinations(recent, k):
                if max(e.ts for e in combo) - min(e.ts for e in combo) > STAGGER_S:
                    continue
                merged = Event(ts=min(e.ts for e in combo),
                               dp=[sum(e.dp[i] for e in combo) for i in range(3)],
                               dq=[sum(e.dq[i] for e in combo) for i in range(3)],
                               rise_s=max(e.rise_s for e in combo))
                if self._pairs(merged, ev):
                    for e in combo:
                        self.open.remove(e)
                    return self._close(Cycle(merged.ts, ev.ts, merged.dp, merged.dq, merged.rise_s))
        return None   # off-step without a known start (e.g. before start-up)

    def _close(self, cyc: Cycle) -> Result | None:
        if self.skip_existing and self.store.has_cycle_near(cyc.start):
            self.skipped += 1
            return None
        if self.mask_pred and self.mask_pred(cyc.start):
            cid = self.store.add_cycle(cyc, status="masked")
            return Result(cid, cyc, None, 0.0, "masked", [], "masked")
        ctx = self.store.context_near(cyc.start)
        top = self.library.match(cyc)
        sig, sc = (top[0] if top else (None, 0.0))
        label, src, status = None, None, "new"
        if self.model is not None:
            cls, pm = self.model.predict(cyc)
            msig = next((x for x in self.library.sigs if x.id == cls), None)
            personal_sure = sig is not None and sig.source == "personal" and sc >= CONFIDENT
            if msig is not None and pm >= MODEL_CONFIDENT and not personal_sure:
                sig, sc = msig, pm
                label, src = msig.name, "auto:model"
                status = "masked" if msig.mask else "auto"
        if label is not None:
            pass
        elif sig and sc >= CONFIDENT:
            label, src, status = sig.name, "auto:" + sig.source, "masked" if sig.mask else "auto"
        elif ctx and sc < CONFIDENT:
            # a device that changed state right when this started is a strong hint
            label, src, status = ctx[0]["entity"], "context", "new"
        cid = self.store.add_cycle(cyc, sig.id if sig else None, sc, label, src, status)
        return Result(cid, cyc, sig, sc, label, top, status, src)

    # ------------------------------------------------------------------
    def active_estimates(self) -> list[tuple[Event, Signature | None, float]]:
        """Currently open on-steps with the best guess from power alone."""
        out = []
        for ev in self.open:
            c = Cycle(ev.ts, None, ev.dp, ev.dq, ev.rise_s)
            top = self.library.match(c, 1)
            out.append((ev, top[0][0] if top else None, top[0][1] if top else 0.0))
        return out

    def label(self, cycle_id: int, name: str, category: str = "other") -> None:
        """User labels a cycle: this also teaches a personal signature."""
        got = self.store.get_cycle(cycle_id)
        if not got:
            return
        cyc, _ = got
        self.store.set_label(cycle_id, name, "user")
        self.store.learn(signature_id(name), name, category, cyc)
        self.refresh_personal()
        self.reclassify()

    def reclassify(self) -> int:
        """Name earlier unknown cycles that now match one of the user's own signatures.

        Only personal signatures are used, so naming one sauna cycle names the
        sauna's earlier cycles too, but the generic starter library never
        overwrites unknown cycles after the fact. Returns how many were named.
        """
        named = 0
        for cid, cyc in self.store.unlabelled_cycles():
            personal = [(s, v) for s, v in self.library.match(cyc) if s.source == "personal"]
            if personal and personal[0][1] >= CONFIDENT:
                sig, sc = personal[0]
                self.store.set_auto_label(cid, sig.id, sc, sig.name, "auto:personal")
                named += 1
        return named
