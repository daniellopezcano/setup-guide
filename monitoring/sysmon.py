#!/usr/bin/python3
"""Watch this machine: an alarm email when a limit is reached, and a daily report.

    sysmon status         print the current values
    sysmon set-password   save the app password of the email account and test it
    sysmon check          run the checks once (cron, every minute)
    sysmon report         send the daily report if it is due (cron, every hour)
    sysmon report --now   send it now; with --output FILE, only write it to a file

Only needs the Python 3.11+ of Debian. Settings: ~/.config/sysmon/config.toml
Log and state: ~/.local/state/sysmon/
"""

import argparse
import csv
import fcntl
import getpass
import json
import logging
import logging.handlers
import os
import shutil
import smtplib
import socket
import ssl
import subprocess
import sys
import time
import tomllib
from datetime import date, datetime
from email.message import EmailMessage
from pathlib import Path
from typing import NamedTuple

import mail
import storage

CONFIG = Path("~/.config/sysmon/config.toml").expanduser()
STATE_DIR = Path("~/.local/state/sysmon").expanduser()
EMAIL_RETRY_SECONDS = 30 * 60
DAY = 24 * 3600
HISTORY_DAYS = 35
SAMPLE_FIELDS = ["time", "cpu", "memory", "gpu", "gpu_memory", "cpu_temp", "gpu_temp"]
CPU_CHIPS = {"coretemp", "k10temp", "zenpower"}

log = logging.getLogger("sysmon")


class Result(NamedTuple):
    name: str  # identifies the check between runs
    bad: bool
    text: str


# --- Checks ------------------------------------------------------------------
# Each check returns its results and writes the values for the history in `sample`.

def check_memory(limits, sample):
    info = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, value = line.split(":")
        info[key] = int(value.split()[0]) / 1024**2  # GiB
    total, available = info["MemTotal"], info["MemAvailable"]
    percent = 100 * (total - available) / total
    sample["memory"] = percent
    bad = percent >= limits["memory_percent"]
    text = f"memory {percent:.0f}% used, {available:.1f} of {total:.0f} GiB available"
    if bad:
        text += "\n" + top_memory_processes()
    return [Result("memory", bad, text)]


def top_memory_processes(count=8):
    out = subprocess.run(
        ["ps", "-eo", "rss:12,user:16,pid:8,comm", "--sort=-rss", "--no-headers"],
        capture_output=True, text=True, timeout=20, check=True,
    ).stdout
    lines = []
    for line in out.splitlines()[:count]:
        rss, user, pid, command = line.split(None, 3)
        lines.append(f"    {int(rss) / 1024**2:6.1f} GiB  {user}  {command} (pid {pid})")
    return "\n".join(lines)


def check_disks(disks, limits):
    results = []
    for path in disks:
        name = f"disk {path}"
        if not os.path.ismount(path):
            results.append(Result(name, True, f"{name} is not mounted"))
            continue
        st = os.statvfs(path)
        used = st.f_blocks - st.f_bfree
        percent = 100 * used / (used + st.f_bavail)  # same as df
        free = st.f_bavail * st.f_frsize / 1024**3
        inodes = 100 * (1 - st.f_ffree / st.f_files) if st.f_files else 0
        bad = max(percent, inodes) >= limits["disk_percent"]
        text = f"{name} {percent:.0f}% used, {free:.0f} GiB free, {inodes:.0f}% of inodes used"
        results.append(Result(name, bad, text))
    return results


