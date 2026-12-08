#!/usr/bin/env python3
"""Offline test of the shared learned signatures: does a home that has never seen an appliance recognise it
from the shared library?

    python tools/cross_han_test.py CYCLES.json [--types TYPES.json] [--train 0.6] [--homes 5] [--sources user,confirmed]

CYCLES.json is the answer of the cozify_han_dev.export_cycles action ({"columns": [...], "rows": [...]}),
or just the list of rows with the standard columns. Only cycles the user named are used (label_src not
"auto*" unless --sources says otherwise).

For each named appliance the first --train share of its runs is the "teacher home": signatures are learned
exactly as the integration does, rounded as the integration shares them, and published by the real
tools/build_community.py rules (homes agree, five homes needed). The remaining runs are the "new home":
the starter library alone is compared with the starter library plus the published signatures. A run is
FULLY RIGHT when the best guess is the appliance's kind and is confident (score >= 0.55), WRONG when it is
confident about another kind, PROPOSED when the right kind is only suggested (0.3 to 0.55, the user is asked),
UNKNOWN otherwise.

Honest limit: the teacher homes are copies of one household (with a few percent of jitter, because five
homes must agree). The test proves the pipeline (export, rounding, publishing, matching), not how well
signatures generalise between different households.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import tempfile
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
COMP = next((ROOT / "custom_components").iterdir())
sys.path.insert(0, str(COMP.parent))

import build_community  # noqa: E402
from custom_components.cozify_han_dev import appliance_types, contribute, library_core as core  # noqa: E402
from custom_components.cozify_han_dev.nilm import signatures  # noqa: E402
from custom_components.cozify_han_dev.nilm.categories import guess_category  # noqa: E402
from custom_components.cozify_han_dev.nilm.signatures import Cycle, Library  # noqa: E402
from custom_components.cozify_han_dev.nilm.store import Store  # noqa: E402

CONFIDENT = 0.55
WORDS = {"washing_machine": ("washing", "washer", "tvätt"), "tumble_dryer": ("dryer", "torkt", "kuiva"),
         "dishwasher": ("dishwasher", "diskmaskin", "astianpesu"), "oven": ("oven", "ugn", "uuni"),
         "hob": ("hob", "cooktop", "häll", "liesi"), "microwave_oven": ("microwave", "mikro"),
         "refrigerator": ("fridge", "refrigerator", "kyl", "jääkaappi"), "freezer": ("freezer", "frys", "pakastin"),
         "coffee_machine": ("coffee", "kaffe", "kahvi"), "sauna_heater": ("sauna", "kiuas"),
         "ev_charger": ("wallbox", "charger", "laddbox", "polestar", "cupra"), "air_heat_pump": ("heat pump", "värmepump", "panasonic", "lämpöpumppu")}


def type_of(name: str, mapping: dict) -> str:
    if name in mapping:
        return mapping[name]
    low = name.lower()
    for typ, words in WORDS.items():
        if any(w in low for w in words):
            return typ
    return ""


def load(path: str) -> list[dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    data = data.get("response", data) if isinstance(data, dict) else data
    if isinstance(data, dict):
        cols, rows = data["columns"], data["rows"]
        return [dict(zip(cols, r)) for r in rows]
    cols = ["id", "start", "end", "dp1", "dp2", "dp3", "dq1", "dq2", "dq3", "rise", "sig_id", "score", "label", "label_src", "status"]
    return [dict(zip(cols, r)) for r in data]


def to_cycle(r: dict) -> Cycle:
    return Cycle(start=r["start"], end=r["end"], dp=[r["dp1"], r["dp2"], r["dp3"]],
                 dq=[r["dq1"], r["dq2"], r["dq3"]], rise_s=r["rise"] or 0.0)


def judge(lib: Library, rows: list[dict], kinds: dict) -> dict:
    out = defaultdict(lambda: {"right": 0, "wrong": 0, "unknown": 0, "proposed": 0})
    for r in rows:
        top = lib.match(to_cycle(r), top=1)
        sig, sc = top[0] if top else (None, 0.0)
        want = kinds[r["label"]]
        if sig is None or sc < 0.3:
            key = "unknown"
        elif sc < CONFIDENT:
            key = "proposed" if sig.kind == want else "unknown"      # a question to the user, with the right guess first
        else:
            key = "right" if sig.kind == want else "wrong"
        out[r["label"]][key] += 1
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cycles")
    ap.add_argument("--types", default="", help="JSON {appliance name: type} for names the keyword guess misses")
    ap.add_argument("--train", type=float, default=0.6)
    ap.add_argument("--homes", type=int, default=core.SIG_MIN_HOMES)
    ap.add_argument("--sources", default="", help="label sources to trust, comma separated (default: everything not auto*)")
    ap.add_argument("--language", default="en")
    args = ap.parse_args()
    mapping = json.loads(Path(args.types).read_text()) if args.types else {}
    allowed = set(filter(None, args.sources.split(",")))
    rows = [r for r in load(args.cycles) if r.get("label") and r.get("end") is not None
            and ((r.get("label_src") in allowed) if allowed else not str(r.get("label_src") or "").startswith("auto"))]
    by_name: dict[str, list[dict]] = defaultdict(list)
    for r in sorted(rows, key=lambda x: x["start"]):
        by_name[r["label"]].append(r)
    types, kinds, skipped = {}, {}, []
    for name in by_name:
        typ = type_of(name, mapping)
        kind = appliance_types.TYPE_KIND.get(typ, "")
        if kind:
            types[name], kinds[name] = typ, kind
        else:
            skipped.append(name)
    train, test = [], []
    for name in types:
        cut = max(1, int(len(by_name[name]) * args.train))
        train += [(name, r) for r in by_name[name][:cut]]
        test += by_name[name][cut:]
    # the teacher home learns the way the integration does, then shares what it would share
    with tempfile.TemporaryDirectory() as tmp:
        store = Store(Path(tmp) / "teacher.db")
        for name, r in train:
            store.learn("p_" + name.lower().replace(" ", "_"), name, guess_category(name), to_cycle(r))
        shared = {}
        for sig in store.personal_signatures():
            s = contribute.signature_of(sig)
            if s and sig.name in types:
                if sig.name not in shared or sig.n > shared[sig.name][1]:
                    shared[sig.name] = (s, sig.n)
    rng = random.Random(1)
    upload_rows = []
    for name, (s, _n) in shared.items():
        for h in range(args.homes):
            j = lambda: 1 + rng.uniform(-0.03, 0.03)       # noqa: E731  homes are never identical
            sig = core.round_sig(s["phases"], s["power_w"] * j(), s["split"], s["rise_s"], s["q"])
            for day in ("2026-12-01", "2026-12-05"):
                upload_rows.append({"install": f"home{h}", "day": day, "brand": "Test", "model": name,
                                    "type": types[name], "sig": sig})
    data, notes = build_community.build(upload_rows, date(2026, 12, 8))
    entries = data["models"]
    published = {e["model"] for e in entries if e.get("sig")}

    signatures.set_community([])
    before = judge(Library.load_seed(args.language), test, kinds)
    signatures.set_community(entries)
    after = judge(Library.load_seed(args.language), test, kinds)
    signatures.set_community([])

    def total(d):
        return {k: sum(v[k] for v in d.values()) for k in ("right", "wrong", "unknown", "proposed")}

    print(f"named cycles: {len(rows)}; teacher runs {len(train)}, new-home runs {len(test)}")
    print(f"signatures published: {len(published)} of {len(shared)} shared ({', '.join(sorted(published)) or 'none'})")
    if skipped:
        print("not tested (no catalogue kind; pass --types to map them):", ", ".join(sorted(skipped)))
    print(f"{'appliance':28} {'n':>4}   before right/prop/wrong/unk  after right/prop/wrong/unk")
    for name in sorted(types):
        b, a = before[name], after[name]
        n = sum(b.values())
        if n:
            print(f"{name[:28]:28} {n:>4}   {b['right']:>3}/{b['proposed']:>3}/{b['wrong']:>3}/{b['unknown']:>3}      "
                  f"{a['right']:>3}/{a['proposed']:>3}/{a['wrong']:>3}/{a['unknown']:>3}")
    tb, ta = total(before), total(after)
    print(f"TOTAL before: {tb}  after: {ta}")
    print("Limit: the teacher homes are copies of one household; this proves the pipeline, not generalisation.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
