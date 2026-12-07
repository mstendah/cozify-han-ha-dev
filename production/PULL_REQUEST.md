# Cozify HAN 1.1.0: live readings, discovery, price and cost, dashboard and appliance learning

## Summary

The biggest update since the first release, developed and run in a separate test copy since November 2026 and brought back here with the production names.

- **Live readings over Server-Sent Events** (`GET /sse`), on by default, with automatic fallback to polling and return to the stream.
- **Automatic discovery** over mDNS and DHCP; the integration follows a changed IP address.
- **Electricity price sensor** from `/prices`, with all known 15-minute slots as an attribute.
- **Price and cost**: a four-step guide (*Price and tariffs*) for margin, tax, monthly fees and flat, day/night or seasonal transfer tariffs gives the price you really pay, the cost of today and this month, and a *Cheap Electricity Now* sensor.
- **Lighter on the device**: status and settings cached for 5 minutes, one request per poll instead of four.
- **Appliance learning** (experimental, **off by default**, fully local): recognises appliances from per-phase power steps, learns from your names and from devices Home Assistant already has, measured devices (EV chargers, plugs) become appliances by themselves and a car and its charger are counted once, one on/off entity per appliance, a split of today's consumption into appliances, always-on and the unidentified rest, a week and month table, one-tap naming and corrections from the dashboard, a name and rooms per HAN for several houses, learning from recorded history, and a household page (heating and big appliances) so that what the home does not have is never guessed and evidence (a measured charger, a warm sauna) decides before the power.
- **Ready-made dashboard** (dashboard strategy) with a normal and an advanced layout, in English, Finnish and Swedish, tested on a phone and a computer.
- Setup and options in **English, Finnish and Swedish**.

Full release notes: [CHANGELOG.md](CHANGELOG.md).

## Also in this release

More detail on the items above. Appliance learning is still off by default; the core sensors, discovery, price and cost keep the behaviour of 1.0.14.