def check_temperatures(limits, sample, root=Path("/sys/class/hwmon")):
    """Compare each sensor with the critical limit that the hardware declares.

    Sensors without that limit are skipped: they are often not connected and
    show impossible values.
    """
    readings = []
    for sensor in root.glob("hwmon*/temp*_input"):
        stem = sensor.name.removesuffix("_input")
        try:
            value = int(sensor.read_text()) / 1000
            critical = int(sensor.with_name(f"{stem}_crit").read_text()) / 1000
        except (OSError, ValueError):
            continue
        if not 40 <= critical <= 150:
            continue
        chip = (sensor.parent / "name").read_text().strip()
        if chip in CPU_CHIPS:
            sample["cpu_temp"] = max(value, sample.get("cpu_temp", 0))
        label_file = sensor.with_name(f"{stem}_label")
        label = label_file.read_text().strip() if label_file.exists() else stem
        readings.append((critical - value, f"{chip} {label} {value:.0f}°C (critical {critical:.0f}°C)"))
    if not readings:
        return []
    readings.sort()
    hot = [text for margin, text in readings if margin <= limits["temp_margin_c"]]
    text = "temperature: " + ("; ".join(hot) if hot else f"closest to its limit: {readings[0][1]}")
    return [Result("temperature", bool(hot), text)]


def has_nvidia_gpu(pci):
    for device in pci.glob("*"):
        try:
            if ((device / "vendor").read_text().strip() == "0x10de"
                    and (device / "class").read_text().startswith("0x03")):  # display
                return True
        except OSError:
            continue
    return False


def check_gpu(limits, sample, pci=Path("/sys/bus/pci/devices")):
    """Check the NVIDIA GPUs. Nothing to check on a machine without them, even
    if the driver is installed: there nvidia-smi always fails."""
    if not shutil.which("nvidia-smi"):
        return []
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=index,temperature.gpu,memory.used,memory.total,utilization.gpu",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=30, check=True,
        ).stdout
        results = []
        for line in out.splitlines():
            index, temp, used, total, load = (int(x) for x in line.split(","))
            # With several GPUs the history keeps the busiest one.
            for key, value in [("gpu", load), ("gpu_memory", 100 * used / total), ("gpu_temp", temp)]:
                sample[key] = max(value, sample.get(key, 0))
            text = f"gpu {index} {temp}°C, {used} of {total} MiB used"
            results.append(Result(f"gpu {index}", temp >= limits["gpu_temp_c"], text))
        return [Result("gpu driver", False, "gpu driver responds"), *results]
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        if not has_nvidia_gpu(pci):
            return []
        return [Result("gpu driver", True, f"gpu driver: nvidia-smi failed: {error}")]


def run_checks(config, sample=None):
    limits = config["limits"]
    sample = {} if sample is None else sample
    return [
        *check_memory(limits, sample),
        *check_disks(config["disks"], limits),
        *check_temperatures(limits, sample),
        *check_gpu(limits, sample),
    ]


# --- History -------------------------------------------------------------------

def cpu_percent(previous):
    """CPU use since the previous call. Returns (percent or None, new counters)."""
    times = [int(x) for x in Path("/proc/stat").read_text().splitlines()[0].split()[1:9]]
    total, idle = sum(times), times[3] + times[4]
    counters = [total, idle]
    if not previous or total <= previous[0]:  # first run, or the machine restarted
        return None, counters
    return 100 * (1 - (idle - previous[1]) / (total - previous[0])), counters


def save_sample(sample, directory, now):
    """Add one line to the file of today, and delete the oldest files."""
    path = directory / f"{date.fromtimestamp(now)}.csv"
    new = not path.exists()
    if new:
        directory.mkdir(parents=True, exist_ok=True)
        for old in sorted(directory.glob("*.csv"))[:-HISTORY_DAYS]:
            old.unlink()
    with open(path, "a", newline="") as file:
        writer = csv.writer(file)
        if new:
            writer.writerow(SAMPLE_FIELDS)
        writer.writerow(["" if sample.get(f) is None else round(sample[f], 1) for f in SAMPLE_FIELDS])


