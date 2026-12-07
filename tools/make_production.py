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
  * copies tests, tools, docs, pytest.ini, requirements_test.txt and the test
    workflow (the official repository keeps its own other workflows, README
    header, hacs.json, images and blueprints)
  * writes production/CHANGELOG.md as CHANGELOG.md and sets the manifest version
    to its latest heading
  * writes production/README.md as README.md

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
TEXT_SUFFIXES = {".py", ".json", ".yaml", ".yml", ".md", ".js", ".txt", ".ini", ".cfg"}
COPY = ["tests", "tools", "docs", "pytest.ini", "requirements_test.txt", ".github/workflows/tests.yml"]
SKIP = {"__pycache__", ".pytest_cache", "make_production.py", "MODEL_HANDOVER.md", "community.json.sig"}   # the dev signature is not valid for production   # the model project's working notes stay in the dev copy
# Phrases that only make sense in the dev copy; checked after renaming.
FORBIDDEN = re.compile(r"cozify_han_dev|cozify-han-dev|Cozify HAN [Dd]ev\b|[\w)] \(dev\)|mstendah")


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
        if src.name == "ai.py":             # the AI Task help is not part of the production build yet
            assert "AI_TASK = True" in text
            text = text.replace("AI_TASK = True", "AI_TASK = False")
        dst.write_text(text, encoding="utf-8")
    else:
        shutil.copy2(src, dst)


def latest_version(changelog: str) -> str:
    m = re.search(r"^## (\d+\.\d+\.\d+)\b", changelog, re.MULTILINE)
    if not m:
        raise SystemExit("production/CHANGELOG.md has no '## x.y.z' heading")
    return m.group(1)


def readme() -> str:
    """production/README.md: the official README with the new features."""
    return rename((DEV / "production" / "README.md").read_text(encoding="utf-8"))


def main(target: str) -> None:
    prod = Path(target).resolve()
    if not (prod / ".git").exists() or not (prod / "hacs.json").exists():
        raise SystemExit(f"{prod} is not a checkout of cozify/han-home-assistant")
    comp = prod / "custom_components" / "cozify_han"
    if comp.exists():
        shutil.rmtree(comp)
    copy_tree(DEV / "custom_components" / "cozify_han_dev", comp)
    for item in COPY:
        src = DEV / item
        dst = prod / item
        if dst.exists() and dst.is_dir():
            shutil.rmtree(dst)
        copy_tree(src, dst)

    changelog = (DEV / "production" / "CHANGELOG.md").read_text(encoding="utf-8")
    (prod / "CHANGELOG.md").write_text(changelog, encoding="utf-8")
    manifest_path = comp / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["version"] = latest_version(changelog)
    manifest["codeowners"] = ["@cozify"]
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (prod / "README.md").write_text(readme(), encoding="utf-8")

    leftovers = []
    for path in [*comp.rglob("*"), *(prod / "tests").rglob("*"), *(prod / "tools").rglob("*"),
                 *(prod / "docs").rglob("*"), prod / "README.md", prod / "CHANGELOG.md"]:
        if path.is_file() and path.suffix in TEXT_SUFFIXES and FORBIDDEN.search(path.read_text(encoding="utf-8")):
            leftovers.append(str(path.relative_to(prod)))
    if leftovers:
        raise SystemExit("dev names left in: " + ", ".join(leftovers))
    print(f"Production {manifest['version']} written to {prod}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
