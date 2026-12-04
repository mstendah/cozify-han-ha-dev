from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from .const import DOMAIN
from .nilm_runtime import async_setup_nilm
# Lisätään tämä rivi, jotta sensor.py ladataan heti muistiin
from . import sensor 

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Asetetaan integraatio."""
    
    # Rekisteröidään kuuntelija (reloads only when the options change)
    hass.data.setdefault(DOMAIN, {})[f"options_{entry.entry_id}"] = dict(entry.options)
    entry.async_on_unload(entry.add_update_listener(update_listener))

    # TÄRKEÄÄ: Koska importtasimme 'sensor' ylhäällä, tämä ei enää "blokkaa"
    # Appliance learning (opt-in, local only; off unless enabled in the options)
    await async_setup_nilm(hass, entry)

    await hass.config_entries.async_forward_entry_setups(entry, ["sensor"])
    # after the sensors: the named appliances share their coordinator
    await hass.config_entries.async_forward_entry_setups(entry, ["binary_sensor"])

    return True

async def update_listener(hass: HomeAssistant, entry: ConfigEntry):
    """Päivittää asetukset lennosta.

    Only an options change reloads the integration. Other entry updates, such as
    setting the unique id at the first start of 1.4.0, must not restart it.
    """
    if hass.data.get(DOMAIN, {}).get(f"options_{entry.entry_id}") == dict(entry.options):
        return
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Poistetaan integraatio."""
    rt = hass.data.get(DOMAIN, {}).pop(f"nilm_{entry.entry_id}", None)
    if rt is not None:
        await rt.async_stop()
    hass.data.get(DOMAIN, {}).pop(f"coordinator_{entry.entry_id}", None)
    return await hass.config_entries.async_unload_platforms(entry, ["sensor", "binary_sensor"])