def load_history(directory, now):
    """The samples of the last 24 hours."""
    history = []
    for day in (date.fromtimestamp(now - DAY), date.fromtimestamp(now)):
        try:
            with open(directory / f"{day}.csv", newline="") as file:
                for row in csv.DictReader(file):
                    try:
                        values = {k: float(v) if v else None for k, v in row.items()}
                    except (TypeError, ValueError):
                        continue  # a line cut by a power failure
                    if values["time"] and values["time"] > now - DAY:
                        history.append(values)
        except FileNotFoundError:
            pass
    return history


# --- Alerts --------------------------------------------------------------------

def update_alerts(alerts, results, now, consecutive, remind_seconds):
    """Update `alerts` in place and return the messages to send.

    A check changes state after `consecutive` equal results, so one short peak
    does not send an email.
    """
    messages = []
    for result in results:
        alert = alerts.setdefault(result.name, {"active": False, "streak": 0, "notified": 0})
        if result.bad == alert["active"]:
            alert["streak"] = 0
            if alert["active"] and remind_seconds and now - alert["notified"] >= remind_seconds:
                messages.append(f"STILL: {result.text}")
                alert["notified"] = now
            continue
        alert["streak"] += 1
        if alert["streak"] >= consecutive:
            alert.update(active=result.bad, streak=0, notified=now)
            messages.append(f"{'PROBLEM' if result.bad else 'RECOVERED'}: {result.text}")
    return messages


def password_file(settings):
    return Path(settings["password_file"]).expanduser()


def send_email(settings, subject, text, html):
    try:
        password = password_file(settings).read_text().strip()
    except FileNotFoundError:
        raise OSError("there is no app password: run `sysmon set-password`") from None
    message = EmailMessage()
    message["From"] = settings["from"]
    message["To"] = settings["to"]
    message["Subject"] = subject
    message.set_content(text)
    message.add_alternative(html, subtype="html")
    with smtplib.SMTP_SSL(settings["smtp_host"], settings["smtp_port"], timeout=30,
                          context=ssl.create_default_context()) as smtp:
        smtp.login(settings["from"], password)
        smtp.send_message(message)


def deliver(settings, state, results, now, send=send_email):
    """Send the waiting messages; if that fails, keep them and retry later."""
    if not state["pending"] or now < state["retry_at"]:
        return
    try:
        send(settings, *mail.alarm(state["pending"], results))
    except (OSError, smtplib.SMTPException) as error:
        state["retry_at"] = now + EMAIL_RETRY_SECONDS
        log.error("email failed, next try in %d min: %s", EMAIL_RETRY_SECONDS // 60, error)
    else:
        log.info("email sent with %d message(s)", len(state["pending"]))
        state.update(pending=[], retry_at=0)


# --- Commands --------------------------------------------------------------------

def load_state(path):
    state = {"alerts": {}, "pending": [], "retry_at": 0, "last_run": 0, "events": [], "cpu": None}
    try:
        state.update(json.loads(path.read_text()))
    except FileNotFoundError:
        pass
    except ValueError:
        log.warning("state file is damaged, starting again")
    return state


def save_state(path, state):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=1))
    temporary.replace(path)


