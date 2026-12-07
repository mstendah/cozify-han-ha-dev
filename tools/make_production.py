#!/usr/bin/env python3
"""Build the production integration (cozify/han-home-assistant) from this dev copy.

The dev copy runs side by side with the official integration, so it has its own
domain (cozify_han_dev), its own names ("Cozify HAN Dev ...", "(dev)") and its own
release numbers. This script writes the same code into a checkout of the official
repository with the production names, so nothing is edited by hand in two places:

    python tools/make_production.py ../han-home-assistant

What it does:
  * replaces custom_components/cozify_han with custom_components/cozify_han_dev,
    renamed: domain, entity and device names, events, services, the websocket
    command, the dashboard strategy and the repository links
  * leaves out what is only for the dev copy: files in DEV_ONLY and every block between
    "# dev-only begin" and "# dev-only end" (the own language model)
  * copies tests, tools and docs
  * puts back what Cozify owns (OWNED: README, CHANGELOG, the version in the manifest, its own
    tools, workflows and docs), so that nothing Cozify has fixed is overwritten. Run it on a
    branch of a fresh fork of the current main, and read the diff.

Run the tests in the checkout afterwards (python -m pytest).
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

DEV = Path(__file__).resolve().parent.parent

# Order matters: longer and more specific first.
RENAMES: list[tuple[str, str]] = [
    ("https://github.com/mstendah/cozify-han-ha-dev", "https://github.com/cozify/han-home-assistant"),
    ("mstendah/cozify-han-ha-dev", "cozify/han-home-assistant"),
    ("cozify-han-ha-dev", "han-home-assistant"),
    ("Cozify HAN (dev)", "Cozify HAN"),
    ("Cozify HAN Dev", "Cozify HAN"),
    ("cozify_han_dev", "cozify_han"),
    ("cozify-han-dev", "cozify-han"),
    (" (dev)", ""),
    ('\')} Dev"', '\')}"'),   # device name suffix
]
TEXT_SUFFIXES = {".mjs", ".py", ".json", ".yaml", ".yml", ".md", ".js", ".txt", ".ini", ".cfg"}
COPY = ["tests", "tools", "docs"]
# Cozify's own files: whatever the dev copy wrote there is replaced by the target's version again.
OWNED = ["README.md", "CHANGELOG.md", "AGENTS.md", "hacs.json", "pytest.ini", "requirements_test.txt",
         "tools/decode_report.py", "tools/release_notes.py", "docs/PROBLEM_REPORT_STANDARD.md",
         "custom_components/cozify_han/brand"]
DEV_ONLY = {"language_model.py", "test_language_model.py"}
LM_KEYS = {"language_model_url", "language_model_name"}   # options of the own language model
SKIP = {"__pycache__", ".pytest_cache", "make_production.py", "MODEL_HANDOVER.md", "community.json.sig", "icon.png", "load_check.py", *DEV_ONLY}   # the dev signature is not valid for production   # the model project's working notes stay in the dev copy
# Phrases that only make sense in the dev copy; checked after renaming.
FORBIDDEN = re.compile(r"cozify_han_dev|cozify-han-dev|Cozify HAN [Dd]ev\b|[\w)] \(dev\)|mstendah|dev-only|language_model|LM_URL")


def strip_dev_only(text: str) -> str:
    """Remove the lines from "dev-only begin" to "dev-only end", the markers included."""
    out, skipping = [], False
    for line in text.split("\n"):
        if "dev-only begin" in line:
            skipping = True
        elif "dev-only end" in line:
            skipping = False
        elif not skipping:
            out.append(line)
    return "\n".join(out)


def without_lm_keys(node):
    if isinstance(node, dict):
        return {k: without_lm_keys(v) for k, v in node.items() if k not in LM_KEYS}
    if isinstance(node, list):
        return [without_lm_keys(v) for v in node]
    return node


def rename(text: str) -> str:
    for old, new in RENAMES:
        text = text.replace(old, new)
    return text


def copy_tree(src: Path, dst: Path) -> None:
    if src.is_file():
        write(src, dst)
        return
    for path in sorted(src.rglob("*")):
        if any(part in SKIP for part in path.parts) or path.is_dir():
            continue
        write(path, dst / path.relative_to(src))


def write(src: Path, dst: Path) -> None:
    dst = dst.with_name(rename(dst.name))
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix in TEXT_SUFFIXES:
        text = rename(src.read_text(encoding="utf-8"))
        if src.name == "library_core.py":    # production has Cozify's own signing key, given in production/library_public_key.txt
            key_file = DEV / "production" / "library_public_key.txt"
            key = key_file.read_text().strip() if key_file.is_file() else ""
            text = re.sub(r'PUBLIC_KEY_HEX = "[0-9a-f]*"', f'PUBLIC_KEY_HEX = "{key}"', text)
        text = strip_dev_only(text) if src.suffix in {".py", ".yaml", ".yml"} else text
        if src.suffix == ".json" and "language_model" in text:
            text = json.dumps(without_lm_keys(json.loads(text)), indent=2, ensure_ascii=False) + "\n"
        dst.write_text(text, encoding="utf-8")
    else:
        shutil.copy2(src, dst)


def main(target: str) -> None:
    prod = Path(target).resolve()
    if not (prod / ".git").exists() or not (prod / "hacs.json").exists():
        raise SystemExit(f"{prod} is not a checkout of cozify/han-home-assistant")
    comp = prod / "custom_components" / "cozify_han"
    owned = {}
    for rel in OWNED:
        path = prod / rel
        if path.is_file():
            owned[rel] = path.read_bytes()
        elif path.is_dir():
            owned[rel] = {str(p.relative_to(path)): p.read_bytes() for p in path.rglob("*") if p.is_file()}
    manifest_before = json.loads((comp / "manifest.json").read_text(encoding="utf-8")) if (comp / "manifest.json").exists() else {}
    if comp.exists():
        shutil.rmtree(comp)
    copy_tree(DEV / "custom_components" / "cozify_han_dev", comp)
    for item in COPY:
        src = DEV / item
        dst = prod / item
        if dst.exists() and dst.is_dir():
            shutil.rmtree(dst)
        copy_tree(src, dst)

    manifest_path = comp / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["version"] = manifest_before.get("version", manifest["version"])   # contributors never change the version
    manifest["codeowners"] = manifest_before.get("codeowners", ["@cozify"])
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    for rel, data in owned.items():
        path = prod / rel
        if isinstance(data, dict):
            for name, blob in data.items():
                (path / name).parent.mkdir(parents=True, exist_ok=True)
                (path / name).write_bytes(blob)
        else:
            path.write_bytes(data)

    leftovers = []
    for path in [*comp.rglob("*"), *(prod / "tests").rglob("*"), *(prod / "tools").rglob("*"),
                 *(prod / "docs").rglob("*")]:
        if path.is_file() and path.suffix in TEXT_SUFFIXES and FORBIDDEN.search(path.read_text(encoding="utf-8")):
            leftovers.append(str(path.relative_to(prod)))
    if leftovers:
        raise SystemExit("dev names left in: " + ", ".join(leftovers))
    print(f"Production {manifest['version']} written to {prod}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
