import logging
from datetime import datetime, timedelta

import homeassistant.helpers.config_validation as cv
import voluptuous as vol
from homeassistant.components.sensor import PLATFORM_SCHEMA
from homeassistant.const import ATTR_ATTRIBUTION
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.components.sensor import SensorEntity
from homeassistant.util import dt as dt_util
import asyncio
import time

from . import DOMAIN, garbage_types, normalize_garbage_types
from homeassistant.helpers import device_registry as dr, entity_registry as er
from .utils import (
    check_settings,
    find_id,
    find_id_from_lat_lon,
    find_next_garbage_pickup,
    get_tommeplan_page,
    parse_tomme_kalender,
)

_LOGGER = logging.getLogger(__name__)


PLATFORM_SCHEMA = PLATFORM_SCHEMA.extend(
    {
        vol.Optional("address", default=""): cv.string,
        vol.Optional("street_id", default=""): cv.string,
        vol.Optional("garbage_types", default=garbage_types): list,
    }
)


MIN_TIME_BETWEEN_UPDATES = timedelta(hours=6)


async def dry_setup(hass, config_entry, async_add_devices, entry=None):
    config = config_entry
    street_id = config.get("street_id")
    address = config.get("address")

    check_settings(config, hass)
    data = AvfallSorData(
        address,
        street_id,
        hass.config.latitude,
        hass.config.longitude,
        async_get_clientsession(hass),
    )

    await data.find_street_id()
    if not data._street_id:
        from homeassistant.exceptions import PlatformNotReady
        raise PlatformNotReady("Avfall Sør: address not resolved")
    sensors = []
    selected = normalize_garbage_types(config.get("garbage_types", garbage_types))
    if entry is not None:
        registry = er.async_get(hass)
        devices = dr.async_get(hass)
        device = devices.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(DOMAIN, f"property_{data._street_id}")},
            name=f"Avfall Sør – {data._address or data._street_id}",
            manufacturer="Avfall Sør",
        )
        suffix = data._street_id.replace('-', '_')
        # Preserve existing entity IDs, including legacy mixed/glass IDs when possible.
        for old, new in (("mixed", "residual"), ("glass", "metal")):
            old_id = registry.async_get_entity_id("sensor", DOMAIN, f"avfallsor_{old}_{suffix}")
            new_id = registry.async_get_entity_id("sensor", DOMAIN, f"avfallsor_{new}_{suffix}")
            if old_id and registry.async_get(old_id).config_entry_id == entry.entry_id:
                if not new_id and new in selected:
                    registry.async_update_entity(old_id, new_unique_id=f"avfallsor_{new}_{suffix}", device_id=device.id)
                else:
                    registry.async_update_entity(old_id, disabled_by=er.RegistryEntryDisabler.INTEGRATION, device_id=None)
        for gb_type in selected:
            entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"avfallsor_{gb_type}_{suffix}")
            if entity_id and registry.async_get(entity_id).config_entry_id == entry.entry_id:
                registered = registry.async_get(entity_id)
                changes = {"device_id": device.id}
                # Clear empty overrides and accidental names inherited from the shared device.
                inherited_names = {
                    n.replace("–", "-").strip().casefold()
                    for n in (device.name, device.name_by_user) if n
                }
                if registered.name == "" or (
                    registered.name is not None
                    and registered.name.replace("–", "-").strip().casefold() in inherited_names
                ):
                    changes["name"] = None
                registry.async_update_entity(entity_id, **changes)
    for gb_type in selected:
        sensor = AvfallSor(data, gb_type)
        sensors.append(sensor)

    async_add_devices(sensors, update_before_add=True)


async def async_setup_platform(
    hass, config_entry, async_add_devices, discovery_info=None
):
    """Setup sensor platform for the ui"""
    await dry_setup(hass, config_entry, async_add_devices)
    return True


async def async_setup_entry(hass, config_entry, async_add_devices):
    """Setup sensor platform for the ui"""
    config = config_entry.data
    await dry_setup(hass, config, async_add_devices, entry=config_entry)
    return True


async def async_remove_entry(hass, config_entry):
    _LOGGER.debug("async_remove_entry avfallsor")
    try:
        await hass.config_entries.async_forward_entry_unload(config_entry, "sensor")
        _LOGGER.debug("Successfully removed sensor from the avfallsor integration")
    except ValueError:
        pass


