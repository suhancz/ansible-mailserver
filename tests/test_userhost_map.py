"""The helper of the user web sites computes only when something changed."""

import importlib.util
import io
import pathlib
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location(
    "userhost_map", ROOT / "files/httpd/userhost_map.py"
)
if SPEC is None or SPEC.loader is None:
    raise ImportError("files/httpd/userhost_map.py cannot be loaded")
MAP = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MAP)

CONFIG = {
    "family_mode": False,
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
BERT = {
    "uid": "bert",
    "givenName": "Bert",
    "sn": "Novak",
    "homeDirectory": "/home/bert",
    "uidNumber": "1002",
}


class StoreTest(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(MAP, "log")
        self.log = patcher.start()
        self.addCleanup(patcher.stop)
        self.store = MAP.Store()
        self.store.set_config(CONFIG)

    def test_a_refresh_shows_when_it_is_done(self):
        self.store.start_refresh()
        self.store.entry("u1", ANNA)
        self.assertEqual({}, self.store.index)
        self.assertFalse(self.store.ready.is_set())
        self.store.refresh_done()
        self.assertIn("anna", self.store.index)
        self.assertTrue(self.store.ready.is_set())

    def test_a_change_shows_at_once(self):
        self.store.refresh_done()
        self.store.entry("u1", ANNA)
        self.assertIn("anna", self.store.index)
        self.assertIn("anna-kovacs", self.store.index)

    def test_a_renamed_user_loses_the_old_labels(self):
        self.store.entry("u1", ANNA)
        self.store.entry("u1", dict(ANNA, uid="anne", givenName="Anne"))
        self.assertNotIn("anna", self.store.index)
        self.assertNotIn("anna-kovacs", self.store.index)
        self.assertIn("anne", self.store.index)

    def test_a_deleted_user_is_gone(self):
        self.store.entry("u1", ANNA)
        self.store.entry("u2", BERT)
        self.store.delete(["u1"])
        self.assertNotIn("anna", self.store.index)
        self.assertIn("bert", self.store.index)

    def test_a_new_refresh_drops_the_users_that_are_gone(self):
        self.store.entry("u1", ANNA)
        self.store.entry("u2", BERT)
        self.store.start_refresh()
        self.store.entry("u1", ANNA)
        self.assertIn("bert", self.store.index)
        self.store.refresh_done()
        self.assertIn("anna", self.store.index)
        self.assertNotIn("bert", self.store.index)

    def test_a_new_configuration_builds_the_index_again(self):
        self.store.entry("u1", ANNA)
        self.store.set_config(dict(CONFIG, reserved=["anna"]))
        self.assertNotIn("anna", self.store.index)
        self.assertIn("anna-kovacs", self.store.index)

    def test_a_label_of_two_users_belongs_to_nobody(self):
        self.store.set_config(dict(CONFIG, family_mode=True))
        self.store.entry("u1", dict(ANNA, uid="x1", givenName="Max"))
        self.store.entry("u2", dict(BERT, uid="x2", givenName="Max"))
        self.assertNotIn("max", self.store.index)
        self.assertEqual(["max"], self.store.ambiguous)
        self.log.assert_called_once()

    def test_an_entry_without_uid_is_ignored(self):
        self.store.entry("u1", {"givenName": "Anna"})
        self.assertEqual({}, self.store.users)

    def test_all_users_at_once(self):
        self.store.replace([ANNA, BERT])
        self.assertEqual({"anna", "bert"}, set(self.store.users))
        self.assertTrue(self.store.ready.is_set())


class AttributesTest(unittest.TestCase):
    def test_names_of_any_case_and_bytes(self):
        attrs = {
            "uid": [b"anna"],
            "givenname": [b"Anna"],
            "sn": [b"Kov\xc3\xa1cs"],
            "homeDirectory": [b"/home/anna"],
            "uidNumber": [b"1001"],
            "cn": [b"not wanted"],
        }
        self.assertEqual(
            {
                "uid": "anna",
                "givenName": "Anna",
                "sn": "Kov\u00e1cs",
                "homeDirectory": "/home/anna",
                "uidNumber": "1001",
            },
            MAP.user_from_attrs(attrs),
        )

    def test_a_value_that_is_no_utf8_is_skipped(self):
        self.assertEqual({}, MAP.user_from_attrs({"uid": [b"\xff"]}))


class AnswerTest(unittest.TestCase):
    def setUp(self):
        old = MAP.STORE
        MAP.STORE = MAP.Store()
        MAP.STORE.set_config(CONFIG)
        self.addCleanup(setattr, MAP, "STORE", old)
        MAP.WAKE.clear()
        patcher = mock.patch.object(MAP, "load_config", return_value=CONFIG)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_request_never_asks_ldap(self):
        with mock.patch.object(MAP, "fetch_users", side_effect=AssertionError):
            self.assertIsNone(MAP.answer("anna@example.org"))

    def test_a_known_user_has_a_site(self):
        MAP.STORE.entry("u1", ANNA)
        with mock.patch.object(MAP.os.path, "isdir", return_value=True):
            self.assertEqual("/home/anna/public_html", MAP.answer("anna@example.org"))

    def test_with_synchronization_an_unknown_label_wakes_nothing(self):
        self.assertIsNone(MAP.answer("anna@example.org"))
        self.assertFalse(MAP.WAKE.is_set())

    def test_without_synchronization_an_unknown_label_wakes_the_search(self):
        MAP.STORE.polling = True
        self.assertIsNone(MAP.answer("anna@example.org"))
        self.assertTrue(MAP.WAKE.is_set())

    def test_without_synchronization_a_known_label_wakes_nothing(self):
        MAP.STORE.polling = True
        MAP.STORE.entry("u1", ANNA)
        with mock.patch.object(MAP.os.path, "isdir", return_value=False):
            self.assertIsNone(MAP.answer("anna@example.org"))
        self.assertFalse(MAP.WAKE.is_set())


class SupervisorTest(unittest.TestCase):
    def setUp(self):
        old = MAP.STORE
        MAP.STORE = MAP.Store()
        MAP.STORE.set_config(CONFIG)
        self.addCleanup(setattr, MAP, "STORE", old)
        MAP.WAKE.clear()
        self.log = self.patch(MAP, "log")
        self.sleep = self.patch(MAP.time, "sleep")
        self.wait = self.patch(MAP.WAKE, "wait")

    def patch(self, target, name, **kwargs):
        patcher = mock.patch.object(target, name, **kwargs)
        started = patcher.start()
        self.addCleanup(patcher.stop)
        return started

    def test_without_synchronization_it_reads_once_and_waits(self):
        self.patch(MAP, "follow", side_effect=MAP.Unsupported("off"))
        self.patch(MAP, "fetch_users", return_value=[ANNA])
        self.assertFalse(MAP.step(CONFIG))
        self.assertTrue(MAP.STORE.polling)
        self.assertIn("anna", MAP.STORE.index)
        self.wait.assert_called_once()

    def test_the_fallback_is_announced_once(self):
        self.patch(MAP, "follow", side_effect=MAP.Unsupported("off"))
        self.patch(MAP, "fetch_users", return_value=[ANNA])
        MAP.step(CONFIG)
        MAP.step(CONFIG)
        self.assertEqual(1, self.log.call_count)

    def test_the_fallback_keeps_the_index_when_ldapsearch_fails(self):
        MAP.STORE.replace([ANNA])
        MAP.STORE.built = 0.0
        self.patch(MAP, "follow", side_effect=MAP.Unsupported("off"))
        self.patch(MAP, "fetch_users", side_effect=RuntimeError("down"))
        self.assertFalse(MAP.step(CONFIG))
        self.assertIn("anna", MAP.STORE.index)

    def test_the_fallback_reads_at_most_every_few_seconds(self):
        MAP.STORE.built = time.time()
        self.patch(MAP, "follow", side_effect=MAP.Unsupported("off"))
        self.patch(MAP, "fetch_users", return_value=[ANNA])
        MAP.step(CONFIG)
        pause = self.sleep.call_args[0][0]
        self.assertTrue(0 < pause <= MAP.MIN_REFRESH)

    def test_a_broken_connection_keeps_the_index_and_asks_for_a_pause(self):
        MAP.STORE.replace([ANNA])
        self.patch(MAP, "follow", side_effect=RuntimeError("down"))
        self.assertTrue(MAP.step(CONFIG))
        self.assertIn("anna", MAP.STORE.index)
        self.assertFalse(MAP.STORE.polling)

    def test_without_python_ldap_the_synchronization_is_unsupported(self):
        self.patch(MAP, "ldap", new=None)
        with self.assertRaises(MAP.Unsupported):
            MAP.follow(CONFIG)


class MainTest(unittest.TestCase):
    def test_main_waits_for_the_first_refresh_then_answers(self):
        old = MAP.STORE
        MAP.STORE = MAP.Store()
        MAP.STORE.set_config(CONFIG)
        MAP.STORE.replace([ANNA])
        self.addCleanup(setattr, MAP, "STORE", old)
        out = io.StringIO()
        with mock.patch.object(MAP.threading, "Thread"), mock.patch.object(
            MAP, "load_config", return_value=CONFIG
        ), mock.patch.object(
            MAP.os.path, "isdir", return_value=True
        ), mock.patch.object(
            MAP.STORE.ready, "wait"
        ) as wait, mock.patch.object(
            MAP.sys, "stdin", io.StringIO("anna@example.org\nbert@example.org\n")
        ), mock.patch.object(
            MAP.sys, "stdout", out
        ):
            MAP.main()
        wait.assert_called_once_with(MAP.STARTUP_WAIT)
        self.assertEqual("/home/anna/public_html\nNULL\n", out.getvalue())


if __name__ == "__main__":
    unittest.main()
