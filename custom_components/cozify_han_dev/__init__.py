from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from .const import DOMAIN
from .nilm_runtime import async_setup_nilm
# Lisätään tämä rivi, jotta sensor.py ladataan heti muistiin
from . import sensor 

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Asetetaan integraatio."""
    
    # Rekisteröidään kuuntelija
    entry.async_on_unload(entry.add_update_listener(update_listener))

    # TÄRKEÄÄ: Koska importtasimme 'sensor' ylhäällä, tämä ei enää "blokkaa"
    # Appliance learning (opt-in, local only; off unless enabled in the options)
    await async_setup_nilm(hass, entry)

    await hass.config_entries.async_forward_entry_setups(entry, ["sensor"])

    return True

async def update_listener(hass: HomeAssistant, entry: ConfigEntry):
    """Päivittää asetukset lennosta."""
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Poistetaan integraatio."""
    rt = hass.data.get(DOMAIN, {}).pop(f"nilm_{entry.entry_id}", None)
    if rt is not None:
        await rt.async_stop()
    return await hass.config_entries.async_unload_platforms(entry, ["sensor"])