class AvfallSorData:
    def __init__(self, address, street_id, lat, lon, client):
        self._address = address
        self._street_id = (street_id or "").strip("/")
        self.client = client
        self._data = {}
        self._available = False
        self._last_update = None
        self._lat = lat
        self._lon = lon
        self._friendly_name = None
        self._lock = asyncio.Lock()
        self._last_attempt = None

    async def find_street_id(self):
        """Helper to get get the correct info with the least possible setup

        Find the info using different methods where the prios are:
        1. streetid
        2. address
        3. lat and lon set in ha config when this was setup.

        """
        # use
        # verify_that_we_can_find_id
        if not len(self._street_id):
            if self._address:
                result = await find_id(self._address, self.client)
                if result:
                    self._street_id = result
                    return
            if not self._address and self._lat is not None and self._lon is not None and not self._street_id:
                result = await find_id_from_lat_lon(self._lat, self._lon, self.client)
                if result:
                    self._street_id = result
                    return

    async def _update(self):
        _LOGGER.debug("Fetching stuff for AvfallSorData")
        await self.find_street_id()
        if self._street_id:
            text = await get_tommeplan_page(self._street_id, self.client)
        else:
            return

        if text:
            parsed = parse_tomme_kalender(text)
            self._data = parsed
            self._last_update = dt_util.now()
            self._available = True

    async def update(self):
        async with self._lock:
            interval = MIN_TIME_BETWEEN_UPDATES.total_seconds() if self._available else 300
            now = time.monotonic()
            if self._last_attempt is None or now - self._last_attempt >= interval:
                self._last_attempt = now
                try:
                    await self._update()
                except Exception:
                    self._available = False
                    _LOGGER.exception("Avfall Sør update failed")
        return self._data


class AvfallSor(SensorEntity):
    _attr_has_entity_name = True
    def __init__(self, data, garbage_type):
        self.data = data
        self._garbage_type = garbage_type
        self._attr_translation_key = garbage_type

    async def async_added_to_hass(self):
        """Restore translated names for legacy empty registry overrides."""
        await super().async_added_to_hass()
        registry = er.async_get(self.hass)
        registered = registry.async_get(self.entity_id)
        if registered is not None and registered.name == "":
            updated = registry.async_update_entity(self.entity_id, name=None)
            _LOGGER.warning(
                "Avfall Sør: repaired empty name for %s (registry name: %r)",
                self.entity_id, updated.name,
            )

    @property
    def available(self):
        return self.data._available

    @property
    def native_value(self):
        """Return the state of the sensor."""
        nxt = self.next_garbage_pickup
        if nxt is not None:
            delta = nxt.date() - dt_util.now().date()
            return delta.days

    async def async_update(self):
        await self.data.update()

    @property
    def next_garbage_pickup(self):
        """Get the date of the next picked for that garbage type."""
        key = "residual" if self._garbage_type == "mixed" else self._garbage_type
        return find_next_garbage_pickup(self.data._data.get(key))

    @property
    def icon(self) -> str:
        """Shows the correct icon for container."""
        # todo fix icons.
        if self._garbage_type == "paper":
            return "mdi:trash-can"

        elif self._garbage_type == "bio":
            return "mdi:trash-can"

        elif self._garbage_type == "residual":
            return "mdi:trash-can"

        elif self._garbage_type == "metal":
            return "mdi:trash-can"

        elif self._garbage_type == "plastic":
            return "mdi:trash-can"

        elif self._garbage_type == "glass":
            return "mdi:trash-can"

        return ""

    @property
    def unique_id(self) -> str:
        """Return the name of the sensor."""
        return (
            f"avfallsor_{self._garbage_type}_{self.data._street_id.replace('-', '_')}"
        )

    @property
    def extra_state_attributes(self) -> dict:
        """Return the state attributes."""
        return {
            "next garbage pickup": self.next_garbage_pickup,
            ATTR_ATTRIBUTION: "avfallsør",
            "last update": self.data._last_update,
            "garbage_type": self._garbage_type,
            "upcoming_dates": [d.date().isoformat() for d in self.data._data.get("residual" if self._garbage_type == "mixed" else self._garbage_type, []) if d.date() >= dt_util.now().date()],
        }

    @property
    def device_info(self) -> dict:
        """I can't remember why this was needed :D"""
        return {
            "identifiers": {(DOMAIN, f"property_{self.data._street_id}")},
            "name": f"Avfall Sør – {self.data._address or self.data._street_id}",
            "manufacturer": "Avfall Sør",
        }

    @property
    def unit(self) -> int:
        """Unit"""
        return int

    @property
    def friendly_name(self) -> str:
        return self.name
