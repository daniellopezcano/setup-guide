#!/usr/bin/python3
"""Check memory, disks and temperatures, and email when something is wrong.

    sysmon status       print the current values
    sysmon check        run the checks once (this is what cron calls)
    sysmon test-email   send a test message

Only needs the Python 3.11+ of Debian. Settings: ~/.config/sysmon/config.toml
Log and state: ~/.local/state/sysmon/
"""

import argparse
import fcntl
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
from email.message import EmailMessage
from pathlib import Path
from typing import NamedTuple

CONFIG = Path("~/.config/sysmon/config.toml").expanduser()
STATE_DIR = Path("~/.local/state/sysmon").expanduser()
EMAIL_RETRY_SECONDS = 30 * 60

log = logging.getLogger("sysmon")


class Result(NamedTuple):
    name: str  # identifies the check between runs
    bad: bool
    text: str


# --- Checks ------------------------------------------------------------------

def check_memory(limits):
    info = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, value = line.split(":")
        info[key] = int(value.split()[0]) / 1024**2  # GiB
    total, available = info["MemTotal"], info["MemAvailable"]
    percent = 100 * (total - available) / total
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


def check_temperatures(limits, root=Path("/sys/class/hwmon")):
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
        label_file = sensor.with_name(f"{stem}_label")
        label = label_file.read_text().strip() if label_file.exists() else stem
        readings.append((critical - value, f"{chip} {label} {value:.0f}°C (critical {critical:.0f}°C)"))
    if not readings:
        return []
    readings.sort()
    hot = [text for margin, text in readings if margin <= limits["temp_margin_c"]]
    text = "temperature: " + ("; ".join(hot) if hot else f"closest to its limit: {readings[0][1]}")
    return [Result("temperature", bool(hot), text)]


def check_gpu(limits):
    if not shutil.which("nvidia-smi"):
        return []
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=index,temperature.gpu,memory.used,memory.total",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=30, check=True,
        ).stdout
        results = []
        for line in out.splitlines():
            index, temp, used, total = (int(x) for x in line.split(","))
            text = f"gpu {index} {temp}°C, {used} of {total} MiB used"
            results.append(Result(f"gpu {index}", temp >= limits["gpu_temp_c"], text))
        return [Result("gpu driver", False, "gpu driver responds"), *results]
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        return [Result("gpu driver", True, f"gpu driver: nvidia-smi failed: {error}")]


def run_checks(config):
    limits = config["limits"]
    return [
        *check_memory(limits),
        *check_disks(config["disks"], limits),
        *check_temperatures(limits),
        *check_gpu(limits),
    ]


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
            if alert["active"] and now - alert["notified"] >= remind_seconds:
                messages.append(f"STILL: {result.text}")
                alert["notified"] = now
            continue
        alert["streak"] += 1
        if alert["streak"] >= consecutive:
            alert.update(active=result.bad, streak=0, notified=now)
            messages.append(f"{'PROBLEM' if result.bad else 'RECOVERED'}: {result.text}")
    return messages


def send_email(settings, subject, body):
    password = Path(settings["password_file"]).expanduser().read_text().strip()
    message = EmailMessage()
    message["From"] = settings["from"]
    message["To"] = settings["to"]
    message["Subject"] = subject
    message.set_content(body)
    with smtplib.SMTP_SSL(settings["smtp_host"], settings["smtp_port"], timeout=30,
                          context=ssl.create_default_context()) as smtp:
        smtp.login(settings["from"], password)
        smtp.send_message(message)


def deliver(settings, state, now, send=send_email):
    """Send the waiting messages; if that fails, keep them and retry later."""
    if not state["pending"] or now < state["retry_at"]:
        return
    host = socket.gethostname()
    first = state["pending"][0].splitlines()[0]
    more = f" (+{len(state['pending']) - 1})" if len(state["pending"]) > 1 else ""
    try:
        send(settings, f"[{host}] {first}{more}", "\n\n".join(state["pending"]) + "\n")
    except (OSError, smtplib.SMTPException) as error:
        state["retry_at"] = now + EMAIL_RETRY_SECONDS
        log.error("email failed, next try in %d min: %s", EMAIL_RETRY_SECONDS // 60, error)
    else:
        log.info("email sent with %d message(s)", len(state["pending"]))
        state.update(pending=[], retry_at=0)


# --- Commands --------------------------------------------------------------------

def load_state(path):
    state = {"alerts": {}, "pending": [], "retry_at": 0, "last_run": 0}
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
        messages = update_alerts(state["alerts"], run_checks(config), now,
                                 config["consecutive"], config["remind_hours"] * 3600)
        for message in messages:
            log.warning(message)
        state["last_run"] = now
        if "email" in config:
            state["pending"] += messages
            save_state(path, state)  # keep the messages even if sending is interrupted
            deliver(config["email"], state, now)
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


def main():
    parser = argparse.ArgumentParser(description="Monitor memory, disks and temperatures.")
    parser.add_argument("command", choices=["status", "check", "test-email"])
    command = parser.parse_args().command

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(
        STATE_DIR / "sysmon.log", maxBytes=1_000_000, backupCount=3)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)

    # Cron discards the output, so every failure must reach the log.
    try:
        config = tomllib.loads(CONFIG.read_text())
        if command == "check":
            command_check(config)
        elif command == "status":
            command_status(config)
        else:
            send_email(config["email"], f"[{socket.gethostname()}] sysmon test", "It works.\n")
            print("sent")
    except Exception as error:
        log.exception("%s failed", command)
        sys.exit(f"sysmon: {type(error).__name__}: {error}")


if __name__ == "__main__":
    main()
