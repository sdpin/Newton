import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from newton import bootstrap
from newton.core import mascots
from newton.core.secrets import SecretStore

ROOT = Path(__file__).resolve().parent.parent


class Mascots(unittest.TestCase):
    def test_every_character_state_and_eye_style_is_valid_svg(self):
        for preset in mascots.PRESETS:
            for eyes in mascots.EYES:
                for state in mascots.STATES:
                    ET.fromstring(mascots.svg(preset, "default", eyes, state))

    def test_only_shapes_that_qt_and_the_browser_both_draw(self):
        allowed = {"svg", "defs", "path", "linearGradient", "radialGradient", "stop"}
        for preset in mascots.PRESETS:
            for state in mascots.STATES:
                tree = ET.fromstring(mascots.svg(preset, state=state))
                self.assertLessEqual({node.tag.split("}")[1] for node in tree.iter()}, allowed)

    def test_moods_look_different(self):
        frames = mascots.frames("classic")
        self.assertEqual(set(frames), {*mascots.STATES, "shadow"})
        self.assertEqual(len(set(frames.values())), len(frames))

    def test_colour_and_unknown_names(self):
        self.assertEqual(mascots.base_color("apple", "ocean"), mascots.COLORS["ocean"])
        self.assertEqual(mascots.base_color("apple", "default"), mascots.PRESETS["apple"].base)
        self.assertNotEqual(mascots.svg("apple", "ocean"), mascots.svg("apple"))
        self.assertEqual(mascots.svg("nope", "nope", "nope", "nope"), mascots.svg())

    def test_static_icon_matches_the_default_character(self):
        icon = (ROOT / "newton" / "ui" / "mascot" / "idle.svg").read_text(encoding="utf-8")
        self.assertEqual(icon.strip(), mascots.svg(), "regenerate newton/ui/mascot/idle.svg")

    def test_api_reports_presets_and_follows_the_choice(self):
        _ctx, registry = bootstrap.build(tempfile.mkdtemp(), secrets=SecretStore(tool=None))
        try:
            registry.call("app.set_setting", {"key": "mascot.preset", "value": "apple"})
            data = registry.call("app.mascot")
            self.assertEqual(len(data["presets"]), len(mascots.PRESETS))
            self.assertEqual(data["current"]["preset"], "apple")
            self.assertEqual(data["colors"][0]["hex"], mascots.PRESETS["apple"].base)
        finally:
            registry.shutdown()


if __name__ == "__main__":
    unittest.main()
