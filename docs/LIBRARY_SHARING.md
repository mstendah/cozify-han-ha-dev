# Shared appliance library: design

Goal: every Cozify HAN gets better at recognising appliances because all users together describe them. Users give make, model and type (never their own names, times or readings) and receive the combined library back. Dev installs use the dev repo; production installs use Cozify's production repo.

## What is shared, and what is not

Shared: `{brand, model, type}` per appliance, for example `Harvia, Kivi PI70, electric sauna heater`, plus a small anonymous usage summary per appliance: typical power (watts, rounded to 10 W), typical run length (minutes, rounded to 5) and the share of runs in four parts of the day (night, morning, afternoon, evening). Medians over the last 30 days, only when at least 5 runs exist. No timestamps, dates, run lists or readings. Nothing else leaves the home: no appliance names, free text, rooms, times, readings, serial numbers, entity ids, IP/MAC, or Home Assistant details. The existing `shared_appliances()` produces exactly this list and is the only source of what is sent.

## Two directions

### 1. Pull (library to every home)

- File `custom_components/<domain>/nilm/library/community.json` in the repo: `{"schema": 1, "version": "<date>", "min_integration": "...", "models": [{"brand", "model", "type", "kind", "seen": n}]}`. Entries are only the aggregated ones (see Aggregation).
- Source repo is a constant, set at build time: dev = `mstendah/cozify-han-ha-dev` (main), production = `cozify/han-home-assistant` (main). `tools/make_production.py` swaps the constant. URL: `https://raw.githubusercontent.com/<repo>/main/.../community.json`.
- When: at Home Assistant start (after a short delay), about once every 24 hours, and after an integration update. Conditional request (ETag), 1 MB cap, 10 s timeout, never blocks start-up.
- Integrity: the repo holds `community.json` and `community.json.sha256`. The client downloads both and uses the file only if the hash matches (protects against partial or mixed downloads; trust in the source itself comes from the repo's pull-request review). A mismatch counts as a failed download.
- Checks before use: valid JSON, `schema` known, strings only, length limits, at most 20,000 entries, no URLs in any field. Anything else is dropped and the previous copy stays.
- Stored as a local copy in the Home Assistant config `.storage` folder. The shipped `models.json` is always the base; the community file adds entries and never replaces the shipped, manufacturer-verified ones. A failed download leaves everything as it was.
- Community entries are matched like catalogue entries but are labelled "community": they help prefill make, model and type and recognition hints; they do not count as manufacturer-confirmed.

### 2. Contribute (homes to library)

- Setting "Share make, model and type, and use the shared library": on by default (one switch on the Settings tab, with a preview card showing the exact list that would be sent). Turning it off stops both sending and pulling.
- First start after the update: one notice (not a repair) says what is shared, that the list is anonymous, and where to turn it off.
- Payload: `{"schema": 1, "install": "<random id, rotated monthly>", "appliances": [{brand, model, type, power_w, minutes, parts}]}`, sent when the list changes, at most once a day, never at start-up before the user has seen the notice.
- Transport: a collection endpoint (`CONTRIBUTE_URL`). GitHub does not accept anonymous writes, so a tiny receiver is needed (for example a Cloudflare Worker or other endpoint owned by Cozify) that appends validated payloads to a private store. Until Cozify provides the URL the constant is empty: pull works, the preview and switch work, and nothing is sent. The Settings tab says so ("Sharing will start when the shared library is switched on").
- Works today without a server: the button "Send my list" opens a prefilled GitHub issue (`library-contribution` label) in the repo; one tap from the phone. A GitHub Action reads those issues the same way as the endpoint's store.

## Aggregation (server side, in the repo)

A scheduled GitHub Action (`.github/workflows/library.yml`) runs `tools/build_community.py`:

1. Read contributions (issues, or the endpoint's store), normalise brand/model with the catalogue's own `_norm`.
2. Count distinct install ids per `(brand, model, type)` inside the last 12 months.
3. Publish an entry only when at least 5 distinct installs contributed it (k-anonymity). The count is rounded down to 5/10/25/50+ in the file. The published usage profile is the median of the contributors' medians (power, run length, parts of day), so one home cannot be read from it. Profiles help recognition; they are labelled community.
4. Drop anything not shaped like a brand and model (no digits-only, no names, no emails, no URLs, max 40 characters each).
5. Open a pull request with the new `community.json` for a maintainer to read and merge. Merging is the review step; nothing is published automatically.

Install ids are never written to the repo; only counts are.

## Why users stay opted in

The Settings card shows the benefit in plain words: "Library: 412 models from the community, updated 3 days ago. 6 of your appliances were recognised thanks to it." Make, model and type prefill from the library, and the first-run notice and the withdraw switch are equally easy to reach. No nagging.

## Withdrawal and deletion

Switch off: nothing is sent or pulled from then on, the local community copy is kept until the user presses "Remove local library". The install id is dropped. Deletion of contributions already counted is not possible because they are only counts without identity (said plainly in the preview card).

## Build steps

1. Pull: `library_sync.py` (fetch, validate, store, merge), constant `LIBRARY_REPO`, the switch, status in the Settings card, tests with a fake server and bad files. Works on its own.
2. Preview card and `Send my list` (GitHub issue link), first-run notice, strings en/sv/fi.
3. Contribute transport with `CONTRIBUTE_URL` (dormant until the endpoint exists) and the rotating install id.
4. `tools/build_community.py`, the workflow, the pull request step, tests with synthetic contributions (below and above k).
5. Production build: `make_production.py` sets the production repo and endpoint, docs as the delta from 1.0.14.

## Legal point for Cozify (not code)

Default-on sending is, legally in the EU (GDPR), an opt-out and needs a lawful basis. The data is designed to be anonymous (no identity, k >= 5, medians, rotating id), but an install id that is stable for a month can still count as an identifier. Proposal: a clear first-run choice with two buttons ("Share and use the shared library" preselected, "Don't share") shown once, with the preview; sending starts only after that choice has been made. Whether the preselection is acceptable is for Cozify's legal side to decide; until they confirm, production keeps the upload dormant.

## Open items that need Cozify (not code)

- The collection endpoint URL, and who runs it.
- Confirmation that production clients may call `raw.githubusercontent.com` from `cozify/han-home-assistant` and that the default-on first-run notice is acceptable in the production release.