def command_check(config):
    with open(STATE_DIR / "lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            log.warning("the previous check is still running, skipping this one")
            return
        now = time.time()
        path = STATE_DIR / "state.json"
        state = load_state(path)
        sample = {"time": now}
        results = run_checks(config, sample)
        sample["cpu"], state["cpu"] = cpu_percent(state["cpu"])
        save_sample(sample, STATE_DIR / "history", now)
        messages = update_alerts(state["alerts"], results, now,
                                 config["consecutive"], config["remind_hours"] * 3600)
        for message in messages:
            log.warning(message)
        events = state["events"] + [[now, m.splitlines()[0]] for m in messages if not m.startswith("STILL")]
        state["events"] = [e for e in events if e[0] > now - DAY]
        state["last_run"] = now
        if "email" in config:
            state["pending"] += messages
            save_state(path, state)  # keep the messages even if sending is interrupted
            deliver(config["email"], state, results, now)
        save_state(path, state)


def command_status(config):
    for result in run_checks(config):
        print("PROBLEM" if result.bad else "ok     ", result.text)
    state = load_state(STATE_DIR / "state.json")
    if state["last_run"]:
        print(f"\nlast automatic check: {(time.time() - state['last_run']) / 60:.0f} min ago")
    else:
        print("\nno automatic check has run yet")
    if state["pending"]:
        print(f"{len(state['pending'])} message(s) not sent, see {STATE_DIR / 'sysmon.log'}")


def command_report(config, now_requested, output):
    """Send the daily report, once per day from the configured hour.

    Cron calls this every hour, so a failed email is tried again, and the report
    also arrives if the machine was off at that time.
    """
    settings = config.get("report", {})
    mark = STATE_DIR / "report-sent"
    today = str(date.today())
    if not now_requested and not output:
        if datetime.now().hour < settings.get("hour", 8):
            return
        if mark.exists() and mark.read_text() == today:
            return
    with open(STATE_DIR / "report-lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit("another report is being prepared")
        snapshots = storage.snapshots_for_report(
            STATE_DIR / "storage", config["disks"], fresh=now_requested or bool(output))
        now = time.time()
        subject, text, html = mail.daily(
            run_checks(config), load_state(STATE_DIR / "state.json")["events"],
            load_history(STATE_DIR / "history", now), snapshots, config["limits"],
            settings.get("min_change_gib", 1) * mail.GIB, now,
            float(Path("/proc/uptime").read_text().split()[0]),
            settings.get("always_on", True))
        if output:
            Path(output).write_text(html)
            print(f"{subject}\nwritten to {output}")
            return
        send_email(config["email"], subject, text, html)
        if not now_requested:
            mark.write_text(today)
        log.info("report sent")
        print("report sent")


def command_set_password(config):
    prompt = "App password (it is not shown): "
    password = getpass.getpass(prompt) if sys.stdin.isatty() else sys.stdin.readline()
    password = "".join(password.split())  # Google shows it in groups of four
    if len(password) != 16:
        sys.exit(f"an app password has 16 letters, this one has {len(password)}: nothing was saved")
    path = password_file(config["email"])
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with open(descriptor, "w") as file:
        os.fchmod(descriptor, 0o600)
        file.write(password + "\n")
    print("saved, sending a test alarm...")
    results = run_checks(config)
    subject, text, html = mail.alarm(["TEST: a real alarm describes the problem here"], results)
    send_email(config["email"], subject, text, html)
    print(f"sent to {config['email']['to']}")


def main():
    parser = argparse.ArgumentParser(description="Alarm emails and a daily report of this machine.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="print the current values")
    commands.add_parser("check", help="run the checks once (cron, every minute)")
    commands.add_parser("set-password", help="save the app password and send a test alarm")
    report = commands.add_parser("report", help="send the daily report if it is due (cron, every hour)")
    report.add_argument("--now", action="store_true", help="send it now")
    report.add_argument("--output", metavar="FILE", help="write the HTML to a file, send nothing")
    arguments = parser.parse_args()

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(
        STATE_DIR / "sysmon.log", maxBytes=1_000_000, backupCount=3)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)

    # Cron discards the output, so every failure must reach the log.
    try:
        config = tomllib.loads(CONFIG.read_text())
        if arguments.command == "check":
            command_check(config)
        elif arguments.command == "status":
            command_status(config)
        elif arguments.command == "set-password":
            command_set_password(config)
        else:
            command_report(config, arguments.now, arguments.output)
    except (OSError, smtplib.SMTPException) as error:
        log.error("%s failed: %s", arguments.command, error)
        sys.exit(f"sysmon: {error}")
    except Exception as error:
        log.exception("%s failed", arguments.command)
        sys.exit(f"sysmon: {type(error).__name__}: {error}")


if __name__ == "__main__":
    main()
