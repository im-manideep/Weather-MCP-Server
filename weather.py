"""Async Open-Meteo client for the Weather MCP server.

All network and parsing logic lives here so the MCP tools in ``server.py`` stay
thin. Open-Meteo is keyless and worldwide; we geocode a city name to coordinates
first, then ask the forecast endpoint for current + daily data.

Endpoints used (no API key required):
- Geocoding: https://geocoding-api.open-meteo.com/v1/search
- Forecast:  https://api.open-meteo.com/v1/forecast
"""

from __future__ import annotations

import httpx

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# Open-Meteo returns an integer WMO weather code. Map it to readable text.
# https://open-meteo.com/en/docs (WMO Weather interpretation codes)
WEATHER_CODES: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Light rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Light snow",
    73: "Moderate snow",
    75: "Heavy snow",
    77: "Snow grains",
    80: "Light rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Light snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with light hail",
    99: "Thunderstorm with heavy hail",
}


def describe_code(code: int | None) -> str:
    """Return human-readable text for an Open-Meteo weather code."""
    if code is None:
        return "Unknown conditions"
    return WEATHER_CODES.get(code, f"Unknown conditions (code {code})")


async def geocode(city: str) -> dict | None:
    """Resolve a city name to coordinates via the Open-Meteo geocoding API.

    Quirk: the geocoder matches on the place name only — a query like
    "Plano, Texas" returns nothing. We split on the first comma, search by the
    bare name, then use the remainder ("Texas", "US", ...) as a hint to pick the
    matching result among several candidates (e.g. Plano TX vs Plano IL).

    Returns a dict with ``name``, ``country``, ``admin1`` (state/region, may be
    empty), ``latitude`` and ``longitude``. Returns ``None`` when the city
    cannot be found (empty/missing ``results``).
    """
    name, _, hint = city.partition(",")
    name = name.strip()
    hint = hint.strip().lower()

    params = {
        "name": name,
        # Pull several candidates so a region hint can disambiguate.
        "count": 10 if hint else 1,
        "language": "en",
        "format": "json",
    }
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(GEOCODE_URL, params=params)
        resp.raise_for_status()
        data = resp.json()

    results = data.get("results")
    if not results:
        return None

    top = results[0]
    if hint:
        for candidate in results:
            haystack = " ".join(
                str(candidate.get(k, ""))
                for k in ("admin1", "admin2", "country", "country_code")
            ).lower()
            if hint in haystack:
                top = candidate
                break

    return {
        "name": top.get("name", name),
        "country": top.get("country", ""),
        "admin1": top.get("admin1", ""),
        "latitude": top["latitude"],
        "longitude": top["longitude"],
    }


async def fetch_forecast(lat: float, lon: float, days: int = 3) -> dict:
    """Fetch current conditions + a daily forecast for the given coordinates.

    ``days`` is passed straight through as ``forecast_days``; callers are
    responsible for clamping it to Open-Meteo's supported 1–16 range.
    """
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code",
        "daily": "temperature_2m_max,temperature_2m_min,weather_code",
        "timezone": "auto",
        "forecast_days": days,
    }
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(FORECAST_URL, params=params)
        resp.raise_for_status()
        return resp.json()
