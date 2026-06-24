"""Weather MCP server.

A FastMCP server that exposes Open-Meteo weather lookups as MCP tools over the
stdio transport, so any MCP client (Claude Desktop, Claude Code, Cursor) can ask
for the weather in natural language. Tools are thin wrappers — all network and
parsing logic lives in ``weather.py``.
"""

from mcp.server.fastmcp import FastMCP

import weather

mcp = FastMCP("weather")


def _place_label(location: dict) -> str:
    """Build a readable 'City, Region, Country' label, skipping empty parts."""
    parts = [location["name"], location.get("admin1", ""), location.get("country", "")]
    return ", ".join(p for p in parts if p)


@mcp.tool()
async def get_current_weather(city: str) -> str:
    """Get the current weather conditions for a city.

    Looks up the city's coordinates, then returns the current temperature,
    conditions, humidity and wind speed as a human-readable summary.

    Args:
        city: The city name to look up, e.g. "Plano, Texas" or "Tokyo".
    """
    location = await weather.geocode(city)
    if location is None:
        return f"Sorry, I couldn't find a place called '{city}'. Try a different spelling or a nearby city."

    data = await weather.fetch_forecast(location["latitude"], location["longitude"], days=1)
    current = data.get("current", {})
    units = data.get("current_units", {})

    temp = current.get("temperature_2m")
    humidity = current.get("relative_humidity_2m")
    wind = current.get("wind_speed_10m")
    conditions = weather.describe_code(current.get("weather_code"))

    temp_unit = units.get("temperature_2m", "°C")
    wind_unit = units.get("wind_speed_10m", "km/h")
    humidity_unit = units.get("relative_humidity_2m", "%")

    return (
        f"Current weather in {_place_label(location)}:\n"
        f"  Conditions: {conditions}\n"
        f"  Temperature: {temp}{temp_unit}\n"
        f"  Humidity: {humidity}{humidity_unit}\n"
        f"  Wind: {wind} {wind_unit}"
    )


@mcp.tool()
async def get_forecast(city: str, days: int = 3) -> str:
    """Get a daily weather forecast for a city.

    Looks up the city's coordinates, then returns a day-by-day forecast with the
    high/low temperature and expected conditions for each day.

    Args:
        city: The city name to look up, e.g. "Plano, Texas" or "Tokyo".
        days: Number of forecast days, clamped to 1–16 (Open-Meteo's max).
    """
    days = max(1, min(days, 16))

    location = await weather.geocode(city)
    if location is None:
        return f"Sorry, I couldn't find a place called '{city}'. Try a different spelling or a nearby city."

    data = await weather.fetch_forecast(location["latitude"], location["longitude"], days=days)
    daily = data.get("daily", {})
    units = data.get("daily_units", {})

    dates = daily.get("time", [])
    highs = daily.get("temperature_2m_max", [])
    lows = daily.get("temperature_2m_min", [])
    codes = daily.get("weather_code", [])

    if not dates:
        return f"Sorry, I couldn't get a forecast for {_place_label(location)} right now."

    temp_unit = units.get("temperature_2m_max", "°C")

    lines = [f"{days}-day forecast for {_place_label(location)}:"]
    for i, date in enumerate(dates):
        high = highs[i] if i < len(highs) else "?"
        low = lows[i] if i < len(lows) else "?"
        conditions = weather.describe_code(codes[i] if i < len(codes) else None)
        lines.append(f"  {date}: {conditions}, high {high}{temp_unit} / low {low}{temp_unit}")

    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run(transport="stdio")
