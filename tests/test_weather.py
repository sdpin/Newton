"""Weather module with a fake fetcher. No network."""

import tempfile
import unittest

from newton.bootstrap import build
from newton.core.registry import ApiError
from newton.modules import weather


class WeatherTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ctx, registry = build(tmp.name, modules=[weather.WeatherModule])
        self.addCleanup(self.ctx.db.close)
        self.call = registry.call
        self.module = registry.modules["weather"]
        self.urls = []
        self.module.fetch = self.fetch
        self.clock = 1000.0
        self.module.now = lambda: self.clock

    def fetch(self, url):
        self.assertTrue(weather.allowed(url), url)
        self.urls.append(url)
        if "geocoding" in url:
            if "Nowhere" in url:
                return {}
            return {"results": [{"name": "Kota", "country": "India", "latitude": 25.2, "longitude": 75.8}]}
        return {"current": {"temperature_2m": 21.6, "apparent_temperature": 20.1,
                            "relative_humidity_2m": 40, "weather_code": 2},
                "daily": {"temperature_2m_max": [27.0], "temperature_2m_min": [11.2],
                          "precipitation_probability_max": [None]}}

    def test_no_request_without_a_city(self):
        self.assertEqual(self.call("weather.current"), {"city": ""})
        self.call("weather.set_city", {"city": "  Kota "})
        self.assertEqual(self.urls, [])

    def test_cached_for_thirty_minutes(self):
        self.call("weather.set_city", {"city": "Kota"})
        result = self.call("weather.current")
        self.assertEqual((result["place"], result["temperature"], result["condition"]),
                         ("Kota, India", 22, "Partly cloudy"))
        self.clock += 29 * 60
        self.call("weather.current")
        self.assertEqual(len(self.urls), 2)
        self.clock += 2 * 60
        self.call("weather.current")
        self.assertEqual(len(self.urls), 4)

    def test_unknown_city_and_allow_list(self):
        self.call("weather.set_city", {"city": "Nowhere"})
        with self.assertRaises(ApiError):
            self.call("weather.current")
        for url in ("http://api.open-meteo.com/", "https://api.open-meteo.com.evil.test/",
                    "https://user@api.open-meteo.com/", "https://api.open-meteo.com:81/"):
            self.assertFalse(weather.allowed(url), url)


if __name__ == "__main__":
    unittest.main()
