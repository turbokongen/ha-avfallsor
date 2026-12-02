import json
import logging
from collections import defaultdict
from datetime import datetime
from homeassistant.util import dt as dt_util
import re


import voluptuous as vol
from homeassistant.helpers.aiohttp_client import async_get_clientsession

_LOGGER = logging.getLogger(__name__)

pattern = re.compile(
    r"""
    (?P<weekday>\w+\s)?        # Optional weekday (e.g. "Fredag ")
    (?P<day>\d{1,2})           # Day number (1 or 2 digits)
    \.?                        # Optional dot after day
    \s+                        # One or more spaces
    (?P<month>[a-z]+)          # Month name (letters only)
    \s*                        # Optional whitespace
    (?P<year>\d{4}|\d{2})?     # Optional year (2 or 4 digits)
    """,
    re.VERBOSE | re.IGNORECASE,
)


# Map Norwegian weekday names to their corresponding indices
weekday_map = {
    "mandager": 0,  # Monday
    "tirsdager": 1,  # Tuesday
    "onsdager": 2,  # Wednesday
    "torsdager": 3,  # Thursday
    "fredager": 4,  # Friday
    "lørdager": 5,  # Saturday
    "søndager": 6,  # Sunday
}

# Norwegian months mapping
months_no = {
    "januar": 1,
    "februar": 2,
    "mars": 3,
    "april": 4,
    "mai": 5,
    "juni": 6,
    "juli": 7,
    "august": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "desember": 12,
}


gb_map = {
    "residual": "Restavfall",
    "bio": "Matavfall",
    "paper": "Papp og papir",
    "plastic": "Plastemballasje",
    "metal": "Glass- og metallemballasje",
}
gb_map.update({v: k for k, v in gb_map.items()})


def parse_date(date_str: str, year=None):
    match = re.match(pattern, date_str.lower())

    if match:
        d = match.groupdict()
        year = year or d.get("year")
        if not year:
            year = datetime.today().year
        year = int(year)
        weekday = d.get("weekday")
        day = int(d.get("day"))
        month = d.get("month")

        res = datetime(year=year, month=months_no.get(month), day=day)
        _LOGGER.debug("parse_date %r", res)
        return res


def check_settings(config, hass):
    if not any(config.get(i) for i in ["street_id"]):
        _LOGGER.debug("street_id was not set")
    else:
        return True
    if not config.get("address"):
        _LOGGER.debug("address was not set")
    else:
        return True

    if not hass.config.latitude or not hass.config.longitude:
        _LOGGER.debug("latitude and longitude is not set in ha settings.")
    else:
        return True

    raise vol.Invalid("Missing settings to setup the sensor.")


def find_next_garbage_pickup(dates):
    _LOGGER.debug("Called find_next_garbage_pickup %r", dates)
    if dates is None:
        return

    today = dt_util.now().date()
    for i in sorted(dates):
        if i.date() >= today:
            return i

    return None


def check_tomme_kalender(data):
    tomme_kalender = parse_tomme_kalender(data)

    if not any(tomme_kalender.values()):
        _LOGGER.debug("No tømmekalender is available")
        return False
    return True


async def verify_that_we_can_find_id(config, hass):
    client = async_get_clientsession(hass)

    try:
        # Check that we have some info we can use to find the tommeplan
        # it might still fail if the user entered the wrong adresse etc.
        check_settings(config, hass)
    except vol.Invalid:
        return False

    try:
        adr = await find_id(config.get("address"), client)
        if adr:
            return adr
    except:
        _LOGGER.exception("Failed to find the id")
        pass

    try:
        adr = await find_id_from_lat_lon(
            hass.config.latitude, hass.config.longitude, client
        )
        if adr:
            return adr
    except:
        _LOGGER.exception("Failed to find the id from lat lon")
        pass

    return False


async def find_id(address, client):
    """Find the id that avfall sør uses to create the tømmeplan"""
    _LOGGER.debug("Called find_id %r", address)
    if not address:
        return

    # For some silly reason we can't seem to search for anything
    # other then streetname hournumber letter, so we remove the municipality
    # and check that against the label instead.
    if "," in address:
        cleaned_address = address.split(",")[0]
    else:
        cleaned_address = address

    params = {"lookup_term": cleaned_address}
    url = "https://avfallsor.no/wp-json/addresses/v1/address"
    async with client.get(url, params=params, timeout=20) as resp:
        resp.raise_for_status()
        data = await resp.json(content_type=None)
    if isinstance(data, dict):
        data = list(data.values())
    if not isinstance(data, list):
        raise ValueError("Invalid address response")
    key = "label" if "," in address else "value"
    normalize = lambda text: " ".join(text.casefold().split())
    matches = {v["href"].rstrip("/").split("/")[-1] for v in data
               if isinstance(v, dict) and v.get("href")
               and normalize(str(v.get(key, ""))) == normalize(address)}
    if len(matches) == 1:
        return matches.pop()
    return None


async def get_tommeplan_page(street_id, client):
    """Fetch the JSON calendar, retaining the legacy helper name."""
    url = f"https://avfallsor.no/wp-json/pickup-calendar/v1/collections/property-id/{street_id.strip('/')}"
    async with client.get(url, timeout=20) as resp:
        resp.raise_for_status()
        return await resp.json(content_type=None)


async def find_address_from_lat_lon(lat, lon, client):
    """Find the adress using lat lon, as a address is required to find the id."""
    if lat is None or lon is None:
        return

    _LOGGER.debug("Trying to find the address using lat %s lon %s", lat, lon)

    url = f"https://ws.geonorge.no/adresser/v1/punktsok?lon={lon}&lat={lat}&radius=20"
    resp = await client.get(url)
    if resp.status == 200:
        result = await resp.json()
        res = result.get("adresser", [])
        if res:
            # The first one seems to be the most correct.
            res = res[0]
            _LOGGER.debug(
                "Got adresse %s from lat %s lon %s", res.get("adressetekst"), lat, lon
            )
            return "%s" % (res["adressetekstutenadressetilleggsnavn"])
    elif resp.status == 400:
        result = await resp.json()
        _LOGGER.info("Api returned 400, error %s", result.get("message", ""))
        raise ValueError("lat and lon is not in Norway.")


async def find_id_from_lat_lon(lat, lon, client):
    """Find the tommeplan if using lat and lon."""
    address = await find_address_from_lat_lon(lat, lon, client)
    return await find_id(address, client)


def parse_tomme_kalender(data):
    """Convert API collections to the legacy mapping of icons to datetimes."""
    if not isinstance(data, dict) or not isinstance(data.get("collections"), list):
        raise ValueError("Invalid Avfall Sør calendar response")
    result = defaultdict(set)
    for group in data["collections"]:
        for item in group["items"]:
            if item.get("onRequest"):
                continue
            date = datetime.fromisoformat(item.get("dato") or group["dateIndex"])
            for icon in item["wasteIcons"]:
                result[{"mixed": "residual", "glass": "metal"}.get(icon, icon)].add(date)
    return {key: sorted(values) for key, values in result.items()}