- **Evidence before power**: a sauna, a charger and a water heater draw the same 7 kW. A measured charger is never guessed from a step, a sauna is named only when its temperature shows it warm, and the user's own name wins over a starter guess.
- **Household questions** (*Configure → Household*): heating and big appliances, so that what the home does not have is never guessed.
- **Short pulses** (a coffee machine's heater, thermostats) are detected; checked against a plug as ground truth (31.7 Wh against 29 Wh).
- **Meters are not loads**: a HAN seen through another integration is not counted as an appliance; per-phase sensors are not counted twice.
- **A plug in front of an appliance** takes the appliance's name and the two are one.
- **Export service** `cozify_han.export_cycles` (answer only) with events, runs and the household answers, for model training outside Home Assistant.
- **Test device** option, and reminders under Settings → Repairs.
- **Knowledge is data**: kinds of appliances (`nilm/library/seed.json`) and known models (`nilm/library/models.json`, ten entries so far, each with its source) carry what the learning knows; a new model is a row of data checked against the manufacturer's documentation, not code.
- **One load, counted once**: devices whose power or energy moves together to the same value (indoor units of one multi-split heat pump, a car and its charger) are one appliance. A heat pump's own estimate is corrected to what the meter sees.
- **Three languages**: English by default; Swedish and Finnish for the pages, the repair notices, the entity names and the dashboard. Entity ids are the same in every language.
- **A note about support** on the setup and Configure pages, the Diagnostics view and in the README: not covered by the professional support of Cozify, a contribution to the ecosystem supported on a best-effort basis, open to the community.
- **Cost tab**: a period picker (today, 24 h, 7 d, month, year) that the total and every chart follow, with new cost and energy sensors for the last 24 hours, the last 7 days and this year (`partial` until the history covers the window).
- **Report a problem**: *Configure → Report a problem* prepares a finished mail to support@cozify.fi with the data needed to find the fault, sent by the user from their own mail app. The mail is plain text from top to bottom (a summary, the lists behind it and the latest events); a report file has all the details. Nothing is sent by the integration, and the meter's serial number is included so that support can find the device, but no address, Wi-Fi name, key, entity id or room name is. The subject is `Cozify HAN HomeAssistant: <area> (<version>)`. See `docs/PROBLEM_REPORT.md` and `docs/PROBLEM_REPORT_STANDARD.md` (shared with the Cozify HUB integration).
- **Hints must be possible**: a device that changed together with the consumption is only counted as a hint when its name allows it; a fridge thermometer is never a hint for a 6 kW three-phase step.
- **Tell about an appliance**: a name, the brand and model, and one free text per appliance (what, how, when), nothing technical. What is understood (word list in `nilm/library/words.json`, Swedish, Finnish and English) improves the first guess under the user's own name.
- **An appliance with its own meter** (a plug in front of it) is only named when the meter also saw the power.
- **Setup asks about the home**: adding a HAN continues to one optional step (appliance learning on or off, heating, big appliances) and brand and model. It ends with a page about the other features and where they are. Existing installations get the same guide under *Configure → Setup guide*, pointed out once under Settings → Repairs and by a button on the dashboard until it has been run.

- **Settings tab** on the dashboard: buttons to the settings (Configure) and to notices and repairs, and two switches (appliance learning, advanced tabs). Both start off. The Appliances tab is shown only when appliance learning is on.

## Compatibility

Nothing is renamed and no history is lost when upgrading from 1.0.14:

- Same domain (`cozify_han`), device identifier (MAC), entity unique ids, entity ids, names, device classes, units and state classes. Verified by `tests/test_compat_1_0_14.py`, which compares all 49 entities and the device with a snapshot recorded from 1.0.14 against the same mocked HAN.
- New entities for everyone: *Current Electricity Price*, *Data Source* (diagnostic), the switches *Appliance Learning* and *Advanced Dashboard* (both off) and the price and cost sensors (they show the HAN's own price until *Price and tariffs* is filled in). Everything else new appears only when appliance learning is switched on.
- Existing config entries get the HAN's serial number as their unique id at the first start; discovery recognises them by address meanwhile, so they are not offered again.
- Behaviour change: the live stream is on by default. Firmware without `/sse` answers 404 and is polled exactly as before (checked again every 15 minutes). It can be switched off under **Configure**.

## Testing

- 189 automated tests (pytest-homeassistant-custom-component): config flow and discovery, caching, SSE parsing, reconnect and fallback, price sensor, price and cost with the tariff guide, appliance learning, history learning with the recorder, naming entities, the dashboard websocket command, and the 1.0.14 compatibility check.
- New workflow `.github/workflows/tests.yml` runs them on every push and pull request, next to the existing hassfest and HACS validation.
- In daily use on a real installation (firmware 1.0.1.17, three phases, two EV chargers, sauna, heat pumps) since November 2026.

## Where to look

| Area | Files |
|---|---|
| Live stream | `stream.py`, `sensor.py` (`HanStream`, `Data Source`) |
| Discovery and setup | `config_flow.py`, `manifest.json` (`dhcp`, `zeroconf`), `__init__.py` |
| Price sensor and caching | `sensor.py` |
| Price and cost | `pricing.py`, `price_entities.py`, `config_flow.py` (options guide) |
| Appliance learning | `nilm/` (detector, signatures, store, meters, history), `nilm_runtime.py`, `binary_sensor.py`, `select.py`, `text.py`, `button.py`, `naming.py`, `services.yaml` |
| Dashboard | `dashboard.py`, `frontend/cozify-han-strategy.js` |
| Translations | `strings.json`, `translations/en.json`, `fi.json`, `sv.json` |
| Docs | `README.md`, `CHANGELOG.md`, `docs/APPLIANCE_LEARNING.md`, `docs/SEED_SOURCES.md` |

## Risk and rollback

The core sensors use the same code paths as before when the stream is off or unsupported. Appliance learning is opt-in and keeps its data in its own SQLite file (`.storage/cozify_han_appliances.db`). Reverting to 1.0.14 in HACS restores the previous behaviour; the two new entities then become unavailable and can be removed.
