from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from .const import DOMAIN, ENTITY_NAMES, NAMES_ENGLISH
from .dashboard import async_setup_dashboard
from .nilm_runtime import async_setup_nilm, release_nilm

# Named appliances, and the entities for naming events from a dashboard
LATER_PLATFORMS = ["binary_sensor", "select", "text", "button", "switch", "number"]
# Imported here so that sensor.py is loaded at once
from . import sensor 

async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """1.1 -> 1.2: an entry made before 1.1.1 keeps English entity names, as it had in 1.0.14."""
    if entry.version > 1:
        return False
    if entry.minor_version < 2:
        options = dict(entry.options)
        options.setdefault(ENTITY_NAMES, NAMES_ENGLISH)
        hass.config_entries.async_update_entry(entry, options=options, minor_version=2)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up the integration."""
    
    # Register the update listener (reloads only when the options change)
    hass.data.setdefault(DOMAIN, {})[f"options_{entry.entry_id}"] = dict(entry.options)
    entry.async_on_unload(entry.add_update_listener(update_listener))

    # sensor is imported at the top, so forwarding to it below does not block the event loop
    # Appliance learning (opt-in, local only; off unless enabled in the options)
    from . import describe
    from .nilm.signatures import load_models
    await hass.async_add_executor_job(load_models)      # the catalogues are read once, outside the event loop
    await hass.async_add_executor_job(describe._words)
    from . import names
    await hass.async_add_executor_job(names.load)
    from .report import async_setup_report
    async_setup_report(hass)    # report a problem: the mail and file are prepared here, sent by the user
    from .shared import async_register_service as register_shared
    await register_shared(hass)        # export_shared: brand, model and type only
    from .library_sync import async_setup_library
    lib = await async_setup_library(hass)    # the shared library: pulled, signed, read-only
    from . import contribute
    from .library_sync import first_run_notice
    first_run_notice(hass, lib)
    contribute.start(hass, lib, entry)       # dormant until a receiver is configured
    # dev-only begin: the own language model (left out of the production build)
    from .language_model import async_register_service
    await async_register_service(hass)
    # dev-only end
    await async_setup_nilm(hass, entry)
    from .houses import update_issue
    update_issue(hass)      # rooms that belong to no meter (only with several HANs)

    await hass.config_entries.async_forward_entry_setups(entry, ["sensor"])
    # after the sensors: these share their coordinator
    await hass.config_entries.async_forward_entry_setups(entry, LATER_PLATFORMS)
    await async_setup_dashboard(hass)
    _hide_settings_entities(hass, entry)

    return True

async def update_listener(hass: HomeAssistant, entry: ConfigEntry):
    """Apply changed options.

    Only an options change reloads the integration. Other entry updates, such as
    setting the unique id at the first start of 1.4.0, must not restart it.
    """
    if hass.data.get(DOMAIN, {}).get(f"options_{entry.entry_id}") == dict(entry.options):
        return
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload the integration."""
    rt = hass.data.get(DOMAIN, {}).pop(f"nilm_{entry.entry_id}", None)
    if rt is not None:
        await rt.async_stop()
    release_nilm(hass, entry.entry_id)
    if len(hass.config_entries.async_loaded_entries(DOMAIN)) <= 1:
        lib = hass.data.get(DOMAIN, {}).pop("library", None)
        if lib is not None:
            lib.stop()
    hass.data.get(DOMAIN, {}).pop(f"coordinator_{entry.entry_id}", None)
    hass.data.get(DOMAIN, {}).pop(f"alarms_{entry.entry_id}", None)
    return await hass.config_entries.async_unload_platforms(entry, ["sensor", *LATER_PLATFORMS])


def _hide_settings_entities(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """The settings are edited on the dashboard's Settings tab; the same entities are not also listed in the
    device view (they stay available to automations). Done once per entity: one the user shows again stays shown."""
    from homeassistant.helpers import entity_registry as er
    reg = er.async_get(hass)
    for ent in er.async_entries_for_config_entry(reg, entry.entry_id):
        if "_setting_" in (ent.unique_id or "") and ent.disabled_by is None \
                and not (ent.options.get(DOMAIN) or {}).get("hidden_once"):
            # once: a person who shows one again keeps it shown
            reg.async_update_entity_options(ent.entity_id, DOMAIN, {"hidden_once": True})
            if ent.hidden_by is None:
                reg.async_update_entity(ent.entity_id, hidden_by=er.RegistryEntryHider.INTEGRATION)
