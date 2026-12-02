import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

DOMAIN = "avfallsor"
NAME = "Avfall Sør"
ISSUEURL = "https://github.com/turbokongen/ha-avfallsor/issues"

garbage_types = ["paper", "bio", "residual", "metal", "plastic"]

_LOGGER = logging.getLogger(__name__)


def normalize_garbage_types(values):
    aliases = {"mixed": "residual", "glass": "metal"}
    selected = {aliases.get(value, value) for value in values}
    return [value for value in garbage_types if value in selected]


async def async_setup(hass, config):
    return True


async def async_setup_entry(
    hass: HomeAssistant, config_entry: ConfigEntry
) -> bool:
    await hass.config_entries.async_forward_entry_setups(
        config_entry, ["sensor"]
    )
    return True


async def async_unload_entry(hass, config_entry):
    return await hass.config_entries.async_unload_platforms(
        config_entry, ["sensor"]
    )