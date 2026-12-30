"""Weather for one typed city, from Open-Meteo (no key). Never locates the user.

Nothing is requested until a city is saved, and only the city name (then its
coordinates) is sent, over https, to the two hosts below. Redirects are refused.
"""

import json
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlencode, urlsplit

from newton.core.registry import ApiError, Module, background

HOSTS = frozenset({"geocoding-api.open-meteo.com", "api.open-meteo.com"})
CACHE_SECONDS = 30 * 60
MAX_BYTES = 200_000
# WMO weather codes, grouped.
CONDITIONS = (((0,), "Clear"), ((1, 2), "Partly cloudy"), ((3,), "Overcast"), ((45, 48), "Fog"),
              ((51, 53, 55, 56, 57), "Drizzle"), ((61, 63, 65, 66, 67), "Rain"),
              ((71, 73, 75, 77), "Snow"), ((80, 81, 82), "Rain showers"), ((85, 86), "Snow showers"),
              ((95, 96, 99), "Thunderstorm"))


def allowed(url: str) -> bool:
    try:
        parts = urlsplit(url)
        return (parts.scheme == "https" and parts.hostname in HOSTS and parts.port in (None, 443)
                and not parts.username and not parts.password)
    except ValueError:
        return False


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def fetch_json(url: str) -> dict:
    if not allowed(url):
        raise ApiError("Blocked a request to a host that is not on the allow-list.")
    request = urllib.request.Request(url, headers={"User-Agent": "Newton", "Accept": "application/json"})
    try:
        with _opener.open(request, timeout=8) as response:
            body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ApiError("The weather reply was too large.")
        return json.loads(body)
    except (urllib.error.URLError, OSError, ValueError):
        raise ApiError("Could not reach open-meteo.com. Check your connection.") from None


class WeatherModule(Module):
    id = "weather"
    title = "Weather"
    description = "Today's weather for a city you type. The city name is sent to open-meteo.com."
    order = 80

    def __init__(self, ctx, fetch=fetch_json):
        super().__init__(ctx)
        self.fetch = fetch
        self.now = time.time
        self._cache = None  # (city, time, result)
        self._lock = threading.Lock()

    def api(self):
        return {"current": self.current, "set_city": self.set_city}

    def set_city(self, city: str = ""):
        city = " ".join(str(city).split())[:80]
        if city and len(city) < 2:
            raise ApiError("Type the name of your city.")
        self._cache = None
        self.ctx.settings.set("weather.city", city)
        return city

    @background
    def current(self, refresh: bool = False):
        city = str(self.ctx.settings.get("weather.city") or "").strip()
        if not city:
            return {"city": ""}
        with self._lock:  # two widgets asking at once make one request
            cached = self._cache
            # A forced refresh still waits a minute, so a button cannot hammer the service.
            keep = 60 if refresh else CACHE_SECONDS
            if cached and cached[0] == city and 0 <= self.now() - cached[1] < keep:
                return cached[2]
            result = self._load(city)
            self._cache = (city, self.now(), result)
            return result

    def _load(self, city):
        query = urlencode({"name": city, "count": 1, "language": "en", "format": "json"})
        found = self.fetch(f"https://geocoding-api.open-meteo.com/v1/search?{query}")
        if not (isinstance(found, dict) and found.get("results")):
            raise ApiError(f"No city called {city!r} was found. Check the spelling.")
        try:
            place = found["results"][0]
            query = urlencode({
                "latitude": float(place["latitude"]), "longitude": float(place["longitude"]),
                "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code",
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                "timezone": "auto", "forecast_days": 1})
            data = self.fetch(f"https://api.open-meteo.com/v1/forecast?{query}")
            now, day = data["current"], data["daily"]
            rain = day["precipitation_probability_max"][0]
            return {
                "city": city,
                "place": ", ".join(str(place[k]) for k in ("name", "country") if place.get(k)),
                "temperature": round(now["temperature_2m"]),
                "feels_like": round(now["apparent_temperature"]),
                "humidity": round(now["relative_humidity_2m"]),
                "condition": next((text for codes, text in CONDITIONS
                                   if now["weather_code"] in codes), "Unknown"),
                "high": round(day["temperature_2m_max"][0]),
                "low": round(day["temperature_2m_min"][0]),
                "rain_chance": None if rain is None else round(rain),
                "fetched_at": self.now(),
            }
        except (KeyError, IndexError, TypeError, ValueError):
            raise ApiError("open-meteo.com sent a reply that could not be read.") from None
