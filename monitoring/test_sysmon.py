"""Run with: python3 -m unittest discover monitoring"""

import tempfile
import unittest
from pathlib import Path

import sysmon
from sysmon import Result

DAY = 24 * 3600


class Alerts(unittest.TestCase):
    def feed(self, alerts, bad, now=0):
        return sysmon.update_alerts(alerts, [Result("x", bad, "x")], now, 3, DAY)

    def test_short_peak_is_ignored(self):
        alerts = {}
        for bad in (True, True, False, True, True, False):
            self.assertEqual(self.feed(alerts, bad), [])

    def test_alert_once_then_recover(self):
        alerts = {}
        sent = [self.feed(alerts, bad) for bad in [True] * 5 + [False] * 5]
        self.assertEqual([m for m in sent if m], [["PROBLEM: x"], ["RECOVERED: x"]])

    def test_reminder(self):
        alerts = {}
        for _ in range(3):
            self.feed(alerts, True, now=100)
        self.assertEqual(self.feed(alerts, True, now=DAY), [])
        self.assertEqual(self.feed(alerts, True, now=DAY + 100), ["STILL: x"])


class Delivery(unittest.TestCase):
    def test_failure_keeps_messages_and_waits(self):
        state = {"pending": ["a"], "retry_at": 0}
        calls = []

        def broken(*args):
            calls.append(args)
            raise OSError("no network")

        with self.assertLogs("sysmon", "ERROR"):
            sysmon.deliver({}, state, 1000, broken)
        sysmon.deliver({}, state, 1060, broken)
        self.assertEqual((len(calls), state["pending"]), (1, ["a"]))
        sysmon.deliver({}, state, 1000 + sysmon.EMAIL_RETRY_SECONDS, lambda *args: None)
        self.assertEqual(state, {"pending": [], "retry_at": 0})


class Temperatures(unittest.TestCase):
    def check(self, value, critical):
        with tempfile.TemporaryDirectory() as root:
            chip = Path(root, "hwmon0")
            chip.mkdir()
            (chip / "name").write_text("chip\n")
            (chip / "temp1_input").write_text(f"{value}\n")
            if critical is not None:
                (chip / "temp1_crit").write_text(f"{critical}\n")
            return sysmon.check_temperatures({"temp_margin_c": 5}, Path(root))

    def test_limits(self):
        self.assertFalse(self.check(90000, 100000)[0].bad)
        self.assertTrue(self.check(95000, 100000)[0].bad)

    def test_sensor_without_limit_is_ignored(self):
        self.assertEqual(self.check(127000, None), [])


if __name__ == "__main__":
    unittest.main()
