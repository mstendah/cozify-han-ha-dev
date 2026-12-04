"""Small local SQLite store. Stays on the Home Assistant machine."""
from __future__ import annotations

import functools
import sqlite3
import threading
import time
from pathlib import Path

from .signatures import Cycle

SCHEMA = """
CREATE TABLE IF NOT EXISTS cycles (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  start REAL NOT NULL, end REAL,
  dp1 REAL, dp2 REAL, dp3 REAL, dq1 REAL, dq2 REAL, dq3 REAL, rise REAL,
  sig_id TEXT, score REAL, label TEXT, label_src TEXT, status TEXT DEFAULT 'new'
);
CREATE INDEX IF NOT EXISTS ix_cycles_start ON cycles(start);
CREATE TABLE IF NOT EXISTS personal (
  id TEXT PRIMARY KEY, name TEXT, category TEXT, phases INTEGER,
  power_w REAL, power_var REAL, dur_min REAL, dur_max REAL, n INTEGER
);
CREATE TABLE IF NOT EXISTS context (
  ts REAL, entity TEXT, state TEXT
);
CREATE INDEX IF NOT EXISTS ix_context_ts ON context(ts);
"""


def _locked(fn):
    @functools.wraps(fn)
    def wrap(self, *a, **k):
        with self._lock:
            return fn(self, *a, **k)
    return wrap


class Store:
    def __init__(self, path: str | Path):
        self.path = str(path)
        self._lock = threading.RLock()
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    @_locked
    def close(self) -> None:
        self.db.commit()
        self.db.close()

    # --- cycles -------------------------------------------------------
    @_locked
    def add_cycle(self, c: Cycle, sig_id=None, score=None, label=None, label_src=None, status="new") -> int:
        cur = self.db.execute(
            "INSERT INTO cycles(start,end,dp1,dp2,dp3,dq1,dq2,dq3,rise,sig_id,score,label,label_src,status)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (c.start, c.end, *c.dp, *c.dq, c.rise_s, sig_id, score, label, label_src, status))
        self.db.commit()
        return cur.lastrowid

    @_locked
    def has_cycle_near(self, start: float, tol: float = 30.0) -> bool:
        """True if a cycle starting within `tol` seconds is already stored."""
        return self.db.execute("SELECT 1 FROM cycles WHERE start BETWEEN ? AND ? LIMIT 1",
                               (start - tol, start + tol)).fetchone() is not None

    @_locked
    def get_cycle(self, cid: int) -> tuple[Cycle, sqlite3.Row] | None:
        r = self.db.execute("SELECT * FROM cycles WHERE id=?", (cid,)).fetchone()
        if not r:
            return None
        return Cycle(r["start"], r["end"], [r["dp1"], r["dp2"], r["dp3"]],
                     [r["dq1"], r["dq2"], r["dq3"]], r["rise"] or 0.0), r

    @_locked
    def unknown(self, limit: int = 50) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM cycles WHERE status='new' AND end IS NOT NULL ORDER BY start DESC LIMIT ?",
            (limit,)).fetchall()

    @_locked
    def set_label(self, cid: int, label: str, src: str = "user") -> None:
        self.db.execute("UPDATE cycles SET label=?, label_src=?, status='labelled' WHERE id=?", (label, src, cid))
        self.db.commit()

    @_locked
    def ignore(self, cid: int) -> None:
        self.db.execute("UPDATE cycles SET status='ignored' WHERE id=?", (cid,))
        self.db.commit()

    @_locked
    def count(self, status: str) -> int:
        return self.db.execute("SELECT COUNT(*) FROM cycles WHERE status=?", (status,)).fetchone()[0]

    @_locked
    def energy_by_label(self, since: float) -> dict[str, float]:
        """Rough energy per label (Wh) from labelled cycles: on-step power x duration."""
        out: dict[str, float] = {}
        for r in self.db.execute(
                "SELECT label, dp1, dp2, dp3, start, end FROM cycles WHERE label IS NOT NULL"
                " AND end IS NOT NULL AND start>=?", (since,)):
            w = abs(r["dp1"]) + abs(r["dp2"]) + abs(r["dp3"])
            out[r["label"]] = out.get(r["label"], 0.0) + w * (r["end"] - r["start"]) / 3600.0
        return out

    # --- personal signatures -------------------------------------------
    @_locked
    def learn(self, sid: str, name: str, category: str, c: Cycle) -> None:
        """Online update of a personal signature (running mean, min/max duration)."""
        r = self.db.execute("SELECT * FROM personal WHERE id=?", (sid,)).fetchone()
        d = c.duration or 0.0
        if r is None:
            self.db.execute("INSERT INTO personal VALUES (?,?,?,?,?,?,?,?,?)",
                            (sid, name, category, c.n_phases, c.total_w, abs(sum(c.dq)), d, d, 1))
        else:
            n = r["n"] + 1
            self.db.execute(
                "UPDATE personal SET power_w=?, power_var=?, dur_min=?, dur_max=?, n=? WHERE id=?",
                (r["power_w"] + (c.total_w - r["power_w"]) / n,
                 r["power_var"] + (abs(sum(c.dq)) - r["power_var"]) / n,
                 min(r["dur_min"], d), max(r["dur_max"], d), n, sid))
        self.db.commit()

    @_locked
    def personal_signatures(self):
        from .signatures import Signature
        out = []
        for r in self.db.execute("SELECT * FROM personal"):
            conf = min(0.95, 0.5 + 0.1 * r["n"])
            out.append(Signature(
                id=r["id"], name=r["name"], category=r["category"], phases=r["phases"],
                power_w=r["power_w"], power_tol=max(0.08, 0.3 / (r["n"] ** 0.5)),
                dur_min_s=r["dur_min"] * 0.5, dur_max_s=max(r["dur_max"] * 1.5, r["dur_min"] + 60),
                source="personal", confidence=conf, n=r["n"]))
        return out

    # --- context labels --------------------------------------------------
    @_locked
    def add_context(self, ts: float, entity: str, state: str) -> None:
        self.db.execute("INSERT INTO context VALUES (?,?,?)", (ts, entity, state))
        self.db.commit()

    @_locked
    def add_context_many(self, rows: list[tuple[float, str, str]]) -> int:
        """Add hint changes from history, skipping ones already stored. Returns how many were added."""
        added = 0
        for ts, entity, state in rows:
            if self.db.execute("SELECT 1 FROM context WHERE entity=? AND ts BETWEEN ? AND ? LIMIT 1",
                               (entity, ts - 1, ts + 1)).fetchone() is None:
                self.db.execute("INSERT INTO context VALUES (?,?,?)", (ts, entity, state))
                added += 1
        self.db.commit()
        return added

    @_locked
    def context_near(self, ts: float, window: float = 15.0) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM context WHERE ts BETWEEN ? AND ?",
                               (ts - window, ts + window)).fetchall()

    @_locked
    def prune(self, days: int = 120) -> None:
        cutoff = time.time() - days * 86400
        self.db.execute("DELETE FROM cycles WHERE start<? AND status!='labelled'", (cutoff,))
        self.db.execute("DELETE FROM context WHERE ts<?", (cutoff,))
        self.db.commit()
