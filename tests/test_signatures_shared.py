"""Learned signatures travel through the shared library: rounded, without names or times, agreed by several
homes, and a second home can recognise a cycle from one, whichever phase the appliance runs on."""
import json
from datetime import date

from custom_components.cozify_han_dev import contribute, library_core as core
from custom_components.cozify_han_dev.nilm import signatures
from custom_components.cozify_han_dev.nilm.signatures import Cycle, Library, Signature

from .test_library import ENTRY, _tool


def test_a_shared_signature_is_rounded_sorted_and_carries_nothing_else():
    sig = core.round_sig(3, 6789.0, [0.31, 0.36, 0.33], 7.0, 0.03)
    assert sig == {"phases": 3, "power_w": 7072, "split": [0.4, 0.3, 0.3], "rise_s": 5, "q": 0.0}
    assert core.clean_sig(sig) == sig                                   # already in the shared form
    assert core.round_sig(3, 6789.0, [0.36, 0.33, 0.31], 7.0, 0.03) == sig      # the phase order never shows
    assert core.clean_sig({**sig, "start": 1700000000}) is None          # an unknown key (a time) is refused
    assert core.clean_sig({**sig, "split": [2, 0, 0]}) is None
    assert core.clean_sig({**sig, "split": [1, 1, 1]}) is None           # shares that do not add up to one
    assert core.clean_sig({**sig, "phases": 1.9}) is None and core.clean_sig({**sig, "dur_max_s": 600}) is None
    assert core.round_sig(2, 500.0, None, None, None) is None            # phase counts the matcher does not use


def test_only_an_appliance_with_enough_runs_is_shared_and_the_payload_has_no_name():
    mine = Signature(id="p_x", name="Grandma's secret oven", category="kitchen", phases=1, power_w=2103.0,
                     power_tol=0.1, dur_max_s=1900.0, source="personal", n=9, split=[1.0, 0.0, 0.0], rise_s=1.0, q_ratio=0.0)
    assert contribute.signature_of(Signature(**{**mine.__dict__, "n": 4})) is None
    sig = contribute.signature_of(mine)
    assert set(sig) <= {"phases", "power_w", "split", "rise_s", "q"} and sig["split"] == [1.0, 0.0, 0.0]
    item = {"brand": "Acme", "model": "ZX 9000 Pro", "type": "dishwasher", "sig": sig}
    body = contribute.payload("random", [item]).decode()
    assert "Grandma" not in body and "p_x" not in body and "start" not in body
    assert "looks like 1 phase, about" in contribute.preview([item])


def _rows(homes, sig, model="ZX 9000"):
    return [{"install": f"h{h}", "day": d, "brand": "Acme", "model": model, "type": "dishwasher",
             "sig": sig(h)} for h in range(homes) for d in ("2026-12-01", "2026-12-05")]


def test_a_signature_is_published_only_when_enough_homes_agree():
    build = _tool("build_community").build
    near = lambda h: core.round_sig(3, 6800 + 40 * h, [0.34, 0.33, 0.33], 5, 0.0)      # noqa: E731
    data, _ = build(_rows(2, near), date(2026, 12, 8))
    assert "sig" not in data["models"][0]                                # two homes: listed, signature not yet
    data, _ = build(_rows(4, near), date(2026, 12, 8))
    assert "sig" not in data["models"][0]                                # four homes: still not enough (five needed)
    data, _ = build(_rows(5, near), date(2026, 12, 8))
    assert data["models"][0]["sig"]["phases"] == 3 and data["models"][0]["sig"]["power_w"] in range(6400, 7200)
    odd = lambda h: near(h) if h < 5 else core.round_sig(1, 2100, [1, 0, 0], 1, 0.0)           # noqa: E731
    data, _ = build(_rows(7, odd), date(2026, 12, 8))
    assert data["models"][0]["sig"]["phases"] == 3                       # the two odd homes do not move it
    scattered = lambda h: core.round_sig(3, 3000 * (h + 1), [0.4, 0.3, 0.3], 5, 0.0)    # noqa: E731
    data, _ = build(_rows(6, scattered), date(2026, 12, 8))
    assert "sig" not in data["models"][0]                                # nobody agrees: nothing is published


def test_a_file_with_a_bad_signature_is_refused_as_a_whole():
    good = {**ENTRY, "sig": core.round_sig(1, 2100, [1.0, 0.0, 0.0], 1, 0.0)}
    assert core.validate({"schema": 1, "models": [good]})[0][0]["sig"]["power_w"] > 0
    assert core.validate({"schema": 1, "models": [{**ENTRY, "sig": {"phases": 1, "power_w": 2100, "ts": 5}}]}) is None


def _cycle(dp, dur=1500.0):
    return Cycle(start=0.0, end=dur, dp=dp, dq=[0.0, 0.0, 0.0], rise_s=1.0)


def test_another_home_recognises_a_cycle_from_a_shared_signature_on_any_phase():
    shared = core.round_sig(1, 3400, [1.0, 0.0, 0.0], 1, 0.0)       # a heating step nothing in the starter set has
    entry = {**ENTRY, "kind": "dishwasher", "confidence": "normal", "sig": shared}
    try:
        signatures.set_community([entry])
        lib = Library.load_seed("en")
        for phase in range(3):
            dp = [0.0, 0.0, 0.0]
            dp[phase] = 3400.0
            top = lib.match(_cycle(dp))
            sig, score = next((x for x in top if x[0].source == "community"), (None, 0.0))
            assert sig is not None and score >= 0.55, phase                # auto-label strength, whatever the phase
            assert sig.name == lib.kind_names["dishwasher"]
        three = lib.match(_cycle([1200.0, 1100.0, 1100.0]))
        assert not any(s.source == "community" and v >= 0.3 for s, v in three)    # a three-phase load is not that
        signatures.set_community([{**entry, "confidence": "early"}])
        early = next((v for s, v in lib.match(_cycle([3400.0, 0.0, 0.0])) if s.source == "community"), 0.0)
        assert 0.3 < early < 0.55                                         # an early entry only suggests
        signatures.set_community([])
        assert not any(s.source == "community" for s, _v in lib.match(_cycle([3400.0, 0.0, 0.0])))
    finally:
        signatures.set_community([])
