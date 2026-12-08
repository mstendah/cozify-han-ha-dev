"""The pure part of the shared library: checks and signatures. No Home Assistant imports, so that the tools
in tools/ (build_community.py, sign_community.py) use exactly the same rules as the integration."""
from __future__ import annotations

import base64
import json
import math
import re
import statistics
from typing import Any

try:                                    # inside the integration
    from .appliance_types import KIND_TYPE, TYPE_KEYS
except ImportError:                     # run from tools/
    from appliance_types import KIND_TYPE, TYPE_KEYS

# Where the library comes from: the repository of this build (production builds are renamed to Cozify's).
LIBRARY_REPO = "mstendah/cozify-han-ha-dev"
LIBRARY_BRANCH = "main"
# The public half of the signing key (64 hex characters). Dev key; production gets Cozify's own.
PUBLIC_KEY_HEX = "1f76e7d38645016f574493ace8fc1ca9e9b6be438be4370523db950d4a70ca77"
SCHEMA = 1
MAX_BYTES = 1_000_000
MAX_ENTRIES = 20_000
EARLY_BELOW = 10             # homes: below this an entry is only a hint

_TEXT = re.compile(r"^[A-Za-z0-9ÅÄÖåäöÉéÜü][A-Za-z0-9ÅÄÖåäöÉéÜü \-_./+]*$")
KINDS = set(KIND_TYPE) | {""}


def clean_text(value: Any, limit: int = 40) -> str | None:
    """A brand, model or custom type that is safe to keep and to send: short, plain, never a name or a link."""
    if not isinstance(value, str):
        return None
    text = " ".join(value.split())
    if not text or len(text) > limit or "://" in text or "@" in text or not _TEXT.match(text):
        return None
    if text.replace(" ", "").isdigit():
        return None
    return text


def clean_type(value: Any) -> str | None:
    """One of the fixed types, or a short custom type."""
    if isinstance(value, str) and value in TYPE_KEYS:
        return value
    return clean_text(value, 30)


# --- learned signatures ------------------------------------------------------------------------------
# What a home shares about how an appliance looks on the meter: rounded, without phase names, never a time.
# Rounded on purpose: the steps are coarse enough that many homes land on the same values.
RISE_STEPS = (0, 2, 5, 10, 30, 60, 120, 300)
SIG_MIN_RUNS = 5
SIG_MIN_HOMES = 5      # homes that must agree before a signature is published


def _nearest(value: float, steps) -> int:
    return min(steps, key=lambda x: abs(x - value))


def round_sig(phases: int, power_w: float, split, rise_s, q_ratio) -> dict | None:
    """The shareable form of one learned signature, or None when it is too thin to share.
    The phase split is sorted (the receiving home may have the appliance on another phase)."""
    if phases not in (1, 3) or not isinstance(power_w, (int, float)) or not 20 <= power_w <= 30000:
        return None
    out: dict = {"phases": phases, "power_w": int(round(1.1 ** round(math.log(power_w) / math.log(1.1))))}
    if split is not None and len(split) == 3 and all(isinstance(x, (int, float)) for x in split):
        out["split"] = [round(x * 10) / 10 for x in sorted(split, reverse=True)]
    if isinstance(rise_s, (int, float)) and rise_s >= 0:
        out["rise_s"] = _nearest(rise_s, RISE_STEPS)
    if isinstance(q_ratio, (int, float)) and 0 <= q_ratio <= 2:
        out["q"] = round(q_ratio * 10) / 10
    return out          # no run length: it would say how the appliance is used in this home


def clean_sig(value: Any) -> dict | None:
    """A signature from a file or a row, checked key by key; anything outside the known shape is None."""
    if not isinstance(value, dict) or set(value) - {"phases", "power_w", "split", "rise_s", "q"}:
        return None
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)  # noqa: E731
    split = value.get("split")
    if split is not None and not (isinstance(split, list) and len(split) == 3 and all(num(x) and 0 <= x <= 1 for x in split)
                                  and 0.85 <= sum(split) <= 1.15):
        return None
    if not num(value.get("power_w")) or not num(value.get("phases")) or value["phases"] not in (1, 3):
        return None
    if split is not None and (value["phases"] == 1) != (max(split) >= 0.95):
        return None                           # a one-phase signature has one phase's share, a three-phase one does not
    for key in ("rise_s", "q"):
        if key in value and not num(value[key]):
            return None
    return round_sig(int(value["phases"]), float(value["power_w"]), split, value.get("rise_s"), value.get("q"))


