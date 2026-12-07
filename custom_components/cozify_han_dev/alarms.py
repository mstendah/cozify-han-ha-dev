"""Alarms from the meter: the main fuse and the effect tariff (the highest hourly average of the month).

`Alarms` is plain logic (testable without Home Assistant): it is fed the readings and keeps the levels.
The entities at the end show them; every change of level also fires the event `cozify_han_dev_alarm`, so
that anyone can send a notification with an automation of their own.

Levels: ok, warning (from the set percent of the limit), alarm (the limit). Fuse: the current of a phase
against the main fuse size for HOLD_S seconds. Effect tariff: the average power of this hour, projected to
the end of the hour, against this month's highest hour so far (or a limit the user sets).
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

HOLD_S = 10.0                 # a current must stay over the line this long
EFFECT_HOLD_S = 60.0          # the projection of the hour must stay over the line this long
WARN_PCT = 90.0               # default start of the warning, % of the limit
MIN_ELAPSED_S = 300.0         # the effect projection is only trusted after five minutes of the hour
MIN_PEAK_W = 500.0            # a month peak below this is not worth an alarm
HYSTERESIS = 0.95             # a level is left again below 95 % of its line
EVENT = "cozify_han_dev_alarm"
RANK = {"ok": 0, "warning": 1, "alarm": 2}


def _level(ratio: float, warn: float, current: str = "ok") -> str:
    """ok / warning / alarm from the share of the limit, with a little hysteresis when going down."""
    line = HYSTERESIS if current != "ok" else 1.0
    if ratio >= 1.0 * (HYSTERESIS if current == "alarm" else 1.0):
        return "alarm"
    if ratio >= (warn / 100.0) * line:
        return "warning"
    return "ok"


@dataclass
class Alarms:
    warn_pct: float = WARN_PCT
    effect_limit_w: float = 0.0              # 0: use this month's highest hour so far
    fuse_level: str = "ok"
    effect_level: str = "ok"
    fuse_a: float | None = None
    phase_a: float = 0.0
    fuse_ratio: float = 0.0
    month: str = ""
    peak_w: float = 0.0                      # highest hourly average of the month
    hour: int = -1
    hour_wh: float = 0.0
    hour_avg_w: float = 0.0
    projected_w: float = 0.0
    last_ts: float | None = None
    pending: dict = field(default_factory=dict)   # alarm -> (level wanted, since when)
    covered_s: float = 0.0                       # seconds of this hour that were actually read
    last_reading: Any = None
    changes: list = field(default_factory=list)   # (alarm, level, data) since the last call to pop_changes

    # --- persistence -------------------------------------------------------------
    def dump(self) -> dict:
        return {"month": self.month, "peak_w": round(self.peak_w, 1), "warn_pct": self.warn_pct,
                "effect_limit_w": self.effect_limit_w}

    def load(self, data: dict[str, Any] | None) -> None:
        data = data or {}
        self.month, self.peak_w = str(data.get("month") or ""), float(data.get("peak_w") or 0.0)
        self.warn_pct = float(data.get("warn_pct") or WARN_PCT)
        self.effect_limit_w = float(data.get("effect_limit_w") or 0.0)

    def pop_changes(self) -> list:
        out, self.changes = self.changes, []
        return out

    def _set(self, alarm: str, attr: str, level: str, data: dict) -> None:
        if getattr(self, attr) != level:
            setattr(self, attr, level)
            self.changes.append((alarm, level, data))

    # --- readings ----------------------------------------------------------------
    def update(self, ts: float, local_month: str, local_hour: int, local_minute: float,
               phase_currents: list[float], fuse_a: float | None, import_w: float | None) -> None:
        """One reading. `local_*` describe the moment in the home's own time."""
        self._fuse(ts, phase_currents, fuse_a)
        self._effect(ts, local_month, local_hour, local_minute, import_w)
        self.last_ts = ts

    def _hold(self, alarm: str, attr: str, want: str, ts: float, rise_s: float, fall_s: float) -> str:
        """The level to show: a change only counts once it has lasted (rise_s going up, fall_s going down).
        The clock restarts whenever the wanted level changes, so flapping near a line makes no noise."""
        current = getattr(self, attr)
        if want == current:
            self.pending.pop(alarm, None)
            return current
        wanted, since = self.pending.get(alarm, (None, ts))
        if wanted != want:
            wanted, since = want, ts
        self.pending[alarm] = (wanted, since)
        need = rise_s if RANK[want] > RANK[current] else fall_s
        if ts - since >= need:
            self.pending.pop(alarm, None)
            return want
        return current

    def _fuse(self, ts: float, currents: list[float], fuse_a: float | None) -> None:
        self.fuse_a = float(fuse_a) if fuse_a else None
        self.phase_a = max([float(c) for c in currents if c is not None] or [0.0])
        if not self.fuse_a:
            self.fuse_ratio = 0.0
            self.pending.pop("fuse", None)
            self._set("fuse", "fuse_level", "ok", {})
            return
        self.fuse_ratio = self.phase_a / self.fuse_a
        want = _level(self.fuse_ratio, self.warn_pct, self.fuse_level)
        level = self._hold("fuse", "fuse_level", want, ts, HOLD_S, 0.0 if want == "ok" else HOLD_S)
        self._set("fuse", "fuse_level", level,
                  {"phase_a": round(self.phase_a, 1), "fuse_a": self.fuse_a, "percent": round(self.fuse_ratio * 100)})

    def _effect(self, ts: float, month: str, hour: int, minute: float, import_w: float | None) -> None:
        key = int(ts // 3600)                                  # the hour by the clock, also when 03:xx comes twice
        if month != self.month:
            self.month, self.peak_w = month, 0.0
            self.hour, self.hour_wh, self.hour_avg_w, self.covered_s = -1, 0.0, 0.0, 0.0   # not counted in the new month
        if key != self.hour:                                   # the hour closed: it may be the month's peak
            if self.hour >= 0 and self.covered_s >= MIN_ELAPSED_S and self.hour_avg_w > self.peak_w:
                self.peak_w = self.hour_avg_w
            self.hour, self.hour_wh, self.hour_avg_w, self.projected_w, self.covered_s = key, 0.0, 0.0, 0.0, 0.0
        if import_w is None or self.last_ts is None:
            return
        dt = min(max(ts - self.last_ts, 0.0), 60.0)
        watts = max(float(import_w), 0.0)
        self.hour_wh += watts * dt / 3600.0
        self.covered_s += dt
        elapsed = min(max(ts % 3600.0, 1.0), 3600.0)           # seconds into the hour by the clock
        # the average of what was read (a restart or a gap mid-hour leaves a part unread: it is taken to be like the rest)
        self.hour_avg_w = self.hour_wh * 3600.0 / max(self.covered_s, 1.0)
        remaining = max(3600.0 - elapsed, 0.0)
        self.projected_w = (self.hour_avg_w * elapsed + watts * remaining) / 3600.0
        limit = self.limit_w
        if self.covered_s < MIN_ELAPSED_S or limit <= 0:
            self._set("effect", "effect_level", "ok", {})
            self.pending.pop("effect", None)
            return
        want = _level(self.projected_w / limit, self.warn_pct, self.effect_level)
        level = self._hold("effect", "effect_level", want, ts, EFFECT_HOLD_S, EFFECT_HOLD_S)
        self._set("effect", "effect_level", level,
                  {"projected_w": round(self.projected_w), "limit_w": round(limit), "hour_average_w": round(self.hour_avg_w)})

    @property
    def limit_w(self) -> float:
        """The line for the effect tariff: the user's own limit, else this month's highest hour so far."""
        if self.effect_limit_w > 0:
            return self.effect_limit_w
        return self.peak_w if self.peak_w >= MIN_PEAK_W else 0.0


def now_ts() -> float:
    return time.time()
