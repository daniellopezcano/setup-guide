"""Run with: python3 -m unittest discover monitoring"""

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import mail
import storage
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


class Reminders(unittest.TestCase):
    def test_zero_means_never(self):
        alerts = {"x": {"active": True, "streak": 0, "notified": 0}}
        self.assertEqual(sysmon.update_alerts(alerts, [Result("x", True, "x")], 9 * DAY, 3, 0), [])


class Delivery(unittest.TestCase):
    def test_failure_keeps_messages_and_waits(self):
        state = {"pending": ["a"], "retry_at": 0}
        calls = []

        def broken(*args):
            calls.append(args)
            raise OSError("no network")

        with self.assertLogs("sysmon", "ERROR"):
            sysmon.deliver({}, state, [], 1000, broken)
        sysmon.deliver({}, state, [], 1060, broken)
        self.assertEqual((len(calls), state["pending"]), (1, ["a"]))
        sysmon.deliver({}, state, [], 1000 + sysmon.EMAIL_RETRY_SECONDS, lambda *args: None)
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
            return sysmon.check_temperatures({"temp_margin_c": 5}, {}, Path(root))

    def test_limits(self):
        self.assertFalse(self.check(90000, 100000)[0].bad)
        self.assertTrue(self.check(95000, 100000)[0].bad)

    def test_sensor_without_limit_is_ignored(self):
        self.assertEqual(self.check(127000, None), [])


class Gpu(unittest.TestCase):
    NVIDIA, INTEL = ("0x10de", "0x030000"), ("0x8086", "0x030000")

    def check(self, nvidia_smi, *devices):
        """Run the check with a fake nvidia-smi (a shell command) and PCI devices."""
        with tempfile.TemporaryDirectory() as root:
            programs, pci = Path(root, "bin"), Path(root, "pci")
            programs.mkdir()
            if nvidia_smi:
                (programs / "nvidia-smi").write_text(f"#!/bin/sh\n{nvidia_smi}\n")
                (programs / "nvidia-smi").chmod(0o755)
            for i, (vendor, device_class) in enumerate(devices):
                device = pci / str(i)
                device.mkdir(parents=True)
                (device / "vendor").write_text(f"{vendor}\n")
                (device / "class").write_text(f"{device_class}\n")
            sample = {}
            with mock.patch.dict(os.environ, PATH=str(programs)):
                results = sysmon.check_gpu({"gpu_temp_c": 88}, sample, pci)
            return [(r.name, r.bad) for r in results], sample

    def test_working_gpus(self):
        results, sample = self.check("echo '0, 50, 100, 1000, 7'; echo '1, 90, 500, 1000, 3'",
                                     self.INTEL, self.NVIDIA, self.NVIDIA)
        self.assertEqual(results, [("gpu driver", False), ("gpu 0", False), ("gpu 1", True)])
        self.assertEqual(sample, {"gpu": 7, "gpu_memory": 50, "gpu_temp": 90})

    def test_working_gpu_that_is_not_in_the_pci_list(self):
        self.assertEqual(self.check("echo '0, 50, 100, 1000, 7'")[0],
                         [("gpu driver", False), ("gpu 0", False)])

    def test_broken_driver_is_a_problem_only_with_a_gpu(self):
        for broken in ("exit 9", "echo 'No devices were found'"):
            self.assertEqual(self.check(broken, self.INTEL, self.NVIDIA)[0], [("gpu driver", True)])
            self.assertEqual(self.check(broken, self.INTEL), ([], {}))
            self.assertEqual(self.check(broken, ("0x10de", "0x040300")), ([], {}))  # only audio

    def test_without_nvidia_smi(self):
        self.assertEqual(self.check(None, self.INTEL), ([], {}))


class Storage(unittest.TestCase):
    def test_scan_adds_up_and_counts_links_once(self):
        with tempfile.TemporaryDirectory() as root:
            deep = Path(root, "a/b/c/d")
            deep.mkdir(parents=True)
            (deep / "file").write_bytes(b"x" * 100_000)
            os.link(deep / "file", Path(root, "a/link"))
            folders, unreadable = storage.scan_disk(root)
        self.assertEqual(unreadable, 0)
        self.assertEqual(set(folders), {f"{root}/a", f"{root}/a/b"})
        total = sum(sum(users.values()) for users in folders.values())
        self.assertTrue(100_000 <= total < 200_000)

    def test_changes(self):
        def snapshot(folders):
            return {"disks": {"/d": {"folders": folders}}}
        old = snapshot({"/d/a": {"ana": 100, "eva": 5}, "/d/gone": {"eva": 50}})
        new = snapshot({"/d/a": {"ana": 10, "eva": 6}, "/d/new": {"ana": 70}})
        self.assertEqual(storage.changes(new, old, 10),
                         [(-90, "/d/a", "ana"), (70, "/d/new", "ana"), (-50, "/d/gone", "eva")])


class DailyReport(unittest.TestCase):
    def build(self, percent=50, bad=False, before=None, missing=0, **options):
        gib = mail.GIB

        def snapshot(used, when):
            return {"time": when, "disks": {"/d": {"used": used * gib, "free": (100 - used) * gib,
                    "unreadable": 0, "folders": {"/d/<b>x": {"ana": used * gib}}}}}
        now = time.time()
        history = [{"time": now - 60 * i, "cpu": 10.0, "memory": None} for i in range(1440, missing, -1)]
        old = None if before is None else snapshot(before, now - DAY)
        return mail.daily([Result("disk /d", bad, "disk /d")], [], history,
                          (snapshot(percent, now), old, None), {"disk_percent": 90}, gib, now, DAY, **options)

    def test_levels(self):
        self.assertIn("Everything is fine", self.build()[0])
        self.assertIn("something to look at", self.build(percent=85)[0])
        self.assertIn("Needs attention", self.build(percent=95, bad=True)[0])

    def test_missed_checks_only_matter_if_always_on(self):
        self.assertIn("something to look at", self.build(missing=600)[0])
        self.assertIn("Everything is fine", self.build(missing=600, always_on=False)[0])

    def test_deleted_data_is_shown_and_names_are_escaped(self):
        _, text, html = self.build(percent=50, before=80)
        self.assertIn("-30.0 GiB /d/<b>x (ana)", text)
        self.assertIn("−30.0 GiB", html)
        self.assertNotIn("<b>x", html)


if __name__ == "__main__":
    unittest.main()
