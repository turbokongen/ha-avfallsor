import logging

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

DOMAIN = "avfallsor"
NAME = DOMAIN
ISSUEURL = "https://github.com/turbokongen/HA-avfallsor/issues"

STARTUP = """
-------------------------------------------------------------------
{name}
This is a custom component
If you have any issues with this you need to open an issue here:
{issueurl}
-------------------------------------------------------------------
""".format(name=NAME, version=VERSION, issueurl=ISSUEURL)

garbage_types = ["paper", "bio", "residual", "metal", "plastic"]


def normalize_garbage_types(values):
    aliases = {"mixed": "residual", "glass": "metal"}
    selected = {aliases.get(value, value) for value in values}
    return [value for value in garbage_types if value in selected]

_LOGGER = logging.getLogger(__name__)


async def async_setup(hass, config):
    return True


async def async_setup_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:
    await hass.config_entries.async_forward_entry_setups(config_entry, ["sensor"])
    return True


async def async_unload_entry(hass, config_entry):
    return await hass.config_entries.async_unload_platforms(config_entry, ["sensor"])
