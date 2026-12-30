import tempfile
import unittest
import xml.etree.ElementTree as ET

from newton import bootstrap
from newton.core import mascots
from newton.core.secrets import SecretStore


class Mascots(unittest.TestCase):
    def test_every_combination_draws_valid_svg(self):
        for preset in mascots.PRESETS:
            for eyes in mascots.EYES:
                for color in mascots.COLORS:
                    ET.fromstring(mascots.svg(mascots.look(preset, color, eyes)))

    def test_unknown_names_fall_back(self):
        look = mascots.look("nope", "nope", "nope")
        self.assertEqual(look["id"], "classic")
        self.assertEqual(look["bodyColor"], mascots.COLORS["default"])

    def test_api_reports_presets_and_follows_the_choice(self):
        _ctx, registry = bootstrap.build(tempfile.mkdtemp(), secrets=SecretStore(tool=None))
        try:
            registry.call("app.set_setting", {"key": "mascot.preset", "value": "apple"})
            data = registry.call("app.mascot")
            self.assertEqual(len(data["presets"]), len(mascots.PRESETS))
            self.assertEqual(data["current"]["preset"], "apple")
        finally:
            registry.shutdown()


if __name__ == "__main__":
    unittest.main()
