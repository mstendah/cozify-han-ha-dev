# Release notes

This is the development copy of the [official Cozify HAN integration](https://github.com/cozify/han-home-assistant), based on the official version 1.0.14 (commit `0d27a23`). It has its own version numbers: 1.1.x adds features on top of the official 1.0.14.

Each version starts with a short summary and the answer to "Do I need to do anything?". Technical details follow for those who want them.

## 1.40.1 – 2026-12-13

**Far fewer "unknown appliance" messages, and nothing from another home.** The same kind of unknown load (for example a heater that switches on and off every minute) is announced once in a while instead of every time, small loads are only counted, and at most four are announced in an hour. When a HAN has its rooms chosen, only devices in those rooms are followed: a plug, a heat pump or a helper sensor with no room, for example from a second home, no longer feeds this home's learning.

**Do I need to do anything?** Only if you have a second home or a device that should be followed but has no room: give it a room in Home Assistant. Events are still listed and can be named as before; only the announcement is held back.

<details>
<summary>Technical details</summary>

- `nilm_runtime.NilmRuntime._announce_unknown`: no event under `LIST_MIN_W`, none for the same phase count and power (within 20 %) within `NOTIFY_SAME_H` (6) hours, at most `NOTIFY_MAX_H` (4) per hour. The `cozify_han_dev_unknown_appliance` event is the only thing held back; cycles are stored and listed as before.
- `_discover`: with `appliance_areas` set, an entity with no area is skipped (before, only entities in other areas were).
- Learning still runs for one HAN at a time (the oldest with learning on); the other HANs in the same home keep it off.
- Tests: `test_with_rooms_chosen_only_devices_in_those_rooms_are_followed`, `test_the_same_kind_of_unknown_event_is_announced_once_in_a_while`.

</details>

## 1.40.0 – 2026-12-08

**The shared library now carries what appliances look like on the meter.** With the shared library on, your named appliances (at least 5 runs each) share a rounded "signature": how many phases, roughly how many watts, how the power is split and how fast it rises, with no names, no times and no run lengths. Homes that pull the library can then recognise the same appliance the first time it runs. A signature is only published when at least five homes agree, and a shared signature suggests first: only well-supported ones name a cycle by themselves.

**Do I need to do anything?** No. Sharing stays off until you switch it on, and nothing is sent anywhere until Cozify has a receiving address.

<details>
<summary>Technical details</summary>

- `library_core.round_sig`, `clean_sig`, `merge_sigs`; `contribute.signature_of`; the preview shows phases and rounded power. Aggregation in `tools/build_community.py` (needs 5 agreeing homes, lists group sizes in the report).
- `nilm/signatures.py`: community signatures (`source="community"`), phase split compared sorted, early entries capped under the auto-label limit, the home's skip and wrong-guess answers respected; `engine.py` lets the home's own appliance win at the same power.
- Reviewed by an independent model for privacy and matching; its findings are fixed or written down in `docs/LIBRARY_SHARING.md`.

</details>

## 1.39.0 – 2026-12-08

**Entity names are English for everyone by default.** Changing the Home Assistant language no longer changes any entity name. If you want the names in Swedish or Finnish, choose it under *Configure → General → Entity names*.

**Do I need to do anything?** No. Installations that already exist keep the names they have.

<details>
<summary>Technical details</summary>

- The default of the `entity_names` option is `english` for new entries (it was "Home Assistant's language"); the migration for older entries is unchanged. Entity ids are unchanged in both modes.
- New `docs/ENTITY_NAMES_STANDARD.md`: the rule for every Cozify integration.

</details>

## 1.38.2 – 2026-12-07

**The question card stays short.** The extra "Other type" field only appears once you have started typing a name, as before.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- The conditional row for the free type text has the name-not-empty condition again.

</details>

## 1.38.1 – 2026-12-07

**The question card is calmer and shorter.** The frame is blue like the rest of the dashboard instead of yellow, and the name, make, model and type fields are one compact list.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- The frame is blue while a question is open and green when all is answered. The four fields are rows of one entities card, with the free type text as a conditional row.

</details>

## 1.38.0 – 2026-12-07

**The question about an unknown event is now one card.** The event, the answers you can tap, "Ask me later", "Never ask about this", and the name, make, model and type fields all sit in one frame instead of several boxes below each other.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- `luxPanel` can carry other cards in its own frame (`inside`, shown as button-card custom fields with a transparent card background); the naming section uses it. When there is no event the plain "all caught up" panel shows, as before.

</details>

## 1.37.3 – 2026-12-07

**Housekeeping, nothing changes for you.** The automatic check against the newest Home Assistant versions works again in the development copy.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- `tests/load_check.py` stays in the development copy, because the Tests workflow runs it; the production build leaves it out, as Cozify removed it there.

</details>

## 1.37.2 – 2026-12-07

**Under the hood, taking over Cozify's quality work (their Bronze quality scale update).** The integration now keeps its running state on the entry itself, registers its actions once, and names entities in the context of their device. Nothing changes in how it looks or what it does.

**Do I need to do anything?** No. Entity ids stay as they were.

<details>
<summary>Technical details</summary>

- Ported from the official pull request #17: `entry.runtime_data` (`HanData`), `coordinator.py`, `entity.py` (`has_entity_name`), actions registered in `async_setup`, `quality_scale.yaml` and the quality scale test.
- Our own parts follow the same pattern: the switches, numbers, binary sensors, selects, the library contribution and the described-appliance options read `runtime_data` instead of `hass.data`. The device name keeps the Dev suffix, so entity ids do not change.
- 262 tests pass on Home Assistant 2026.2 and 2026.7, and 714 dashboard templates run.

</details>

## 1.37.1 – 2026-12-07

**Housekeeping for the production build, nothing changes for you.** The own language model option and its test action now live in a file of their own that the production build leaves out, and the build no longer overwrites files that Cozify maintains.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- `language_model.py` holds the own language model; the lines that call it are between `# dev-only begin` and `# dev-only end` and are stripped by `tools/make_production.py`. The AI Task help stays in `ai.py` and is part of the production build.
- `tools/make_production.py` puts back Cozify's own files (README, CHANGELOG, the version, its tools, docs and workflows) after writing the component, so a build never overwrites a fix made in the official repository.
- Test and doc text no longer carries private names or development version numbers.

</details>

## 1.37.0 – 2026-12-07

**The effect tariff alarm now follows the way Finnish grid companies measure the power fee.** It watches the average power of 15-minute periods in a row, four by default (60 minutes), as in the Energy Authority regulation that applies at the latest from 2029. It warns when that average is heading above your limit, 8 kW by default, which is the national threshold: the fee is for the part above it. You can change the number of periods and the limit to match your grid company, which may start earlier with its own rule.

**Do I need to do anything?** No. If you had set your own limit it stays. Look at *Configure → Alarms* (or the Settings tab) to set the number of periods.

<details>
<summary>Technical details</summary>

- Quarters are by the clock, so the window slides one quarter at a time. A quarter counts for the month's highest window only when 80 % of it was read; a restart or a gap does not make a false peak.
- The running window is projected to the end of the current quarter at the present power, and must stay over the line for a minute before it warns.
- New setting `periods` (1 to 8, number entity and Configure field). The default limit is 8 kW when none was saved; 0 still means the month's highest window.
- Attribute `hour_average_w` is now `window_average_w`.
- Source: the Energy Authority's regulation on power-based transmission fees (small customers: highest average of four adjacent 15-minute periods in the month, 8 kW threshold, in force 2 Feb 2026, to be applied by 1 Jan 2029).

</details>

## 1.36.0 – 2026-12-07

**Everything is in Configure, even without the dashboard.** *Configure* now has **Alarms** (the warning level and the effect tariff limit) and **Dashboard** (where to add the ready-made dashboard, with a link to Settings > Dashboards).

**Do I need to do anything?** No. The dashboard still shows the same settings in a nicer form.

<details>
<summary>Technical details</summary>

- New options-flow steps `alarms` (writes the alarms' own storage through the runtime, so nothing reloads and the options stay unchanged) and `dashboard` (information only). Texts in en, sv and fi.
- A dashboard cannot be created from an integration through a public interface, so the step points to the dashboard dialog instead of creating it.

</details>

## 1.35.0 – 2026-12-07

**You choose the language of the entity names, as in the official 1.1.1 release candidate.**

Entity names are either English or in Home Assistant's language (Finnish, Swedish or English; any other language gives English names). A Cozify HAN added before this version keeps English names; a new one follows Home Assistant's language.

**Do I need to do anything?** No. To change the choice open **Configure → General → Entity names**. Entity ids, history and automations stay the same either way.

<details>
<summary>Technical details</summary>

- New option `entity_names` (`english` or `language`); the config entry moves to minor version 2 and an older entry gets `english` unless the option is already set.
- Merged from the official hotfix branch (1.1.1-rc1) with the names converted to the dev domain; tests added from there.

</details>

## 1.34.0 – 2026-12-07

**Alarms for the main fuse and the effect tariff, and settings in one place.**
- **Fuse overload:** a phase that carries more than the set share (90 % by default) of the main fuse for 10 seconds gives a warning, and at 100 % an alarm.
- **Effect tariff alarm:** warns when the average power of the current hour is heading above this month's highest hour (or above a limit you set).
- They show as two alarm sensors and as a red card at the top of the Overview, only while one is on. Every change also fires the event `cozify_han_dev_alarm`, so a notification can be sent with an automation. The limits are set on the Settings tab.
- **One place for settings:** the settings that are on the dashboard's Settings tab are no longer listed again in the device view.

**Do I need to do anything?** No. To get a notification on your phone, make an automation that starts on the alarm sensors or on the event.

<details>
<summary>Technical details</summary>

- `alarms.py` (logic with hold times, hysteresis, hour accounting by the clock, month peak kept in `.storage`), `alarm_entities.py` (`binary_sensor` Fuse Overload and Effect Tariff Alarm, `number` Alarm Warning Level and Effect Tariff Limit, the event). Reviewed by an independent Opus agent; its findings (DST hour, restart mid-hour, flapping, stale readings, entity lifecycle) are fixed and tested.
- The setting entities (`*_setting_*`) are hidden in the entity registry once per entity (`hidden_once`), still available to the dashboard and automations.
- Dashboard: alarm cards on the Overview (conditional) and an Alarms section on the Settings tab. Tests: 249 and 714 templates.

</details>

## 1.33.3 – 2026-12-07

**The question about an unknown event is easier to answer.** The buttons (the suggested names, Ask me later, Never ask about this) now come right under the details of the event, so you see the data while you decide. The free form for another name comes after them, with make and model side by side so it takes less room.

**Do I need to do anything?** No. Refresh the dashboard page after the update.

<details>
<summary>Technical details</summary>

- `frontend/cozify-han-dev-strategy.js`: order of the cards in the naming section; make and model in a horizontal stack; the custom type row only appears once a name is typed. Tests: 243 and 678 templates.

</details>

## 1.33.2 – 2026-12-07

**An invitation to join, and less technical text.** While you have not joined the shared library, the Appliances tab shows one glowing card at the top: "Help the appliance library grow", one tap to join. It disappears when you have joined. The line about when sharing starts is gone from the Settings tab.

**Do I need to do anything?** No. Refresh the dashboard page after the update.

<details>
<summary>Technical details</summary>

- `frontend/cozify-han-dev-strategy.js`: conditional invite card (switch off) first in the Appliances view; `share_wait` removed in all languages. Tests: 243 and 678 templates.

</details>

## 1.33.1 – 2026-12-07

**One switch for the shared library.** Share my appliances and Shared library are now one switch, **Shared library**: if you join, you give make, model and type (and a small anonymous usage summary) and you also get what other users share. It is off until you switch it on, and the card shows what you give and what you get.

**Do I need to do anything?** No. Refresh the dashboard page after the update.

<details>
<summary>Technical details</summary>

- `switch.py`: one `Shared Library` switch (`setting_share`); the `setting_use_library` entity of 1.33.0 is removed from the registry. `library_sync.py`: `use_library` follows `share`, the pull runs only when joined. Dashboard card with a living description. Tests: 243 on HA 2026.2 and 2026.7, 678 templates.

</details>

## 1.33.0 – 2026-12-07

**A shared appliance library.** Cozify HAN now recognises more appliances with a library that other users help to build. The library is downloaded about once a day from the project's repository, checked with a digital signature, and used after the built-in one. You can help it grow: a new switch on the Settings tab, **Share my appliances**, shares only the make, model and type of your appliances and a small anonymous summary of how they are used (typical power, length of a run, part of the day), never your own names, times, rooms or readings. It is **off until you switch it on**, and the card shows exactly what would be shared first. Nothing is sent yet: the receiving side does not exist, so the switch only prepares.

**Do I need to do anything?** No. Using the library is on by default and only receives. To help it grow, switch on Share my appliances on the Settings tab. A one-time notice tells you about it.

<details>
<summary>Technical details</summary>

- `library_core.py` (pure: checks, limits, ed25519 verification), `library_sync.py` (pull with ETag, 1 MB cap, random timing, `Store`, preferences), `contribute.py` (filters, usage summary with medians and coarse steps, rotating random id, dormant until `CONTRIBUTE_URL` is set), `appliance_types.py` (the type list, shared with the tools). Community entries are matched exactly and after the shipped catalogue (`signatures.set_community`).
- One switch (kept in `.storage`, no reload) with a living description on the Settings tab; first-run notice in en/sv/fi.
- `tools/build_community.py` (thresholds: listed from 2 homes, profile from max(3, 5 %), early below 10 homes, burst flags), `tools/sign_community.py`, `.github/workflows/library.yml` (does nothing until a receiver is configured), starter `nilm/library/community.json` and its signature. Design: `docs/LIBRARY_SHARING.md`.
- `make_production.py` leaves out the dev signature and takes the production public key from `production/library_public_key.txt`.
- Tests: 243 on HA 2026.2 and 2026.7, 690 dashboard templates.

</details>

## 1.32.5 – 2026-12-07

**One edit card for every appliance.** Fridges and freezers now have a name field like all other appliances and can be renamed. Make, model and type are filled in from what you have already told it (for example the Miele fridge and the Siemens oven), also when it was written in free text. If you have two appliances of the same kind, nothing is guessed from the other one.

**Do I need to do anything?** No. Refresh the dashboard page after the update.

<details>
<summary>Technical details</summary>

- `nilm_runtime.py`: `details_of` reads the fields, then a description of the same type under another name (only when no other appliance has that type), then the household answers. `async_rename` renames fridges and freezers (meter alias, labels, `thermal`), refuses a name used by another appliance (`name_taken`), allows a name that was removed earlier. `async_refresh_thermal` uses the alias.
- `text.py`: the name field is available for every picked appliance.
- Tests: a card test over named, measured and derived appliances, a two-fridge test; 221 pass on HA 2026.2 and 2026.7, 666 templates. An Opus helper agent reviewed the diff.

</details>

## 1.32.4 – 2026-12-07

**Make and model for every appliance.** An appliance that is seen in its own temperature (a fridge or freezer) can be given make, model and type too. Before, its card only had the type, and no Save button.

**Do I need to do anything?** No. Refresh the dashboard page after the update.

<details>
<summary>Technical details</summary>

- `frontend/cozify-han-dev-strategy.js`: the make and model rows are their own conditional card (shown whenever the appliance is picked), no longer inside the name card that is hidden for appliances that cannot be renamed; the Save button is also shown for them. Tests: 219 and 666 templates.

</details>

## 1.32.3 – 2026-12-07

**Text no longer cut off on a phone.** The descriptions on the Settings tab wrap onto a second line instead of being cut, and the two labels in "Where it went" are short again ("Always on" and "Unrecognised") so that they fit next to the chart.

**Do I need to do anything?** No. Refresh the dashboard page after the update.

<details>
<summary>Technical details</summary>

- `frontend/cozify-han-dev-strategy.js`: `luxButton` description wraps (`white-space: normal`, `minmax(0, 1fr)` grid column); `flow_base` and `flow_unknown` in en/sv/fi. Tests: 219 and 666 templates.

</details>

## 1.32.2 – 2026-12-07

**Same tabs as the Cozify Hub dashboard, and only Home Assistant's language.** With six or more tabs every tab gets an icon (the name stays as its label); with fewer tabs the names are shown as text. The dashboard has no language setting of its own any more and ignores an old one stored in a dashboard: it follows the language of Home Assistant, English if that language is not available.

**Do I need to do anything?** No. Refresh the dashboard page after the update.

<details>
<summary>Technical details</summary>

- `frontend/cozify-han-dev-strategy.js`: `tabIcons(views)` and `TAB_ICONS` (overview home, cost cash-multiple, appliances home-lightning-bolt, technology router-wireless, diagnostics stethoscope, settings tune-variant); `lang(hass)` ignores `config.language`; the language field is gone from the strategy editor.
- `tests/js/run-templates.mjs`: icons on every tab with 6 tabs and none below; a stored language is ignored. Tests: 219 and 666 templates.

</details>

## 1.32.1 – 2026-12-07

**A shorter Settings tab.** The five sliders are gone. One Price card shows the current margin, tax and monthly fees on one line and opens Change settings, where all price settings are together. The update interval is shown on the Change settings card.

**Do I need to do anything?** No. Refresh the dashboard page after the update.

<details>
<summary>Technical details</summary>

- `frontend/cozify-han-dev-strategy.js` (`settingsView`): removed the `numeric-input` tiles and their headings and strings; Price and Change settings cards read the number entities in a template. The number entities stay for automations.
- `tests/js/run-templates.mjs`: no slider on the Settings view, the Price card opens the integration page and is updated by all four entities. Tests: 219 and 666 templates.

</details>

## 1.32.0 – 2026-12-07

**Appliance types instead of rooms.** The type of an appliance is now picked from the 20 most common household appliances (washing machine, oven, hob, refrigerator ...), or typed in if yours is not on the list. Make, model and type are shown filled in where they are already known, for example from what you wrote in an appliance description. What you type in make, model and type is what can be shared with other users for learning; your own name for the appliance never is.

**Do I need to do anything?** No. If the dashboard texts are mixed between languages, remove the language setting from the dashboard so that it follows your Home Assistant language.

<details>
<summary>Technical details</summary>

- `naming.py`: `TYPES` (type to icon group), `guess_type`, `category_of_type`, `KIND_TYPE`. `nilm_category` (naming) and `nilm_edit_type` (change) are now type selects; new texts `nilm_type_custom` and `nilm_edit_type_custom` for a type that is not in the list.
- `NilmRuntime.details_of` fills make, model and type from the fields, else from the catalogue match of the description, else from the household models.
- `shared.py`: items with make or type typed in the fields are shared as typed.
- Strings and entity names in en/sv/fi. Tests: 219.

</details>

## 1.31.0 – 2026-12-07

**Make, model and type next to the name.** Changing an appliance now opens one card with its name, make, model and type already filled in, and one Save button. When you name a new event you can type make and model too (optional). Make and model help Cozify HAN recognise the appliance, and a make and model that the catalogue knows can be shared with others, without anything personal.

**Do I need to do anything?** No. Add make and model to your appliances when you have a minute: open Appliances, tap an appliance, fill in Make and Model, press Save.

<details>
<summary>Technical details</summary>

- New entities: texts `nilm_make`, `nilm_model` (naming), `nilm_edit_make`, `nilm_edit_model`, select `nilm_edit_type` (change). Picking an appliance fills the fields (`NilmRuntime.async_pick_edit`); Save renames, stores make and model with the user's descriptions (`described`, key `brand` plus the combined `model`) and changes the type of an appliance the user named (`Store.set_category`).
- Saving details updates the options without reloading the integration (the update listener sees the options already match).
- Strings and entity names in en/sv/fi. Tests: 218.

</details>

## 1.30.3 – 2026-12-07

**Clearer names in "Where it went".** "Always on" is now "Always on (standby)" and "Not identified" is "Not yet recognised", so it is clear that the second one shrinks as the learning improves.

**Do I need to do anything?** No. Refresh the dashboard page after the update.

<details>
<summary>Technical details</summary>

- `frontend/cozify-han-dev-strategy.js`: `flow_base` and `flow_unknown` in en/sv/fi. Tests: 217.

</details>

## 1.30.2 – 2026-12-07

**The Settings tab shows proper texts again.** Since the merge of Cozify's review fixes the Settings tab showed raw text keys such as "set_features". The texts are back in English, Swedish and Finnish, the sliders have short names, and a test now checks that every dashboard text exists in every language.

**Do I need to do anything?** No. Refresh the dashboard page after the update.

<details>
<summary>Technical details</summary>

- `frontend/cozify-han-dev-strategy.js`: restored the `settings` and `set_*` strings in en/sv/fi, added `n_setting_*` names for the five number tiles.
- `tests/test_dashboard.py`: every key the strategy uses must exist in all three languages. Tests: 217.

</details>

## 1.30.1 – 2026-12-07

**Fix for newer Home Assistant versions.** From Home Assistant 2026.7 the entity ids of the integration came out doubled. The device is now named "Cozify HAN Dev", so the ids stay as before.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- `sensor.py`: device name suffix " Dev" instead of " (dev)", so that Home Assistant strips the device name from the entity ids. `make_production.py` removes the suffix in the production build.
- Tests: 216, run on Home Assistant 2026.2 and 2026.7.
- `release.yml` runs its test job on Python 3.14, like the test workflow (3.13 could not install the test requirements, so no release was created).

</details>

## 1.30.0 – 2026-12-07

**What may be shared is brand, model and type, nothing else.** The new action `cozify_han_dev.export_shared` lists the appliances of a home as "Harvia, Kivi PI70, electric sauna heater". Your own names for appliances, the free text you wrote, rooms, times and readings are never in it. Only brands and models that the catalogue knows are listed, so nothing private can come along from a typed text.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- New `shared.py` with `shared_appliances(options)`: the household models (`household_models`, matched with `find_model`) and the described appliances (the catalogue entry that `describe.understand` finds); type names from the catalogue's kind. Unknown typed models are counted in `not_in_catalogue`.
- Service `export_shared` (response only, optional `entry_id`), registered in every build, production too.
- `docs/APPLIANCE_LEARNING.md`: the section "What can be shared between users".
- Tests: 216.

</details>

## 1.29.0 – 2026-12-07

**The fixes from Cozify's code review are in.** Remo Kallio reviewed the integration for release at Cozify and made changes in Cozify's repository (release candidate 1.1.0-rc2). They are all here now, so that this copy and Cozify's stay the same: the live stream no longer reconnects every 5 seconds and the pushed value wins; energy is counted even when the HAN has no price; appliance learning cannot take the meter down and runs for one HAN at a time, with one database per HAN; names and errors are escaped in the dashboard's HTML; prices fill from recorded energy where no price was recorded; the code, view paths and period keys are in English (`today`, `24h`, `7d`, `month`, `year`; views `cost`, `appliances`, `technology`); private details are gone from tests and data; Marketplace instead of HACS in the texts; and Cozify's wording of the support note.

**Do I need to do anything?** No. The period picker of the Cost tab now uses English keys internally; its buttons look the same. The dashboard views have English paths (`/cost`, `/appliances`, `/settings`), so a bookmark to an old Swedish path needs updating.

<details>
<summary>Technical details</summary>

- Source: `cozify/han-home-assistant`, branch `feature/next-release` (PR #13), commits from 63f9eee to 0e0d6dd, applied to this copy with the names changed back (`cozify_han` to `cozify_han_dev`). Three-way merges for the strategy and the translation files; the Settings tab, the hidden Appliances tab, the serial number in the report and the AI Task options were kept.
- `frontend/kostnad_standard.js` is now `frontend/cost_view.js` (Remo's English version); it no longer follows the Swedish Cost standard of the other dashboards.
- `learning` in `dashboard.meters()` means the runtime is running; `learning_elsewhere` says another HAN learns. The Appliances tab is shown when either is true.
- `tools/make_production.py` leaves `docs/MODEL_HANDOVER.md` out of the production build, as Remo did by hand.
- Not taken over here: Remo's edits of `README.md`, `CHANGELOG.md`, `hacs.json`, the screenshots, the integration icon and the release-watch workflow (these belong to the production repository; the dev README only got the new support wording and "Marketplace").
- Tests: 214, plus the template run `node tests/js/run-templates.mjs` (654 templates).

</details>

## 1.28.0 – 2026-12-07

**Change the common settings straight from the dashboard.** The Settings tab now has the update interval and the live stream switch (*Connection*) and the price extras (*Price*: margin, electricity tax, and the monthly fees of the energy and the transfer) as sliders and switches. They change the same settings as *Configure*, so the two always agree. House and rooms and the household stay in *Configure* for now.

**Do I need to do anything?** No. Changing a setting restarts the integration for a moment, as in *Configure*.

<details>
<summary>Technical details</summary>

- New `number.py`: `OptionNumber` entities (category config) for `update_interval` (stored as an integer), `price_margin`, `electricity_tax`, `fee_energy_month`, `fee_transfer_month` (stored as numbers; the price code reads them with `float()`); unique ids `{entry_id}_setting_{option}`.
- `switch.py`: a third switch, `prefer_sse`, which is on by default as in Configure.
- The strategy's `settingsView` adds the groups with `tile` cards and the `numeric-input` slider feature.
- Names in `entity_names.json` for sv and fi.
- Tests: 202.

</details>

## 1.27.0 – 2026-12-07

**Use your own language model server (optional, off by default).** Under *Configure → Integration* you can give the address of a local language model server that speaks the OpenAI format (for example llama-server or Ollama). When you describe an appliance, the model helps understand what kind it is and how long it runs. If an AI Task is also picked, the AI Task is used. Only the words you wrote about the appliance are sent, to your own server. Leave the field empty and nothing is sent.

**Test it first.** The action `cozify_han_dev.test_language_model` sends one example description to the server and shows the answer and how long it took. It changes nothing.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- Options `language_model_url` and `language_model_name` (general step). Request: `POST {url}/v1/chat/completions`, one user message (instruction, blank line, text, at most 400 characters), temperature 0, 160 tokens, stop at newline, 90 s timeout, no system message (as measured in the model project).
- `ai.parse_profile` keeps only a known kind (the model's categories mapped to the kinds of `words.json`) and a run length of 1-1440 minutes; brand, model, power and phases are not used yet. Any failure or invalid answer returns `{}` and nothing changes.
- Left out on purpose: the explain sentence (nothing in the integration shows one yet), a back-off after repeated failures (each description makes one request), and the problem report line for this setting.
- `AI_TASK = False` in the production build removes the fields, the call and the action.
- Tests: 201.

</details>

## 1.26.0 – 2026-12-07

**Use your own AI service (optional, off by default).** Under *Configure → Integration* you can pick one of the AI Task services of Home Assistant (for example Claude or Google). When you describe an appliance in your own words, that service helps understand what kind of appliance it is, when it is used and how long it runs. It only fills in what the built-in word list did not understand. Only the words you wrote about the appliance (name, brand, model, text) are sent, nothing else; with a cloud service they leave your home. Leave the field empty and everything stays local, as before.

**Short blips are no longer named by guess.** A coffee machine or kettle switched on for a few seconds was named "toaster" from a single earlier example. Events shorter than 15 seconds are now named automatically only from an appliance you have named at least three times, and a name learned from one single example needs a clearer fit. The rest stay unnamed for you to name.

**Do I need to do anything?** No. To try the AI service, pick it under *Configure → Integration → Your own AI service*.

<details>
<summary>Technical details</summary>

- New `ai.py`: `async_understand` calls `ai_task.generate_data` (structured answer: kind from `words.json`, night or day, minutes) with a 40 s timeout; `clean()` keeps only a known kind, `night`/`day` and a sane span. Any failure returns `{}`.
- `describe.understand(name, text, ai)`: the word list wins; the AI answer only fills a missing kind, time of day or duration. The answer is stored as `ai` on the described appliance and exported as `by_ai`.
- Option `ai_task_entity` (entity selector for the `ai_task` domain) in the `general` step; emptying it switches the feature off. `AI_TASK` in `ai.py` is set to `False` by `tools/make_production.py`, so the production build has neither the field nor the call.
- `NilmEngine.too_weak` in `reclassify`: events under 15 s need a signature with at least 3 examples; a signature with one example needs a score of 0.65.
- Tests: 196.

</details>

## 1.25.1 – 2026-12-07

**The Appliances tab shows only when appliance learning is on.** With learning off it only said how to turn it on; the switch is now on the Settings tab, so the tab is not shown until it is needed.

**The Cost tab is simpler.** The history charts (cost per day, week and month) are removed; the consumption and price graphs follow the chosen period, and that is all the tab needs. This also removes the empty gap on a wide screen.

**The Settings tab is clearer.** Two groups with a short description under each button: *Features* (the two switches) and *More* (change settings, report a problem, notices and repairs).

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- `costTab` no longer builds the history charts and `costView` is called without `history` (the parameter is kept for the other dashboards that use the same standard file).
- The strategy leaves out the view `apparater` when the meter's `learning` option is off. The texts `learning_off` and `learning_off_text` are no longer used on the dashboard.
- Tests: 189.

</details>

## 1.25.0 – 2026-12-07

**A Settings tab on the dashboard.** One tap opens the integration's settings (Configure) or the notices and repairs, and two switches turn appliance learning and the advanced tabs (Technology and Diagnostics) on or off, without going through the menus. It works in English, Swedish and Finnish.

**The serial number is in the problem report.** The mail to support and the report file now say which meter it is about, so that support can find the device. Network addresses, Wi-Fi name, keys and the names of rooms are still never included, and the texts on the page say so.

**Do I need to do anything?** No. Both switches start off, as before. Switching appliance learning on or off restarts the integration for a moment, like changing it under Configure. Refresh the page after changing the Advanced switch.

<details>
<summary>Technical details</summary>

- New `switch` platform with two entities per meter, `Appliance Learning` and `Advanced Dashboard` (names in en, sv, fi; ids in English). They write the options `appliance_learning` and `dashboard_advanced` (new); `dashboard_advanced` is read by the dashboard strategy through the websocket command, in addition to the dashboard's own `advanced` setting.
- Strategy: the view `installningar` (title "Settings"), with `settings`, `set_*` texts in all three languages.
- `report.py`: `_serial` reads the meter's `Serial Number` sensor and adds `data.meter.serial` after the scrubbing; the summary line "Meter" starts with it. The standard `docs/PROBLEM_REPORT_STANDARD.md` is changed: the device serial is the one identifier sent on purpose.
- Tests: 189 (a new file for the switches, a new test for the serial number; the privacy test still searches the whole report for the MAC address, host and entry id).

</details>

## 1.24.1 – 2026-12-07

**A quiet fix in the log.** When the integration was reloaded after Home Assistant had started, the log showed an error "Unable to remove unknown job listener". It did no harm, but it is gone now.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- The one-time listener for `homeassistant_started` (history backfill) is removed by Home Assistant when it fires; the unload step removed it a second time. `listen_once_safe` in `sensor.py` returns a remover that is safe after the event.
- Tests: 186 (two new in `tests/test_listen_once.py`).

</details>

## 1.24.0 – 2026-12-07

**English, Swedish and Finnish all the way.** English is the default. With Home Assistant set to Swedish or Finnish, the names of the sensors and controls are now in that language too, like the setup pages, the repair notices and the dashboard already were. The dashboard follows the language of the person looking at it.

**A note about support.** The integration now says, on its setup and Configure pages, on the Diagnostics view and in the README, that it is not covered by the professional support of Cozify: it is a contribution to the ecosystem by Cozify, supported on a best-effort basis and open to the community for further development.

**Do I need to do anything?** No. Entity ids do not change, so automations and dashboards keep working.

<details>
<summary>Technical details</summary>

- `entity_names.json` has the Swedish and Finnish names (87 of them); `CozifyBaseEntity.name` gives the name for `hass.config.language`, English when there is no translation. `suggested_object_id` is the English name, so a new installation gets the same entity ids in every language.
- Home Assistant has one language for entity names (the system language); only the dashboard can follow each user.
- The log messages that were in Finnish are in English.
- The note is the text `disclaimer` of the dashboard and is added to the descriptions of the steps `user`, `init` and `report`.
- A test checks that every text exists in all three languages, in the translation files and in the dashboard.
- Catalogue: Panasonic CS-NZ25VKE (single split) added; the misspelt alias of CS-TZ25WKEW removed.
- Tests: 184.

</details>

## 1.23.4 – 2026-12-07

- **The sensors no longer blink "unavailable".** A meter that several things read at once does not always answer in time. One missed reading used to make every sensor unavailable for a moment; now the earlier values are kept for up to a minute.
- **A car and its charger are counted once, also after a restart.** If the charging was already over when Home Assistant started, both were shown with the same energy. The pair is now found from the energy of the day.
- **Indoor units of one heat pump are found when the pump idles too**, not only when it runs.
- Two more models in the catalogue: the Wallbox Pulsar Max charger and the Panasonic CS-TZ25WKEW indoor unit.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- `async_update_data`: on a failed read the coordinator's earlier data is returned for up to `KEEP_ON_MISS_SECONDS` (60) and the miss is logged at debug level; after that `UpdateFailed` as before.
- `Meters.energy_read`: every ten minutes, a vehicle and a charger with at least 2 kWh today, the car at most 8 % below the charger and no other charger as close, three readings in a row, become a stored pair.
- `Meters.counters_read` compares two counters when both have moved 0.001 kWh since they were last compared (not since the last reading).
- The import counter does not step back by a rounding difference between the stream and a polled reading (Home Assistant warned that a `total_increasing` sensor was not increasing).
- `models.json` and `words.json` are read once, outside the event loop (Home Assistant warned about a blocking read).
- Tests: 181.

</details>

## 1.23.3 – 2026-12-07

On the Cost tab the charts for *Month* and *Year* could stay on "loading" for ever after the period was changed. They now start properly. The browser also always gets the current version of the tab's shared file after an update.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- `kostnad_standard.js`: each period's chart is wrapped in a `vertical-stack` inside its conditional card. An apexcharts-card placed directly in a conditional card was left with its update flag set and no chart when the condition became true while it was fetching.
- The strategy imports `kostnad_standard.js` with its own `?v=<version>`; a plain relative import was served from the browser's cache after an update.

</details>

## 1.23.2 – 2026-12-07

The Cost tab after its first day in use.

- The last 24 hours and the last 7 days are filled from what Home Assistant has already recorded, so they show real figures from the first day and not 0.00.
- This year starts from what this month already has, not from zero.
- When a period is not whole yet, the total says so ("collecting history") beside the figure.
- The lines in the charts stop at now, the tab shows its name like the other tabs, and the three history charts have small headings like the rest of the dashboard.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- `RollingMeter.seed`: at start the hours of the last 7 days that we did not count ourselves are read from the recorder (hourly `change` of the import counter times the hourly `mean` of the total price). An hour without a recorded price is left out, and `partial` stays true until the history reaches back the whole window.
- `kostnad_standard.js`: the total reads the attribute `partial` of the cost or energy sensor of the period and adds the "collecting history" text.
- Tests: 176.

</details>

## 1.23.1 – 2026-12-07

**A problem report is plain text from top to bottom.** The packed block at the end of the mail is gone: nobody wants to send information they cannot read. The mail now has your own words, the summary, the lists behind it and the latest events, one per line, all readable. A mail link has a limited length, so the mail has the latest events only; the report file from the same page has everything, as plain text too.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- `report.details()` writes the settings, the measured devices, the hints, the described appliances and the latest events as text. The mail tries 40, 25, 15 and 8 events with the lists, then 8 and 0 without, until the link is at most 6000 characters; the summary always fits.
- The file ends with the whole report as indented JSON between the marker lines; the mail has neither the JSON nor the markers. `report.decode` and `tools/decode_report.py` read that JSON, and still read the packed block of 1.22.x.
- One send page (`report_fits`); `report_file` is gone.
- `docs/PROBLEM_REPORT_STANDARD.md` is now version 3.

</details>

## 1.23.0 – 2026-12-07

**A Cost tab on the dashboard.** One row of buttons picks the period: today, the last 24 hours, the last 7 days, this month or this year. The total cost and the electricity used for that period are shown large, then power and price right now, then the charts, which follow the same buttons, and last the cost per day, week and month.

To make that possible there are new sensors: cost and electricity used for the last 24 hours, the last 7 days and this year, and electricity used today and this month.

**Do I need to do anything?** No. The new sums start counting when you update, so 24 h and 7 d show "collecting history" in part until a day and a week have passed, and this year counts from today.

<details>
<summary>Technical details</summary>

- `select.…_cost_period`: options `Idag`, `24 h`, `7 d`, `Månad`, `År`, the same words in every language because cards compare against them; the buttons show translated texts. Default `Idag`, kept over a restart.
- Sensors: `cost_24h`, `cost_7d`, `cost_year`, `kwh_today`, `kwh_24h`, `kwh_7d`, `kwh_month`, `kwh_year`. They exist without appliance learning.
- `RollingMeter` keeps one sum per hour for 7 days; the hour a window begins in counts by the part inside the window. `Electricity Cost 7d` keeps the hours over a restart in an attribute that is not recorded. `partial` is true until the history covers the window.
- `CostMeter` has the period `year` and `since`, the day the adding up began; the yearly cost adds the fixed monthly fees for the whole months since then and this month so far, and is `partial` unless it began on 1 January.
- The tab is built with the shared `frontend/kostnad_standard.js` (the Kostnad standard, also used by the Cozify Hub dashboard and the same look as the user's own cost tabs). Added to that file, all optional: `texts` for translated button texts, titles, chart title endings, the "collecting history" text, the history heading and the decimal sign.
- Without button-card or apexcharts-card the tab uses built-in cards in the same order.
- Tests: 174.

</details>

## 1.22.4 – 2026-12-07

With the readable summary added in 1.22.3, the data block no longer fitted in the mail of a home with many appliances, and the mail asked for the file instead. The summary is now shorter and the block is packed tighter, so both fit again.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- The block uses the URL-safe base64 alphabet (`+` and `/` each took three characters in a mail link); `report.decode` and `tools/decode_report.py` read both alphabets.
- The summary names at most 12 appliances, counts the events as named, recognised and unknown, and shows the latest two warnings.
- The mail tries 60, 30, 20, 12, 6 and 0 events.

</details>

## 1.22.3 – 2026-12-07

**You can read what a problem report sends.** The mail now has a summary in plain text: the meter and its firmware, how the readings arrive, today's consumption, your appliances, the household answers and the latest warnings. The block at the end is the same data, complete and packed so that it fits in a mail, and the report file shows all of it in readable form.

Also: the meter's wired network address is left out of the report (it was sent as 0.0.0.0 from a meter on Wi-Fi, and would have been the real address on a wired one), and the English heading beside the period picker, which was cut on a phone, is now "Where it went".

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- `report.summary()` builds the text from the same JSON as the block, so names are hidden in both when the user turns them off. The mail tries 60, 30, 12 and 0 events as before, now with the summary counted in.
- The file has the block and then the same JSON indented, under "The same data, readable".
- Private meter values are matched whatever their case, and any key ending in `ip` is left out (`conf_ethIp`).
- `docs/PROBLEM_REPORT_STANDARD.md` is now version 2.
- Dashboard strategy: the text `flow_title` in English.
- Tests: 171.

</details>

## 1.22.2 – 2026-12-07

*Where the electricity went* has a period picker: today, the last 7 days or this month. Three small buttons sit beside the heading, so the view is no longer than before.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- New entity `select.…_consumption_period` (`nilm_period`: `today`, `week`, `month`); the choice is not kept over a restart.
- Each appliance has `energy_week_kwh` and `energy_month_kwh`, *Consumption Today* has `week_total_kwh` and `month_total_kwh`, and *Always On Power* has the same two energy attributes, so the chart card can read one attribute per period.
- Dashboard strategy: one chart per period in conditional cards on the select; the list shown without the chart card follows the same choice.
- Tests: 169.

</details>

## 1.22.1 – 2026-12-07

Two corrections to *Report a problem* after the first test on a real home.

- Names of rooms and of other devices are no longer in the report. A device that only changed at the same time as the consumption (a hint) was sent with its name; it is now "device 1", "device 2". Your own appliances are still named, unless you turn that off.
- The function is part of the production version too. It is a support function, not a test function.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- `report._learning`: names that are not in `appliances()` (hints, measured devices that are not shown, labels with `label_src` `context`) go through `device()`, whatever the names switch says.
- `tools/make_production.py` no longer sets `PROBLEM_REPORT` to false.
- Tests: 168.

</details>

## 1.22.0 – 2026-12-07

**Report a problem.** When something is wrong, *Configure → Report a problem* gives you a finished mail to support@cozify.fi: you choose what it is about, write what happened, and the data needed to find the fault is already in the mail. Home Assistant sends nothing. Your own mail app sends the mail, and you see everything in it first. Serial number, network addresses, Wi-Fi name, keys and the names of rooms and other devices are never included. See [docs/PROBLEM_REPORT.md](docs/PROBLEM_REPORT.md).

**A heat pump with several indoor units gets a name of its own.** When the rooms' units turn out to report the same outdoor unit, they become one appliance called "Heat pump" (with the brand, if you gave one under *Household*), not one of the rooms' names. Rename it on the dashboard if you like; the name is kept.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- `report.py`: `async_build` makes the subject (`Cozify HAN HomeAssistant: <area> (<version>)`), the mail text and a block of base64, zlib-compressed JSON between `-----BEGIN COZIFY HOMEASSISTANT REPORT-----` and `-----END ...`. A `mailto:` link longer than 6000 characters gets fewer events (60, 30, 12, 0), then no block and a request to attach the file. The file is served by an authenticated view through a signed link valid 30 minutes.
- Options flow: menu item `report`, steps `report` and `report_fits` / `report_file`. Finishing saves the options unchanged, so nothing reloads.
- Private values are left out by key, and free text (log lines, errors) is scrubbed for addresses, serials, entity ids and ids. A test builds a report and searches all of it for the test meter's serial, MAC, host and entry id.
- `tools/decode_report.py` decodes a saved mail (also quoted or with CRLF) or the file, and can save a test fixture. The format is shared with the Cozify HUB integration: `docs/PROBLEM_REPORT_STANDARD.md`.
- The constant `PROBLEM_REPORT` turns the feature off; the production build sets it to false.
- `_name_group`: when a pair of estimating devices (role climate) with different names is found, all devices of the group get one name, stored in `meter_names`; one unit's stored days follow the name. A name the group already has is kept when another unit joins.
- Tests: 167.

</details>

## 1.21.6 – 2026-12-07

Indoor units of one heat pump are counted once. With a multi-split heat pump every indoor unit reports the outdoor unit's power and energy, so three rooms each showed the same consumption and the three were added together. Devices whose power or energy today moves together to the same value are now one appliance.

Also new: a heat pump only estimates its own consumption. When the compressor changes power, the house changes by the real amount on the meter, so the integration now learns how far off the estimate is and shows the real power and energy. A plug or a charger measures, and is left as it is.

**Do I need to do anything?** No. It is found by itself, usually within an hour or two of use, and remembered over restarts. The appliance keeps the name of one of the rooms; rename it on the dashboard if you like (for example "Heat pump").

<details>
<summary>Technical details</summary>

- `Meters._check_twins`: besides the rule for a car and its charger (both above 300 W within 15 %), two devices that both changed by at least 5 W in the same minute and landed on the same value (max(2 W, 2 %)) get a hit. `Meters.counters_read` does the same for the devices' own energy counters, read every ten minutes (both moved, same value within max(0.002 kWh, 2 %)), which also works when the devices report no power.
- Three hits make a pair, unless they moved to different values more than a quarter as often. Pairs are stored in the new table `twins` and loaded at start.
- Days already stored under the other rooms' names are no longer shown as rows; they are part of "Not identified" in the week and month table.
- `Meter.scale()`: for a device on the same Home Assistant device as a climate entity, the sum of the regression slopes per phase (meter watts per reported watt) once there are 12 minute observations and the sum is between 0.4 and 2.5; otherwise 1. It is applied to the power shown, the energy added up, the device's own energy counter and what is subtracted from the meter. Learning needs minute-to-minute changes of at least 300 W, so a unit that only idles is not corrected.
- Tests: 160.

</details>

## 1.21.5 – 2026-12-07

A tidy-up after a walk through every view on a phone and on a wide screen.

- The week and month table shows only the appliances the home has now. A plug that was renamed no longer appears under both names, and an appliance such as the dishwasher is no longer pushed out of the list.
- A fridge seen in its own temperature showed yesterday's energy as today's for the first minutes after midnight. It now starts at zero.
- *Needs attention* no longer says "Everything works" together with a warning.
- All chart titles look like the other headings, and on the overview the price chart comes first with the phases and the days beside it.
- A long button name wraps instead of being cut, and two meters of the same appliance are one row under *Metered devices*.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- `periods()` keeps rows whose name is in `appliances()` (at most 20); `period_rows` still has every stored name for an appliance's own details.
- The derived (temperature) appliances carry the day they were read for; `energy_kwh` and `cost_of` give 0 and no cost until the first reading of the new day.
- Dashboard strategy: `heading` cards instead of card titles for the apexcharts, statistics and history graphs; overview sections reordered; `white-space: normal` on the button name.

</details>

## 1.21.4 – 2026-12-06

Hints that cannot be true are no longer counted. A hint is a device in Home Assistant that changed at the same moment as the consumption did. A fridge thermometer that began to cool during a sauna evening was counted as a hint for the sauna's 6 kW pulses, and the list showed "Fridge, 3-phase, 6.3 kW". A device whose name means a fridge or freezer, a sauna or a charger is now only a hint for consumption such an appliance can have.

The list of hints is also gone from the dashboard, since there was nothing to do with it. What a hint leads to is still where you can act: a suggested name on an unknown event, and the buttons on a guess marked with "?".

**Do I need to do anything?** No. Impossible hints already collected, and names given from them, are removed at the first start.

<details>
<summary>Technical details</summary>

- `name_fits` (`nilm/signatures.py`): the name's category (cooling, sauna, ev) and the starter signatures of that kind give the range, twice their tolerance; a heater with elements may also be one or two elements. Any other name is not judged.
- The check is made when a hint is counted (`_hint`, `late_hint`), so an impossible pair never reaches five hits.
- `purge_impossible` at start removes such counts from the table `assoc` and resets cycles named or suggested from them (`label_src` `context` or `auto:hint`) to unknown.
- The hint list is no longer on the dashboard: nothing in it could be acted on. The same rows are in the answer of `export_cycles` (`hints`), two sensors of one device as one row.
- Tests: 155.

</details>

## 1.21.3 – 2026-12-06

The button *Wrong guess* on a guess marked with "?" is now called *Wrong or unknown*. It is also the right button when you do not know what the appliance is: its events become unknown again and are asked about later.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- Text change only, in English, Swedish and Finnish (`fix_wrong`, `fix_wrong_q` in the dashboard strategy). The behaviour is the same as in 1.21.2.

</details>

## 1.21.2 – 2026-12-06

*Tell about an appliance* now has a field of its own for brand and model, between the name and the description. The brand and model make a description exact instead of vague: a known model gets the right figures at once, and an unknown one can be looked up in the manufacturer's documentation and added for everyone.

Also new: a guess marked with "?" can be called wrong. *Wrong guess* sends its events back to be asked about and stops that guess for that kind of consumption; the same consumption may come back later as another appliance.

**Do I need to do anything?** No. Descriptions already written keep working, with the model in the text.

<details>
<summary>Technical details</summary>

- Step `describe`: new optional field `appliance_model`; a described appliance is stored as name, model and text. The model is looked for in both the field and the text. Only a name (no model, no text) removes the appliance.
- `export_cycles`: each item of `described` has `brand_model` (as typed) next to `model` (the catalogue entry it matched, or null).
- Wrong guess: for an appliance that is a guess, the remove button is now *Wrong guess*. Its cycles become unknown again and the starter signature is not matched for that kind of cycle (same number of phases, power within about 20 %, and the neighbouring steps) any more (table `wrong`). The name is not put on the rejected list, so the same appliance can still be guessed for another kind of cycle. For an appliance you named, the button is still *Remove*.
- Two appliances the home is known to have (a named model or a description) that fit a cycle about as well (within 0.1 in score) leave the event to be asked about instead of picking one. Seen live: a dishwasher's heating steps were named after the washing machine, both about 2 kW on one phase.
- Miele G 6995 SCVi XXL: `power_w` 1950 and `measured` from a whole Automatic programme (heating at 1.96-1.98 kW three times, pump about 130 W, about 1.3 kWh).
- 2 new tests (152 in all).

</details>

## 1.21.1 – 2026-12-06

Nine more known models, each checked against the manufacturer's documentation: Jura E8, Miele TWE720 WP (heat-pump dryer), Miele G 6995 SCVi XXL, Miele WMH 121 WPS, Miele K 28202 D, Miele FN 28262, and Siemens BF634RGS1 (microwave), HM876GDS6S (oven with microwave) and EX677LYC1E (induction hob). A heat-pump dryer has no 2 kW heater, so the generic dryer guess is switched off for a home that has one.

**Do I need to do anything?** No. If you have one of these, write the model under *Configure → Household* (or *Tell about an appliance*).

<details>
<summary>Technical details</summary>

- `models.json`: new fields `skip_base` (the generic starter of the kind is wrong for this model and is not guessed) and `confirmed` (`exact`: from the model's own document; `family`: from sister models of the same series). A row without `power_w` holds facts only and adds no signature.
- Jura E8: 1450 W (exact), measured 1.39-1.49 kW. Miele TWE720 WP: T1 heat pump, total rated load 1.10 kW on sister models (family), `skip_base`. Miele G 6995 SCVi XXL: 2.1 kW on sister models (family). Miele WMH 121 WPS: total rated load 2.10-2.40 kW (exact). Miele K 28202 D: rated current 1200 mA (exact), no step power given. Miele FN 28262: rated current 1300 mA, 0.83 kWh per 24 h (exact), no step power given. Siemens BF634RGS1: connection rating 1220 W (exact). Siemens HM876GDS6S: 3600 W (family) and EX677LYC1E: 7.4 kW, zones of 2.2 and 3.3 kW (family); both facts only, since one step has no fixed size.
- 1 new test (150 in all).

</details>

## 1.21.0 – 2026-12-06

Tell about an appliance in your own words. A new page, *Configure → Tell about an appliance*, has a name and one free text: what it is, how and when it is used, brand and model. Nothing technical is asked and everything is optional. What the integration understands makes the first guess better and puts it under your name; the rest is kept as written.

**Do I need to do anything?** No. Try it with the appliances the learning gets wrong.

<details>
<summary>Technical details</summary>

- Options step `describe` (option `described`: a list of name and text). The same name again changes a description; an empty text removes it.
- `nilm/library/words.json` (data): words for kinds of appliances, the time of day and durations in Swedish, Finnish and English. `describe.py` reads the kind (the longest matching word; the name before the text), night or day, durations ("an hour", "1-2 h", "40 min") and a known model from the text.
- A description that names a kind becomes a starting signature `desc:<name>` under the user's name, built from that kind's starter signature (or the known model), with the time of day and a duration range from the text. The generic starter of that kind is no longer guessed. A description that is not understood changes nothing.
- `export_cycles` returns `described` (the text as written and what was made of it), so the word list and the model catalogue can grow from real descriptions.
- 3 new tests (149 in all).

</details>

## 1.20.1 – 2026-12-06

A setup guide you can see. A HAN that was added before the guide existed (or was upgraded from an earlier version) now says so: a message under Settings → Repairs and a button at the top of the dashboard, both gone once the guide has been run. The guide ends with a page about what else the integration can do and where to find it. Also: an appliance with its own meter is no longer named when the meter saw nothing (a toaster on the coffee machine's phase was named after the coffee machine while the plug in front of the coffee machine showed 0 W).

**Do I need to do anything?** Open *Configure → Setup guide* once. Every question can be left empty.

<details>
<summary>Technical details</summary>

- Options menu: new first item `guide` (appliance learning on or off, then the household steps, then `more`). Finishing it sets `setup_done`. Adding a new HAN ends with the same `more` page and sets `setup_done`.
- `more`: where price and tariffs, house and rooms, household, the integration settings, the ready-made dashboard with its advanced layout, and the services *Learn from history* and *Export appliance events* are.
- The repair issue is now about the setup guide and is shown for every HAN that has neither run the guide nor answered the household questions and is not a test device (before: only with appliance learning on).
- Dashboard: one button at the top of the overview while the guide has not been run; it opens the integration's page.
- Evidence rule: a cycle of 60 s or more that matches a signature whose appliance is also a measured device without a role (a plug) keeps the name only when that device drew power between 60 s before the cycle and 60 s after it. Shorter cycles are not checked (a plug reporting every 30 s misses 10-second pulses), and only events happening now are.
- 2 new tests (146 in all).

</details>

## 1.20.0 – 2026-12-06

Knowledge about appliances is now data. What a sauna heater is like, when a dishwasher runs and what a known model draws live in two data files that ship with the integration; the code only has general rules that read them. A new step asks for brand and model, and adding a HAN now asks three short questions about the home.

**Do I need to do anything?** Optional: *Configure → Household* → next → write brand and model of what you know (for example "Harvia Kivi PI70").

<details>
<summary>Technical details</summary>

- `nilm/library/seed.json` (version 3): new fields `kind` (replaces the table in the code), `elements` and `hours`. `nilm/library/models.json`: known models with facts from the manufacturer's documentation; first entry Harvia Kivi PI70 (6.9 kW, three 2300 W elements). Described in `docs/APPLIANCE_LEARNING.md`, with how a model is added (always checked against the manufacturer's documentation).
- Brand and model: step `household_models` after the household step (options `household_models`, one text per ticked kind). A typed model found in the catalogue (by brand and model, model or alias) adds a starting signature `model:<id>` with the model's power and an 8 % tolerance. `export_cycles` returns `household.models` and `household.known_models`.
- Elements: a signature with `elements` (the sauna starter, a known model, and any three-phase sauna, heater or water heater you named) that ended a cycle within 20 minutes takes a pulse on one or two phases whose power per phase is within 15 % of a third of its power. Two phases win over another match; one phase only when nothing else fits. The evidence rules still apply (a cold sauna is not the sauna).
- Time of day: `hours` is added to the score (dishwasher heating +0.12 at night; oven, hob plate, kettle and microwave -0.15).
- Setup: adding a HAN (manually or discovered) continues to a step `home` (appliance learning on or off, heating, appliances) and, when appliances are ticked, brand and model. All of it can be left empty: the entry is then created exactly as before. Existing installations are not asked; they get the reminder under Settings → Repairs when appliance learning is on.
- 1 new test (144 in all).

</details>

## 1.19.2 – 2026-12-06

Three reminders and one tidy-up. Home Assistant now tells you (under Settings → Repairs) when a house that learns appliances has not answered the household questions, and when a plug seems to sit in front of an appliance you have named. A HAN on the test bench can be marked as a test device so the dashboard does not show it as a house. When a measured device is renamed, its earlier events and days follow the new name.

**Do I need to do anything?** No. If you have a HAN only for testing: *Configure → House and rooms* → *Test device*.

<details>
<summary>Technical details</summary>

- Repair issue `household_unanswered` per entry with appliance learning and no household answers (not for test devices); removed when answered.
- Repair issue `same_appliance` when a measured device without a role names a cycle twice at a power and phase where one of the user's signatures fits; removed when the device is renamed.
- Option `test_device` in the house step; the dashboard strategy leaves such entries out unless every entry is one or the entry is picked in the dashboard's settings.
- Renaming a measured device moves its cycle labels and its stored days to the new name (days of both names are added). After a start, events named after a measured device that no longer exists under that name are decided again.
- 2 new tests (143 in all).

</details>

## 1.19.1 – 2026-12-06

Fixes found with the first real pulses after 1.19.0. An appliance could be shown as running for hours because one of its off-steps was missed; a pulse was lost when the level had drifted a little just before it; a small appliance (the fridge) showed no week or month in its details. The export now also has one row per use of an appliance, and old events that a measured charger explains are no longer asked about.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- Detector: a level that drifts less than a step for three readings is followed instead of keeping a transition open (seen live: 475 to 527 W, then a 2.1 kW pulse that was lost).
- Engine: two or three off-steps within 30 s are taken together to undo one on-step, as on-steps already were (the phases of one load read a sample apart left the on-step open).
- Running: an open on-step older than the longest time the starter signature allows is not that appliance.
- Details of an appliance read its week and month from every row, not from the ten biggest shown in the table.
- `export_cycles` also returns `runs` with `run_columns` (name, start, end, pulses, on_seconds, wh): named cycles of one appliance within its hold time (5 minutes; 20 for programs and saunas) are one run, and the energy is the sum over the pulses. `tools/fetch_cycles.py` writes them to `runs-YYYY-MM-DD.csv`.
- After a start, unknown events of 3 kW or more are compared with the recorded power of the measured chargers (5-minute statistics): when a charger drew at least 60 % of the event's power at that time, the event is masked with the charger's name.
- 3 new tests (141 in all).

</details>

## 1.19.0 – 2026-12-06

Short pulses are now seen. A coffee machine's heater, or any thermostat, switches on for 10 to 30 seconds at a time; with a reading every 10 seconds such a pulse never "settled", so one coffee was stored as one wrong event or as nothing. A measured device (a plug in front of an appliance) can now be given your own name: give it the name of an appliance you already named and the two become one, measured exactly.

**Do I need to do anything?** Only if a plug measures an appliance you have named: pick the plug on the appliances page, type the appliance's name and press *Rename*.

<details>
<summary>Technical details</summary>

- Step detector: a phase that leaves its level by at least the threshold and returns to within half a threshold of it is a finished pulse. An on-step is emitted at the first high sample and an off-step at the first sample after the last high one, with the median of the high samples as the size. A sample below 60 % of the pulse's top is a reading across an edge and is not a level. A pulse seen in one sample only must be at least three thresholds (240 W) high. A level that only wandered and came back ends the transition. Longer steps settle as before.
- Checked against a real session (Jura E8, 2026-12-06 09:47 UTC, a plug as ground truth): four pulses, 80 s of heating, 31.7 Wh against the plug's 29 Wh (a reading across an edge counts whole). Before: one event of 8 Wh under another name. The session is a regression test, also started right after a reload.
- Personal signatures have no shortest duration any more (they kept a longest one, except for thermostat loads).
- A measured device can be renamed from the dashboard (`meter_names` in the database). With the name of a named appliance it is that appliance: one entity, energy from the device's counter.
- A plug that rises and falls within a minute twice is a pulsing load: it is never subtracted from the meter (its readings lag) and counts as running for 3 minutes after its last pulse.
- The on/off entity of an appliance that no longer exists (renamed, merged, removed) is removed from the entity registry.
- 5 new tests (138 in all).

</details>

## 1.18.0 – 2026-12-06

The learning now looks at the evidence before it names a big load. A sauna heater, a car charger and a water heater can all draw about 7 kW on three phases, so the power alone cannot tell them apart. A charger that measures itself is never guessed from a step on the meter, the sauna is only named when its temperature sensor shows it is warm or warming, and the appliance you named yourself always wins over a starter guess. When nothing supports a name the event is left for you to name. A new page, *Configure → Household*, asks how the home is heated and which big appliances it has: what you leave unticked is never guessed.

**Do I need to do anything?** Open *Configure → Household* and answer the two questions (a minute). Earlier automatic names of loads above 3 kW are decided again once after the update, so a few events may come back as questions.

<details>
<summary>Technical details</summary>

- Household: options step `household` with `household_heating` (district, electric, heat_pump, other) and `household_appliances` (ev, sauna, air_heat_pump, water_heater, floor_heating, car_heater, dishwasher, washer, dryer). Starter signatures of unticked kinds are skipped in matching, in the one-tap suggestions and in what is shown as running. With district heating a room getting warmer is not matched to runs as an electric heater. Nothing is skipped before the questions are answered. A name typed by the user always works.
- Evidence before score: a starter match at a power where one of the user's signatures fits (same phases, power within 1.5 times its tolerance, shape not far off) takes the user's name. Above 3 kW, starter matches of different kinds within 0.1 in score leave the event unknown. A match of the kind `ev` is not used while a charger is measured: the event is masked when a charger changed power within the late window, else left unknown. A match of the kind `sauna` needs a sauna temperature (entity or name with sauna/bastu/kiuas) of at least 40 °C or rising 1.5 °C in 15 minutes when one exists; live events only.
- Thermostat loads (categories sauna, heating, water): personal signatures no longer have a duration range, so 20-second pulses and the first hour of heating are the same appliance. A sauna's pulses within 20 minutes are one run in the pattern and in "running".
- Meters are not loads: a device with three per-phase power sensors, three voltages and nothing to control is not followed when its manufacturer is Cozify or it has no room. When a device has a total power sensor, its per-phase power sensors are not followed (they counted the device twice). A device without a name is not followed.
- One-time on upgrade (database version 5): automatic names (`auto:seed`, `auto:personal`) of cycles of 3 kW or more are removed and decided again with the user's signatures; `metered` names that are a Cozify HAN are removed.
- Events to name are listed biggest first (was newest first).
- `export_cycles` also returns `household` and `measured` (names of measured devices). `tools/export_cycles.py --all` writes every cycle with the service's columns; new `tools/fetch_cycles.py` fetches them over the REST API into a dated CSV (`HA_URL`, `HA_TOKEN` from the environment).
- 7 new tests (133 in all).

</details>

## 1.17.1 – 2026-12-06

A fridge or freezer that is found from its own temperature sensor is now described as that ("Seen in its own temperature") instead of as measured by a device. The name field is hidden for appliances that cannot be renamed, and the fridge gets its last days in the week and month views at once.

**Do I need to do anything?** No. The fridge is named after its temperature sensor; rename that device in Home Assistant if you want another name.

<details>
<summary>Technical details</summary>

- New source `derived` for appliances seen in their own temperature (was `measured`).
- The text entity for a new name is unavailable while a measured or derived appliance is picked, and the dashboard hides it then.
- The fridge's energy of the earlier whole days that were read (up to two) is stored for the week and month views; stored days are never replaced.
- A device's model is no longer asked of child devices (a deprecation warning in the Home Assistant log).
- 1 new test (126 in all).

</details>

## 1.17.0 – 2026-12-06

The appliance events the learning has stored can now be read out through a service, `cozify_han_dev.export_cycles`. It is meant for training and checking a model on another computer, without copying the database file from Home Assistant by hand.

**Do I need to do anything?** No. Nothing changes unless you call the service, and it only reads.

<details>
<summary>Technical details</summary>

- New service `export_cycles` (answer only). Fields: `days` (optional, everything stored when left out), `offset` and `limit` (default 500, at most 2000) for reading a long list in parts. The answer has `total`, `offset`, `columns` and `rows`, oldest first.
- Columns: `id`, `start`, `end`, `dp1`-`dp3`, `dq1`-`dq3`, `rise`, `sig_id`, `score`, `label`, `label_src`, `status`. `label_src` tells how an event got its name; only `user` is confirmed by a person.
- The answer contains the names you gave your appliances. It goes only to whoever calls the service in your Home Assistant.
- 1 new test (125 in all).

</details>

## 1.16.4 – 2026-12-06

The details of an appliance now describe how it is used, because that is what you recognise it by: how often it runs, how regularly, for how long, how much it draws, on how many phases, whether it starts at once or ramps up, whether it is pure heat or has a motor, at what time of day, and its latest starts. The consumption is one line below. *It is right* is shown only for a guess marked with "?", and *Rename* and *Remove* only for appliances that are not measured by a device.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- `Appliance To Change` has the new attribute `pattern` (`runs`, `per_day`, `minutes`, `power_w`, `every_min`, `part`, `phases`, `instant`, `resistive`, `last`), from the named cycles of the last 14 days, or from the temperature runs for a fridge or freezer. `every_min` is given when at least 60 % of the gaps between starts are close to the typical gap.
- Pressing *It is right* on an appliance that needs no confirming now says so, instead of "Pick an appliance first".
- 1 new test (124 in all).

</details>

## 1.16.3 – 2026-12-06

A fridge or freezer with a temperature sensor inside is now found from the temperature alone. The live test of 1.16.0 showed that a compressor of about 100 W is too small to be seen reliably as a step in a whole house, while the temperature shows every run clearly.

**Do I need to do anything?** No. The sensor's name must tell what it is (fridge, freezer, kyl, frys, jääkaappi, pakastin).

<details>
<summary>Technical details</summary>

- Every 10 minutes the 5-minute statistics of such sensors are read for three days. The appliance runs while the temperature falls (at least 0.4 °C over 10 minutes or more). Its power is the median of what the house draws more during the runs than just before them; it is accepted between 20 and 500 W when the house draws more in at least 60 % of the runs. The lowest reading of each five minutes is used, so short spikes of other appliances do not disturb it. `thermal_note` in the status sensor tells what was found.
- The appliance is shown as measured: running now, energy and cost today from the length of today's runs. A fridge guessed from the starter library is hidden next to it. The status sensor lists these appliances as `thermal`.
- 1 new test (123 in all).

</details>

## 1.16.0 – 2026-12-06

Appliances are now also found from whole series: if a temperature turns the same way after most runs of one kind of power step, and not at other times, that step is named after the temperature. A fridge with a temperature sensor inside is found from its compressor runs; the same works for a freezer, a water heater or a heat pump against the room temperature. No model is needed, only what Home Assistant has already recorded.

**Do I need to do anything?** No. The comparison runs at start-up over the last three days. An appliance found this way is marked with "?" until you confirm it.

<details>
<summary>Technical details</summary>

- For every followed temperature (5-minute statistics) and every kind of run (phases and power bucket, at least 10 runs of 5 minutes or more): the change of the temperature while the appliance ran minus its change in the same time before, read five minutes late. The temperature follows the runs when it turns by 0.2 °C or more the same way in at least 70 % of them, and at least 30 percentage points more often than for the same runs moved in time. A sensor is given to one kind of run only.
- The matched runs are named (`auto:series`), and new runs of that kind are named when they end. The rules are kept in the table `series` and shown as `series` in the attributes of the learning status sensor. A sensor of a fridge, freezer, sauna or water heater gives its own name; a room temperature gives "room: heating" or "room: cooling".
- 2 new tests (122 in all).

</details>

## 1.15.7 – 2026-12-06

The cost for 7 days and for the month is shown only when it is known for every day. Days read from history have no price, so a charger with 100 kWh showed the cost of today alone.

**Do I need to do anything?** No. The cost appears by itself once the period consists of days counted live.

<details>
<summary>Technical details</summary>

- `usage_since` returns no cost for an appliance when any day with at least 0.05 kWh has no stored cost.

</details>

## 1.15.7 – 2026-12-06

The cost of the last 7 days and this month is now right for devices that measure their own power; it showed only today's cost. The details of a tapped appliance close by themselves after five minutes.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- Past days are costed hour by hour: the energy counter's hourly change times the total price of that hour (the HAN's recorded energy price plus margin, transfer and tax as set now). Stored days keep their kWh; only a missing cost is filled in. Hours before the price sensor existed have no cost.
- The picked appliance is one setting shared by every phone and computer, so it is cleared after 300 seconds.

</details>

## 1.15.6 – 2026-12-06

The week and month views and the always-on level no longer start empty: they are filled from what Home Assistant has already recorded. Tap an appliance card to see its details: power now, consumption and cost today, the last 7 days and this month, and its runs. The cards show the cost on a line of its own, so nothing is cut off.

**Do I need to do anything?** No. The history is read once at start-up, for up to 35 days back.

<details>
<summary>Technical details</summary>

- Per past day: the total from the import counter's statistics, always-on from the lowest hourly mean of the total power, measured devices from their energy counters, and the appliances from the cycles in the learning database (scaled to fit the meter). Days that are already stored are not changed.
- Today's always-on level is taken from today's hours so far instead of waiting for ten quiet minutes.
- Tapping a card picks the appliance in `Appliance To Change` (tapping it again closes the details); the select has the details as attributes. Rename, confirm and remove are now under the details instead of in a section of their own. Tapping an appliance in the chart opens Home Assistant's own dialog.
- A standby level that wanders a little (less than 25 W or 30 %) no longer counts as a change, so a TV cabinet idling at 52–68 W stays off.
- 1 new test (120 in all).

</details>

## 1.15.5 – 2026-12-06

Two more fixes from the live test: a plug whose power is not recorded in the history showed too little energy and stayed "Running" on standby.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- A measured device with an energy counter of its own (`state_class: total_increasing` on the same device) uses the counter for today's energy: the reading now minus the reading at midnight from the hourly statistics.
- A load under 100 W that has stayed at the same level for half an hour is standby, also right after a restart when its highest power is not known yet.

</details>

## 1.15.2 – 2026-12-06

Fixes found when 1.15.0 was tested on a real installation.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- Today's energy of measured devices was not read from history at start-up (it ran before Home Assistant had started). It now runs when Home Assistant has started, and reads the times in every format the recorder uses.
- Standby is told from running right after a restart: the highest power of each measured device in the last two weeks comes from the statistics, or from three days of history for sensors without statistics, and is remembered.
- The names of recognised appliances are shown in the dashboard's own language (the user profile), also when Home Assistant itself is in another language.
- An EV appliance you named from its events stayed on the dashboard next to the measured chargers. It is hidden now.
- Fewer weak suggestions on the question card: at most two guesses from the library, then your own appliances.
- A deprecation warning about `model` on child devices is gone.

</details>

## 1.15.0 – 2026-12-06

A large step towards consumption that explains itself. Each Cozify HAN is now a house with a name and its own rooms, the dashboard shows what is always on, the last week and month per appliance, and you can rename, merge, confirm or remove appliances. Heat pumps and other devices that measure their own power are shown, wash and dish programs count as one run, and the names of recognised appliances follow the language of Home Assistant.

**Do I need to do anything?** Open **Configure → House and rooms** once: give the place a name and tick the rooms its meter measures. With one HAN everything works without it. The week and month views fill up from today on.

### Houses

- **House and rooms** (Configure): the name of the place and the rooms measured by this meter. Rooms named after the house ("Cottage, kitchen") are ticked by default. A room belongs to one meter; devices in other houses' rooms are not followed. This replaces *Areas NOT on this meter*; saved exclusions are kept until you save the new step.
- The name can be given when a HAN is added.
- With several HANs the dashboard has one tab per house; the house's other views open from buttons on it.
- With several HANs, a repair issue lists rooms that have devices but belong to no meter. Diagnostics shows how many devices the meter never reacts to.

### Finding and showing consumption

- **Rhythm**: an on-step that has lasted longer than the appliance ever runs is no longer shown as that appliance, and an appliance that ran within the last 30 minutes is believed sooner when it starts again.
- **Programs**: the steps of a wash or dish program less than 20 minutes apart are one run (`runs_today`, `last_run_start`, `last_run_end`, `last_run_kwh`), and the appliance stays on between its steps.
- **Always on**: the lowest ten-minute level of the house today, without measured devices, is shown as its own part of the chart instead of "Not identified" (new sensor `Always On Power`).
- **Measured devices**: heat pumps and plugs with their own power sensor are shown even when the meter rarely "answers" their changes (that test is now only used for hints).
- **Fits the meter**: appliances known from their cycles are estimates; when they add up to more than the meter has left after the measured devices, they are scaled down.
- **Week and month**: a table with kWh for the last 7 days and this month per appliance, with the month's cost (attributes `week` and `month` of `Consumption Today`).
- **Guesses are marked**: a recognised appliance has a "?" after its name until you confirm it.
- **Change or remove an appliance**: pick it, then rename (the name of another appliance merges the two), confirm or remove. A removed name is not guessed again.

### Language

- The dashboard follows the language of the user profile (or the dashboard's `language` option). The names of recognised appliances come in Swedish, Finnish or English after the language of Home Assistant itself (Settings → System → General); earlier they were always Swedish. Entity names stay English.

<details>
<summary>Technical details</summary>

- Options: `appliance_areas` (list of area ids); `appliance_exclude_areas` is still honoured and removed when *House and rooms* is saved. Config flow: optional `name` in the user and discovery steps.
- New entities (with appliance learning): sensor `Always On Power`; select `Appliance To Change`; text `New Appliance Name`; buttons `Rename Appliance`, `Confirm Appliance`, `Remove Appliance`.
- Learning database: tables `usage` (per day and appliance, kept 400 days) and `rejected` (removed names).
- Not in this version: the status chips' link to Diagnostics does not work on a dashboard with several houses, and the built-in-cards layout (without button-card) does not have the week table or the change section.
- 7 new tests (119 in all).

</details>

## 1.14.0 – 2026-12-06

Appliances are now told apart by the shape of their start, not only by power and phases, and naming an unknown event takes one tap. A sauna and an EV charger can draw the same power on the same phases, but the sauna starts at once and is purely resistive, while a charger ramps up and is spread evenly over the phases. The question card now reads as a sentence ("Today 18:02 something started that drew 4.5 kW for 12 min"), says how often it has happened, and offers up to three names as buttons.

**Do I need to do anything?** No. The shape is filled in from the events you have already named. This version includes the fixes of 1.13.3, which was not released on its own.

<details>
<summary>Technical details</summary>

- Personal signatures remember the phase split (share on L1, L2, L3), the rise time and reactive/active power of the on-step, as running means. The score is multiplied by how well each fits (never below 0.3 per feature, so one odd reading does not rule an appliance out). Database version 4 rebuilds the signatures from the named cycles.
- Three new buttons, `Suggested Name 1` to `3`: each names the picked event with the offered name (the hint from a device first, then the best matches, then your own appliances). `Event To Name` has the new attributes `choices`, `similar`, `start`, `end`, `power_w`, `phases` and `waiting`.
- On the dashboard the name field is for "something else", *Save name* appears once a name is written, and the two quiet buttons are *Ask me later* and *Never ask about this*.
- 2 new tests (112 in all).

</details>

## 1.13.3 – 2026-12-06

Two false "Running" states are gone, and a recognised sauna heater is counted as the sauna you named instead of getting a card of its own. A plug that only feeds standby (a TV cabinet idling at 50 W) is now off; it is on when it draws real power. And a power step that comes from an EV charger changing its power is no longer shown as another appliance, such as the sauna.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- A measured device is running above 30 W and above 30 % of the highest power it has shown.
- An open on-step is not shown as a running appliance when a measured device rose by about the same power within 150 s (cloud sensors report late), or, for steps of 1 kW or more, when a charger changed its power or became unavailable within 150 s.
- A recognised sauna or EV charger is merged into your own appliance of that kind: its energy and running state count there (1.13.2 hid it only when the categories matched exactly).
- 2 new tests (110 in all).

</details>

## 1.13.2 – 2026-12-06

EV chargers and smart plugs are shown as appliances right away, with today's energy read from the history Home Assistant has recorded. In 1.13.1 a charger appeared only after its phase split had been learned, which needs the charging to start or stop a few times; a car that was already charging stayed "Off". Now a charger or plug is on as soon as it draws power, with its power, energy and cost today. A recognised sauna guess is no longer shown next to your own sauna.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- A measured device with the role `charger` or no role is shown once it has drawn 100 W (or used 20 Wh today), unless it is in an excluded area, the meter never reacts to it, or it shows the meter itself. A car's own sensor is still shown only once its phase split shows that the meter follows it. Subtracting a device from the readings still waits for the learned phase split.
- Of two devices that report the same load, the charger wins, then the more descriptive name ("Wallbox Left, Polestar" rather than "Left").
- At start-up, today's energy and cost of each measured device are calculated from the recorder (its power since midnight, at the price of each moment), so a restart or an update no longer loses the morning. Without the recorder, counting starts at start-up as before.
- 2 new tests (108 in all).

</details>

## 1.13.1 – 2026-12-06

EV charging is now counted once and shown as the charger. When a car and its charger both report the charging, the charger is the appliance (it is the one on this meter; the car's own sensor also shows charging somewhere else). Two cars charging at the same time no longer confuse the learning, and the chart *Where the electricity went today* shows kWh.

**Do I need to do anything?** No. The phase split of measured devices is learned again from scratch (a few charging starts and stops). Until then charging is still part of "Not identified".

<details>
<summary>Technical details</summary>

- Measured devices get a role from their integration: `charger` (Wallbox, OCPP, Easee, Zaptec, go-e and others) or `vehicle` (Polestar, Tesla, Volkswagen group, BMW, Kia/Hyundai and others). Of two devices that report the same load, the charger is subtracted and shown; the car's sensor is left out.
- Phase shares are learned only from minutes where one load changed (a device alone, or a device together with its twin). The stored shares are cleared once (database version 3), because earlier minutes mixed two chargers.
- An EV appliance you named from its events is replaced by the measured charger, and a recognised guess of a sauna or EV charger is not shown next to your own. Appliance entities that are no longer found become unavailable and leave the dashboard.
- Serial numbers ("SN 1415323") are removed from device names.
- 1 new test (106 in all).

</details>

## 1.13.0 – 2026-12-06

Appliances are now found without you naming them, and a new panel shows where today's electricity went. A device that measures its own power, such as an EV charger or a smart plug, becomes an appliance by itself as soon as the meter is seen to follow it: it is on while it draws power and shows its power, energy and cost today. Until now such a device was only subtracted from the readings, so charging the car showed nothing. Appliances the integration has recognised at least five times in 30 days get a card as well. Under the cards, *Where the electricity went today* splits today's consumption into the appliances and the part that is not identified yet.

**Do I need to do anything?** No. Names recognised automatically are guesses from typical appliances and can be wrong; your own names always win.

<details>
<summary>Technical details</summary>

- New sensor `Consumption Today` (kWh): total from the import counter, attributes `known_kwh`, `unknown_kwh` and `appliances` (name, kWh, cost). The dashboard shows it as a sankey chart when the `sankey-chart` card is installed, otherwise as glowing bars.
- Appliance entities have the new attributes `source` (`named`, `measured` or `recognised`) and `power_w` (measured devices).
- A measured device that matches an appliance you named (same number of phases, power within 25 %) uses your name instead of getting a second card.
- Energy of measured devices is added up from their own readings and kept over a restart (table `daily` in the learning database).
- Two devices that report the same load (a car and its charger, within 15 % for three minutes) are counted and subtracted once.
- The learned phase shares of a measured device are scaled to add up to 100 %, so a slow sensor no longer leaves part of the load in the readings.
- 2 new tests (105 in all).

</details>

## 1.12.2 – 2026-12-06

The chart *Price and power, today* no longer draws the power as a flat line to the end of the day. It stops at the present moment; only the price continues, because the price of the coming hours is known.

**Do I need to do anything?** No. Reload the dashboard page after the update.

<details>
<summary>Technical details</summary>

- The power series of the apexcharts card had the default `extend_to: end`, which repeats the last value up to the end of the 24 h span. It is now `extend_to: false`.

</details>

## 1.12.1 – 2026-12-05

The appliance learning now ignores devices that the meter never reacts to. A device in another building, or one with no load behind it, used to be suggested as the cause of events ("LV"). Now only devices whose changes are followed by a power event on this meter are used, so it works in every home without any setup.

**Do I need to do anything?** No. The check runs by itself and needs about a day of data. Devices you list yourself under *Devices that give hints* are always used.

<details>
<summary>Technical details</summary>

- For each followed device the integration counts its changes in the last 30 days and how many had a power event within 15 seconds. A device with at least 30 changes and a power event next to fewer than 8 % of them is left out as a hint source. The check is repeated every 10 minutes and is shown as `unreliable` in the attributes of the learning status sensor.
- The hint counts already learned stay; they are only not used while the device is left out.
- 1 new test (103 in all).

</details>

## 1.12.0 – 2026-12-05

Naming appliances is now one question at a time. The *Appliances* tab shows the event it most wants to know about (when it happened, how many kW, how long it ran and, if a device changed at the same moment, what it probably was), with a name field and three buttons: **Name it**, **Not now** and **Ignore**. The next event follows by itself. Temperature sensors of fridges, freezers and the sauna now suggest their own name ("Kitchen fridge") instead of the name of the room.

**Do I need to do anything?** No. If part of your Home Assistant belongs to another building, add its rooms under *Configure → Integration → Areas NOT on this meter*, so that devices there are not suggested as the cause of an event.

<details>
<summary>Technical details</summary>

- New button `Skip Event` (`nilm_skip`). The event to ask about is picked automatically: the newest one with a suggestion, else the newest. Naming or ignoring an event picks the next one. Skipped events are not picked again until Home Assistant restarts.
- The name field is filled with the suggestion; the category is guessed from the name. The category selector is no longer on the dashboard (the entity remains).
- The list of all unknown events is no longer on the *Appliances* tab; `Unknown Appliance Events` still has it, and the number waiting is shown under the question.
- Temperature hints from a device or sensor whose name contains fridge, freezer, sauna and similar words use that name (without "Temperature", "Ruuvi" and so on).
- 2 new tests (102 in all).

</details>

## 1.11.2 – 2026-12-05

*Price and tariffs* is now a short guide in four steps: your amounts, then the kind of transfer tariff (flat, day and night, or seasonal), then only the fields that tariff needs, then the cheap hours and price colours. The old single form could not show the tariff choice in the Home Assistant app on a phone.

**Do I need to do anything?** No. Saved prices are kept and shown as the starting values. Open *Configure → Price and tariffs* to fill them in.

<details>
<summary>Technical details</summary>

- `pricing` (margin, contract fee, tax, transfer fee) → `tariff` (menu) → `tariff_flat`, `tariff_day_night` or `tariff_season` → `limits` (cheap hours, low and high price). The settings are saved at the end, so closing the dialog early changes nothing.
- A flat tariff clears the second transfer price; the day and winter fields appear only where they are used.
- The option keys are unchanged, so nothing is migrated.
- Tests: 100 in all, one of them runs the guide through the same REST interface the app uses.

</details>

## 1.11.1 – 2026-12-05

You can now type decimal numbers with either a comma or a point in *Price and tariffs*, so keyboards that only have a comma (for example Finnish and Swedish phone keyboards) work.

**Do I need to do anything?** No. If you have already saved prices, they are kept and shown as before.

<details>
<summary>Technical details</summary>

- The number fields in *Price and tariffs* are now text fields that are read as numbers, accepting `2,5` and `2.5`. The number field of the Home Assistant app could not take a decimal comma on some phone keyboards.
- A value that is not a number (or is negative) shows the error "Write a number, for example 2.5 or 2,5" (also in Swedish and Finnish).
- One new test (98 in all).

</details>

## 1.11.0 – 2026-12-05

What the electricity really costs. The Cozify HAN reports the energy price; your bill also has the seller's margin on the spot price, the transfer price (flat, day/night or seasonal), the electricity tax and monthly fees. Enter them once and the integration shows the total price, the cost today and this month, the cost of each recognised appliance, and when electricity is cheapest.

**Do I need to do anything?** To see the real price and cost, open **Settings → Devices & services → Cozify HAN (dev) → Configure → Price and tariffs** and fill in the figures from your electricity contract and your grid company, VAT included. Without them everything works as before and the cost is counted at the HAN's price. *Configure* now starts with a choice between *Integration* (the settings as before) and *Price and tariffs*.

<details>
<summary>Technical details</summary>

- New sensors: `Total Electricity Price` (c/kWh; attributes `energy`, `margin`, `transfer`, `tax`, `tariff` and all known slots as total prices in `prices`), `Total Electricity Price Per kWh` (EUR/kWh, to pick as the price in the Energy dashboard), `Electricity Cost Today` and `Electricity Cost This Month` (each new kWh of the import counter at the total price of that moment; kept over restarts; the month includes the monthly fees spread over its days), `Cheapest Period Start` (the cheapest run of N hours still to come) and, with a day/night or seasonal tariff, `Current Tariff` (`day`, `night`, `winter_day`, `other_time`).
- New binary sensor `Cheap Electricity Now`: on during the N cheapest hours of the day by the total price (N is *Cheap hours per day*, default 6).
- Settings (*Price and tariffs*): margin on the spot price (not used with a fixed price), transfer tariff with its prices, daytime hours (default 7–22) and winter season (default 1.11–31.3), electricity tax, the two monthly fees, cheap hours, and the low and high price limits used for the colours on the dashboard (default 10 and 20 c/kWh).
- Seasonal tariff: winter day is the winter season, Monday to Saturday, in the daytime hours; everything else is other time. Public holidays are not handled.
- Appliances: each named appliance has `cost_today` (each cycle at the total price of the time it started) and `currency` as attributes.
- Dashboard: the price is the total price, with the tariff under it; the power tile shows the cost today; appliance tiles show energy and cost; a "Cheap electricity now" chip at the top; *Technology* has a *Price and cost* panel with the parts of the price, the costs and the cheapest period; the price colours follow your limits.
- `pricing.py` holds the arithmetic without Home Assistant; 21 new tests (97 in all).
- Not in this version: cost per appliance for the month, and Swedish power tariffs (a fee on the month's highest hourly power).

</details>

## 1.10.0 – 2026-12-05

The ready-made dashboard is calmer, shorter and more luxurious, after a full test on a phone and a computer, and it now looks like the Cozify Hub dashboard. At the very top, a flame and the name of every appliance that is running, and a chip when the meter or the live stream has stopped. Appliances are compact glowing tiles, three per row on a phone. Naming shows the events worth naming in a glass panel, and the category is worked out from the name. *Technology* and *Diagnostics* are glass panels with coloured status dots, and *Needs attention* glows red or green.

**Do I need to do anything?** No. Dashboards made from *Cozify HAN (dev)* update by themselves.

<details>
<summary>Technical details</summary>

- Dashboard (luxury cards): status chips (running appliances; "Meter not answering" or "Live stream down", which opens *Diagnostics* with *Advanced*), hidden with card visibility when there is nothing to show; compact appliance tiles (running, today's energy or off); a naming panel with the unknown events, their suggestions and the picked one highlighted, then *Event To Name*, *Appliance Name* and the two buttons (no category field); *Technology*: live stream, learning, metered devices (only those subtracted or being learned, the rest counted) and hints as glass panels; *Diagnostics*: *Needs attention* (meter not answering, cloud not connected, live stream error, voltage outside 207–253 V, a phase's maximum at 90 % of the main fuse), connection, phases, energy and device.
- Price chart: the axes show their units (kW, c/kWh), and the price's legend dot has the colour of the price now.
- The strategy waits for button-card and apexcharts-card at the same time (at most 1.5 s) instead of one after the other.
- Appliance learning: unknown events under 0.3 kW are counted (`unknown_small` on the status sensor) and no longer listed for naming or in *Event To Name*, so the larger ones are not drowned by fridges and standby loads.
- A named appliance whose category is left as *Other* gets one from its name (Swedish, Finnish and English words, for example "bastu", "laddbox", "tvätt", "astianpesukone", "kylskåp", "varmvatten", "värmepump").
- At startup, hint counts of devices that are no longer followed and suggestions that no followed device gives are removed (for example the CPU temperature, excluded in 1.8.1).
- New tests for small events, the category from the name and removing stale hints (76 in all).

</details>

## 1.9.1 – 2026-12-05

Housekeeping release: the integration icon now has the size Home Assistant expects, and the integration is listed under Energy → Meters & monitoring. No change in how the integration works.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- `icon.png` and `brand/icon.png` resized from 292×292 to 256×256 (fixes the `BRAND_IMAGES` warning from Hassfest and HACS).
- `manifest.json` now has `categories: ["energy.meters_monitoring"]` (fixes the HACS warning "The integration manifest has no categories").
- Removed the workflow `hassfest.yaml`: it ran the same check as the Hassfest job in `validate.yml` and used `actions/checkout@v4`, which caused the Node.js 20 deprecation warning.

</details>

## 1.9.0 – 2026-12-05

The live stream (SSE) is now on by default, with polling as before when the firmware does not have it or the stream stops. This version also prepares the production release for Cozify's official integration: a script builds it from this copy with the production names, and a test checks that every entity from the official 1.0.14 stays the same.

**Do I need to do anything?** No. If you had switched the live stream off, it stays off.

<details>
<summary>Technical details</summary>

- `prefer_sse` defaults to on (`DEFAULT_PREFER_SSE` in `const.py`); an explicit choice in the options is kept.
- `tools/make_production.py` writes this integration into a checkout of `cozify/han-home-assistant` as `custom_components/cozify_han` with the production names, copies the tests, tools, docs and test workflow, and uses `production/CHANGELOG.md` and `production/README.md` for the release notes and README. It stops if any dev name is left.
- New test `test_compat_1_0_14.py`: all 49 entities of the official 1.0.14 (snapshot in `tests/data/`) keep their unique id, entity id, name, device class, unit and state class, and the device keeps its identifier, name, model and manufacturer.
- Tests mock the HAN as firmware without `/sse` unless a test provides the stream itself.

</details>

## 1.8.1 – 2026-12-05

Appliance learning no longer subtracts the meter from itself. If another integration also shows the Cozify HAN (for example the official integration or a hub), its power sensors were taken for metered devices and subtracted from the HAN readings. The computer's own sensors (such as the CPU temperature) are no longer used as hints. Small fixes to the ready-made dashboard.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- Discovery skips devices and entities named like a Cozify HAN (any integration), power a charger offers or a device exports (`*_offered`, `*_export`), and the platforms `systemmonitor`, `glances`, `hassio`, `netdata`, `proxmoxve` and `rpi_power`.
- A followed power sensor whose minute average matches the HAN total or one of its phases (within 25 W or 3 %, above 150 W) for at least three minutes, and mostly so, is treated as a copy of the meter: it is never subtracted and never names a cycle. The status sensor marks it with `mirror: true`; the dashboard shows "the meter itself".
- *Event To Name* shows "–" instead of "unknown" when nothing is picked; picking "–" clears the form.
- Dashboard: the key figures span the full width on wide screens; the English label of the busiest phase fits on phones.

</details>

## 1.8.0 – 2026-12-05

A ready-made dashboard: add it in a few clicks and it finds the meter's entities itself. The normal layout is for everyday use (power, price, phases, consumption per day and the appliances it recognises); switch on *Advanced* to add the Technology and Diagnostics tabs. Unknown appliance events can now be named straight from a dashboard, without scripts or developer tools.

**Do I need to do anything?** Only if you want the dashboard: **Settings → Dashboards → Add dashboard → Cozify HAN (dev)** (Home Assistant 2026.5 or later; on older versions create an empty dashboard and set its raw configuration to `strategy: {type: custom:cozify-han-dev}`). Your own dashboards are not changed.

<details>
<summary>Technical details</summary>

- Dashboard strategy `custom:cozify-han-dev`, served by the integration from `/cozify_han_dev/cozify-han-dev-strategy.js` and loaded on every page (no resource to add). Registered in `window.customStrategies`, so Home Assistant 2026.5+ lists it under *Community dashboards*.
- Options (strategy editor or YAML): `advanced` (Technology and Diagnostics tabs), `luxury` (glowing cards when `button-card` is installed, `apexcharts-card` adds today's 15-minute prices; built-in cards otherwise), `language` (`sv`, `fi`, `en`; default: Home Assistant's language), `entry_id` (which meter, when there are several).
- Views: *Overview* (power, price, busiest phase against the main fuse, phase gauges, price and power today, consumption per day from long-term statistics), *Appliances* (recognised appliances, naming, unknown events; explains how to turn learning on when it is off), *Technology* (HAN WebUI, Learn from history with progress, live stream, learning status, metered devices, hints), *Diagnostics* (connection, phases, energy, device).
- New websocket command `cozify_han_dev/dashboard`: each meter with its entities keyed by role (from the unique ids), so renamed entities keep working.
- Naming from a dashboard (when appliance learning is on): `select` *Event To Name* (the 10 latest unknown events), `text` *Appliance Name* (filled in with the suggestion), `select` *Appliance Category* (decides the icon), `button` *Name Event* and *Ignore Event*. A clear message is shown when no event is picked or the name is empty.
- `frontend`, `http` and `websocket_api` added to `after_dependencies`.
- New tests for naming, the websocket command and serving the strategy.

</details>

## 1.7.0 – 2026-12-05

A new sensor shows what appliance learning is doing: which devices it follows, which metered devices it has learned and subtracts, which hints it has picked up, and the result of the last *Learn from history*. The serial number and MAC address no longer stay "unknown" when the HAN is slow to answer after a restart.

**Do I need to do anything?** No. The sensor is `Appliance Learning Status` on the HAN device (only when appliance learning is on).

<details>
<summary>Technical details</summary>

- New diagnostic sensor `Appliance Learning Status`: state = number of followed devices. Attributes (not recorded): `cycles` (counts per status), `followed` (per kind), `metered` (name, current watts, learned phase shares in %, observations, subtracted), `subtracted_w`, `hints` (top 10 co-occurrences with phases and approximate power), `named_appliances`, `model_loaded`, `last_history` (summary and time of the last `learn_from_history`). Refreshed in the background every minute and after each detected cycle.
- The first read of `/han` at startup is tried three times, 2 s apart. `Serial Number` and `MAC Address` fall back to the latest `/han` status from polling or the live stream, and the config entry's unique id is set from it as soon as it arrives.
- `Unknown Appliance Events` reads from the same background cache instead of the database. It updates with every HAN reading, and a database query on the event loop could hold up Home Assistant for up to a second ("Updating state ... took 0.999 seconds").
- Learning from history shows its progress on the status sensor while it runs (`history_running`: days done, days in total, cycles found so far). It is cleared when the run ends, and the result stays in `last_history`.
- New tests for the status sensor and for a HAN that does not answer at startup.

</details>

## 1.6.0 – 2026-12-05

Appliance learning now uses the other devices in your Home Assistant by itself: plugs and EV chargers that measure their own power name cycles directly and are subtracted from the HAN readings, and switches, heat pumps and temperatures (such as a sauna warming up) become hints that learn to name cycles. While the cars charge, the rest of the house is no longer hidden. The built-in starter library has been updated from published Finnish and research sources.

**Do I need to do anything?** No, it is on by default. If the same Home Assistant also runs another building (a second house, a summer cottage), list its areas under Configure → *Areas NOT on this meter*.

<details>
<summary>Technical details</summary>

- New options: `appliance_auto_hints` (default on), `appliance_exclude_areas`, `appliance_exclude_entities`.
- Discovery: sensors with device class `power` or `temperature`, and `switch`, `fan`, `water_heater`, `climate` entities, excluding estimate and sum platforms (powercalc, template, integration, utility_meter, statistics, min_max, derivative, filter, group) and the Cozify HAN integrations. At most 400 entities.
- Metered devices: a device whose power rose by about the cycle's power (±45 s, ±20 % or 150 W) names the cycle (`metered`). Phase shares are learned per device by regression of minute-average changes (at least six observations); once known, the device's power × shares is subtracted from the HAN phases. Cycles starting within 60 s of such a device's change are masked with its name.
- Hints: co-occurrences are counted per cycle bucket (phases, 20 % power bins). Discovered hints are suggested from the second match and name cycles automatically (`auto:hint`) after five matches with at least 80 % share. Listed hint devices are suggested at once.
- Temperature trends (+2 °C or −1 °C within 15 min) give a hint dated to the trend's onset and are matched to cycles that started within 3 minutes of it (`late_hint`).
- Hint names: the device name for power sensors (suffixes such as "Charging power" removed), the area name for temperature sensors, the friendly name otherwise.
- Events: a cycle with only a suggestion now fires `cozify_han_dev_unknown_appliance` with a `suggestion` field instead of `appliance_detected`.
- Mask entities that become `unavailable` or `unknown` keep their state (EV chargers dropping off the network briefly).
- New database tables `assoc` and `meters` (created automatically).
- Starter library version 2 from published sources (Sähköteho-opas 2019, Helen consumption figures, Kelly & Knottenbelt 2015 via arXiv:2010.16050, nilm_metadata): sauna heaters three-phase about 7.5 kW and switched by their thermostat (short cycles allowed), hot water heaters 3 kW three-phase and 2 kW single-phase, EV 1-phase about 2.2 kW, new car block and cabin heaters. See `docs/SEED_SOURCES.md`.
- New tests for phase-share learning and subtraction, metered naming, temperature trends, learned and late hints, and area exclusion.

</details>

## 1.5.1 – 2026-12-04

The live stream (SSE) now always comes back quickly after a disturbance. While it is away, the integration polls as before.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- The retry delay starts again at 5 s whenever the lost connection had delivered meter data. Before, the delay kept doubling across separate drops during the day, up to 5 minutes, even when the stream had worked fine in between.
- A stream that stays open but stops sending is noticed after 30 s instead of 60 s (three missed meter messages at the HAN's 10 s rate).
- A HAN that answers 404 on `/sse` is checked again every 15 minutes instead of every hour.
- `Data Source` has a new attribute `reconnects`: how many times a working stream was lost and opened again.
- New tests for the retry sequence.

</details>

## 1.5.0 – 2026-12-04

Every appliance you name now gets its own entity that is on while the appliance runs, for example `binary_sensor.cozify_han_dev_bastun`. Use it on dashboards and in automations like any other sensor.

**Do I need to do anything?** No. If you use appliance learning, the entities appear for the appliances you have already named. Naming a new one adds its entity right away.

<details>
<summary>Technical details</summary>

- New `binary_sensor` platform (device class `running`), one entity per personally named appliance, on the HAN device. Entity id `binary_sensor.cozify_han_dev_<slug of the name>`.
- On while an open on-step matches the appliance's own signature (score ≥ 0.55), and for 5 minutes after its last cycle, so pulsing loads stay on between pulses.
- Attributes: `category`, `last_power_w`, `last_start`, `last_end`, `energy_today_kwh` (on-step power × duration of today's cycles with that name).
- Icon from the category (heating/sauna: fire, kitchen: stove, laundry: washing machine, water: water heater, cooling: fridge, ev: car).
- `label_cycle` adds the entity for a new name at once and refreshes the others.
- The sensor and binary_sensor platforms are set up one after the other, so the appliance entities share the sensors' data coordinator.
- New test: labelling creates the entity, it stays on within the hold, turns off after it, and comes back after a reload.

</details>

## 1.4.1 – 2026-12-04

Naming an appliance now works for appliances that draw different power at different times, such as a sauna with one, two or three elements on. And when you name a cycle, earlier unknown cycles that match are named too.

**Do I need to do anything?** Update and restart Home Assistant if you use appliance learning. Names you have already given are kept and re-learned automatically.

<details>
<summary>Technical details</summary>

- Bug: all labels with the same name were averaged into one personal signature. Labelling a sauna's 6.8 kW, 4.5 kW and 2.3 kW cycles as "Bastun" gave one 4.6 kW signature that matched none of them. Now each power level (same phases, within 30 %) gets its own signature with the same name.
- The local database is upgraded once (schema version 2): personal signatures are rebuilt from the cycles you labelled, keeping their categories.
- New: after labelling, and at startup, unknown cycles that match one of your own signatures (score ≥ 0.55) are named automatically (`auto:personal`). The generic starter library never renames earlier cycles.
- New tests for power levels, averaging within a level, naming earlier cycles and the database upgrade.

</details>

## 1.4.0 – 2026-12-04

Home Assistant now finds the Cozify HAN on your network by itself: it shows up under *Discovered* and is added with one tap, without typing an IP address. If the HAN gets a new IP address, the integration follows it automatically.

**Do I need to do anything?** No. An existing setup is recognised and keeps working. From now on, a changed IP address no longer stops the integration.

<details>
<summary>Technical details</summary>

- Discovery over mDNS (`_http._tcp.local.`, name `cozify-han-*`) and DHCP (host name `cozify-han-*`).
- Each HAN is identified by its serial number from `/han` (MAC address as fallback), used as the config entry's unique id. A rediscovered HAN with a new address updates the entry's host and reloads it.
- Entries made before 1.4.0 get the serial as unique id at the next start, and discovery recognises them by address, so they are not offered again.
- Adding by IP address now checks that the address answers like a Cozify HAN, and shows "cannot connect" otherwise.
- Translations: English, Finnish and Swedish for setup and options.
- The integration reloads only when its options change, not on other updates of its config entry (such as getting a unique id).
- Removed a duplicate, unused options flow class. The default update interval shown in the options is 5 s, which is what the integration already used.
- New tests for the config flow: manual setup, connection error, mDNS and DHCP discovery, changed IP address and entries from before 1.4.0.

</details>

## 1.3.1 – 2026-12-04

Fixes the appliance learning actions (*Learn from history*, *Label cycle*, *Ignore cycle*) failing with "Cannot operate on a closed database" after the integration's options had been changed.

**Do I need to do anything?** Update and restart Home Assistant if you use appliance learning.

<details>
<summary>Technical details</summary>

- The services are registered once, but the learning runtime is replaced when the config entry reloads (an options change reloads it). The services kept a reference to the first runtime, whose database had been closed. They now look up the current runtime when called.
- New test: the services work after a reload.

</details>

## 1.3.0 – 2026-12-04

The integration now asks the HAN for much less: device status and settings are read every 5 minutes instead of on every update, so each update is one request instead of four. New experimental option to get the readings as a live stream from HAN firmware that supports it, with normal polling as fallback.

**Do I need to do anything?** No. To try the live stream, go to Settings → Devices & services → Cozify HAN (dev) → Configure and turn on *Live stream (SSE)*. With firmware that does not have it yet, nothing changes: the integration keeps polling and the new *Data Source* sensor shows `polling`.

<details>
<summary>Technical details</summary>

- `/han`, `/configuration` and `/meter/id` are cached for 5 minutes; `/meter` is read on every update and `/prices` at most once a minute as before. If a refresh of the cached endpoints fails, the earlier values are kept, so only a failing `/meter` makes the sensors unavailable.
- New option `prefer_sse` (off by default): keeps a `GET /sse` connection open (`text/event-stream`) and feeds `HAN_METER_MESSAGE`, `HAN_STATE_MESSAGE` and `HAN_CONFIGURATION_MESSAGE` to the sensors and appliance learning as they arrive.
  - Fallback: while messages arrive, the poll is postponed; if the stream stops, polling resumes after one update interval. Reconnects with backoff from 5 s to 5 min. Firmware without `/sse` (HTTP 404) is checked again once an hour.
  - New diagnostic sensor `Data Source` (`sse` or `polling`) with attributes `stream_status`, `stream_messages`, `last_stream_message` and `last_error`. Only created when the option is on.
- `Last Update` handles the stream's millisecond timestamps.
- Option labels added as `translations/en.json`.
- New tests: caching, SSE parsing, stream feeding the sensors, and fallback to polling on firmware without `/sse`.

</details>

## 1.2.0 – 2026-12-04

Appliance learning can now learn from the past: it looks through the HAN readings Home Assistant has already recorded (usually about the last 10 days) and finds appliance events, so you have events to name right away instead of waiting for new ones.

**Do I need to do anything?** No. If you use appliance learning and want to try it, run the action *Cozify HAN (dev): Learn from history* (`cozify_han_dev.learn_from_history`) from Developer tools → Actions. It sends no notifications for old events. See [the appliance learning guide](https://github.com/mstendah/cozify-han-ha-dev/blob/main/docs/APPLIANCE_LEARNING.md#learn-from-history).

<details>
<summary>Technical details</summary>

- New service `cozify_han_dev.learn_from_history` (`days` 1–30, default 7; optional `phase_entities` for three other L1–L3 power sensors). It reads the recorder history one day at a time, resamples it to the update interval and replays it through a separate engine. Returns a summary as the service response.
- EV charging in the past is masked from the history of the masked entities. Hint devices are matched against their history.
- Cycles already stored (from live detection or an earlier run) are skipped, so running it again adds nothing twice.
- Power sensors used as hint devices now count as on (10 W or more) or off, both live and from history. Before, every small change of a power sensor was stored as a hint.
- The `Unknown Appliance Events` sensor lists a `suggestion` for each event that a hint device matched.
- Fix: the appliance learning engine (built-in signature library and local database) is created in an executor thread instead of on the event loop. This removes the "Detected blocking call to read_text ... seed.json" warning at startup.
- `manifest.json` lists `recorder` in `after_dependencies`.
- New tests: resampling, masking and hint helpers, duplicate handling, the full service with Home Assistant's recorder, and that the library is not loaded on the event loop.

</details>

## 1.1.0 – 2026-12-04

The integration can now learn to recognise your appliances (washing machine, oven, heaters and so on) from the HAN readings. The feature is experimental and **off by default**.

**Do I need to do anything?** No. Everything works as before. If you want to try it, go to Settings → Devices & services → Cozify HAN (dev) → Configure and turn on *Appliance learning*. Read [the appliance learning guide](https://github.com/mstendah/cozify-han-ha-dev/blob/main/docs/APPLIANCE_LEARNING.md) first.

All data is processed and stored on your Home Assistant. Nothing is sent anywhere.

<details>
<summary>Technical details</summary>

- New sensors (only created when the option is on): `Unknown Appliance Events`, `Last Appliance Event`, `Active Appliances`.
- New services: `cozify_han_dev.label_cycle` (name an appliance) and `cozify_han_dev.ignore_cycle`.
- New events for automations: `cozify_han_dev_unknown_appliance` and `cozify_han_dev_appliance_detected`.
- Options: mask known loads (for example an EV charger's status entity) and use other devices (switches, plugs, sensors) as hints.
- Optional trained model: put `cozify_han_dev_appliance_model.json` in the config folder. Train it on a computer with `tools/export_cycles.py` and `tools/train.py`. The model is only used when it is at least 60 % sure.
- Known limits: loads under about 80 W cannot be told apart; three-phase loads that switch off one phase at a time can show up as several events; thermostat-controlled heaters create many short events.
- Version numbering changed from `1.0.14-dev.N` to plain `1.1.x`. Releases are now published on GitHub, so HACS shows the version number and these notes instead of a commit id.
- Tests now run on GitHub for every change, and a release is only published when they pass.
- This version was previously available from `main` as `1.0.14-dev.3`. If you have that installed, the code is the same.

</details>

## 1.0.2 – 2026-11-06

Documentation update and a fix to the version number. No changes to the sensors.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- Previously called `1.0.14-dev.2`.
- `manifest.json` previously said `1.0.14-dev` while the release notes said `1.0.14-dev.1`.
- README rewritten for the dev copy: installation as a HACS custom repository or manually, setup as "Cozify HAN (dev)", entity ids with the `dev` prefix and badges for this repository.
- The blueprints are copies from the official repository and only refer to the official integration (`cozify_han`).
- Release notes added as `CHANGELOG.md`.

</details>

## 1.0.1 – 2026-11-06

New sensor that shows the electricity price currently active on your Cozify HAN, the spot price if spot pricing is on. The dev integration can now be installed next to the official one.

**Do I need to do anything?** Add the integration from Settings → Devices & services → Add integration → "Cozify HAN (dev)". The official and the dev integration both poll the HAN, so remove one of them when you are done testing.

<details>
<summary>Technical details</summary>

- Previously called `1.0.14-dev.1`.
- `sensor.cozify_han_dev_current_electricity_price`, read from the HAN `/prices` endpoint at most once per minute.
  - The unit follows the currency reported by the HAN (c/kWh for EUR, öre/kWh for SEK and so on).
  - Attributes: `prices` (all known price slots as `[[start_timestamp_ms, price], ...]`, excluded from the recorder), `currency`, and `spot_pricing` if the HAN reports it in `/configuration` (key `s`).
  - The sensor is `unknown` when the HAN has no current price or the firmware has no `/prices`. All other sensors keep working.
- Own domain and directory `cozify_han_dev`, since HACS does not allow installing into a directory owned by another repository.
  - Integration name "Cozify HAN (dev)", device name with the suffix "(dev)".
  - Entity names prefixed `Cozify HAN Dev`, entity ids `sensor.cozify_han_dev_*`.
- Tests (pytest-homeassistant-custom-component) cover the price sensor: current price, null price, currency units, missing `/prices` endpoint and request throttling.

</details>
