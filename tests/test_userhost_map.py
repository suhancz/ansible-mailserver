"""The helper of the user web sites keeps LDAP out of the request path."""

import importlib.util
import pathlib
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location(
    "userhost_map", ROOT / "files/httpd/userhost_map.py"
)
MAP = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MAP)

CONFIG = {
    "family_mode": False,
    "refresh_seconds": 60,
    "reserved": [],
    "domains": {"example.org": {}},
    "ldap": {},
}
ANNA = {
    "uid": "anna",
    "givenName": "Anna",
    "sn": "Kovacs",
    "homeDirectory": "/home/anna",
    "uidNumber": "1001",
}


class UserhostMapTest(unittest.TestCase):
    def setUp(self):
        MAP.STATE.update(config=CONFIG, index={}, built=0.0)
        MAP.WAKE.clear()
        patcher = mock.patch.object(MAP, "load_config", return_value=CONFIG)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_request_never_asks_ldap(self):
        with mock.patch.object(MAP, "fetch_users", side_effect=AssertionError):
            self.assertIsNone(MAP.answer("anna@example.org"))

    def test_an_unknown_label_asks_for_a_rebuild(self):
        self.assertIsNone(MAP.answer("anna@example.org"))
        self.assertTrue(MAP.WAKE.is_set())

    def test_a_known_label_asks_for_nothing(self):
        MAP.STATE["index"] = {"anna": ANNA}
        with mock.patch.object(MAP.os.path, "isdir", return_value=False):
            self.assertIsNone(MAP.answer("anna@example.org"))
        self.assertFalse(MAP.WAKE.is_set())

    def test_the_rebuild_makes_the_site_known(self):
        with mock.patch.object(MAP, "fetch_users", return_value=[ANNA]):
            self.assertIs(MAP.refresh(CONFIG, force=False), True)
        with mock.patch.object(MAP.os.path, "isdir", return_value=True):
            self.assertEqual("/home/anna/public_html", MAP.answer("anna@example.org"))

    def test_a_failed_rebuild_keeps_the_index(self):
        MAP.STATE["index"] = {"anna": ANNA}
        with mock.patch.object(MAP, "fetch_users", side_effect=RuntimeError("x")):
            with mock.patch.object(MAP, "log"):
                self.assertIs(MAP.refresh(CONFIG, force=False), False)
        self.assertIn("anna", MAP.STATE["index"])

    def test_a_young_index_is_not_rebuilt(self):
        MAP.STATE["built"] = time.time()
        with mock.patch.object(MAP, "fetch_users", side_effect=AssertionError):
            self.assertIsNone(MAP.refresh(CONFIG, force=False))
            self.assertIsNone(MAP.refresh(CONFIG, force=True))

    def test_an_early_rebuild_waits_for_the_minimum_age(self):
        MAP.STATE["built"] = time.time() - MAP.MIN_REFRESH - 1
        with mock.patch.object(MAP, "fetch_users", return_value=[ANNA]):
            self.assertIs(MAP.refresh(CONFIG, force=True), True)


if __name__ == "__main__":
    unittest.main()
