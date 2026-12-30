"""Calls that go the way the UI goes: through the registry, not straight to the method."""

import tempfile
import unittest

from newton import bootstrap
from newton.core.registry import ApiError, Module
from newton.core.secrets import SecretStore


class Shadowing(Module):
    id = "shadow"

    def api(self):
        return {"list": self.list, "take": self.take}

    def list(self):
        return []

    def take(self, ids: list | None = None):  # "list" here is the method above
        return ids or []


class RegistryCalls(unittest.TestCase):
    def setUp(self):
        _ctx, self.registry = bootstrap.build(
            tempfile.mkdtemp(), secrets=SecretStore(tool=None), modules=[Shadowing])

    def tearDown(self):
        self.registry.shutdown()

    def test_method_named_list_does_not_break_annotations(self):
        self.assertEqual(self.registry.call("shadow.take", {"ids": [1]}), [1])

    def test_unknown_parameter_is_still_refused(self):
        with self.assertRaises(ApiError):
            self.registry.call("shadow.take", {"nope": 1})


if __name__ == "__main__":
    unittest.main()