def merge_sigs(sigs: list[dict], need: int, agree: float = 0.25, split_tol: float = 0.2) -> dict | None:
    """One signature from the homes that agree, or None when fewer than `need` agree.
    Agreement: the same phase count, power within `agree` of the median, and a similar phase split."""
    if len(sigs) < need:
        return None
    best: list[dict] = []
    for phases in (1, 3):
        group = [x for x in sigs if x["phases"] == phases]
        if len(group) < need:
            continue
        mid = statistics.median(x["power_w"] for x in group)
        near = [x for x in group if abs(x["power_w"] - mid) <= agree * mid]
        splits = [x["split"] for x in near if "split" in x]
        if splits:
            ref = [statistics.median(c) for c in zip(*splits)]
            near = [x for x in near if "split" not in x or sum(abs(a - b) for a, b in zip(x["split"], ref)) / 2 <= split_tol]
        if len(near) > len(best):
            best = near
    if len(best) < need:
        return None
    pick = lambda key: [x[key] for x in best if key in x]  # noqa: E731
    split = [statistics.median(c) for c in zip(*pick("split"))] if len(pick("split")) >= need else None
    rise, q = pick("rise_s"), pick("q")
    return round_sig(best[0]["phases"], statistics.median(x["power_w"] for x in best), split,
                     statistics.median(rise) if len(rise) >= need else None,
                     statistics.median(q) if len(q) >= need else None)


def validate(data: Any) -> tuple[list[dict], list[tuple[str, str]]] | None:
    """The entries and the blocked list of a library file, or None when the file is not acceptable."""
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        return None
    models, blocked = data.get("models"), data.get("blocked", [])
    if not isinstance(models, list) or not isinstance(blocked, list) or len(models) > MAX_ENTRIES:
        return None
    out: list[dict] = []
    for item in models:
        if not isinstance(item, dict):
            return None
        brand, model, kind = clean_text(item.get("brand")), clean_text(item.get("model")), item.get("kind", "")
        typ = clean_type(item.get("type"))
        if not (brand and model and typ) or kind not in KINDS:
            return None
        entry = {"brand": brand, "model": model, "type": typ, "kind": kind, "community": True,
                 "confidence": "normal" if item.get("confidence") == "normal" else "early"}
        prof = item.get("profile")
        if prof is not None:
            watts = prof.get("power_w") if isinstance(prof, dict) else None
            if not isinstance(watts, (int, float)) or isinstance(watts, bool) or not 1 <= watts <= 30000:
                return None
            entry["profile"] = {"power_w": float(watts)}
        if item.get("sig") is not None:
            sig = clean_sig(item["sig"])
            if sig is None:
                return None
            entry["sig"] = sig
        out.append(entry)
    drop: list[tuple[str, str]] = []
    for item in blocked:
        if not isinstance(item, dict) or not isinstance(item.get("brand"), str) or not isinstance(item.get("model"), str):
            return None
        drop.append((_key(item["brand"]), _key(item["model"])))
    return [e for e in out if (_key(e["brand"]), _key(e["model"])) not in drop], drop


def _key(text: str) -> str:
    return "".join(ch for ch in text.lower() if ch.isalnum())


def verify(public_key_hex: str, body: bytes, signature: str) -> bool:
    """Is the signature (hex or base64 text) an ed25519 signature of exactly these bytes by this key?"""
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        text = signature.strip()
        try:
            raw = bytes.fromhex(text)
        except ValueError:
            raw = base64.b64decode(text, validate=True)
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key_hex)).verify(raw, body)
        return True
    except Exception:  # noqa: BLE001  anything wrong means "not verified"
        return False


def decode(body: bytes, signature: str | None, public_key_hex: str) -> tuple[list[dict], list] | None:
    """Entries of a downloaded library, or None. An empty, unsigned file means "no library yet"."""
    try:
        data = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    checked = validate(data)
    if checked is None:
        return None
    if not checked[0] and not data.get("blocked") and not (signature or "").strip():
        return checked
    if not public_key_hex or not signature or not verify(public_key_hex, body, signature):
        return None
    return checked


