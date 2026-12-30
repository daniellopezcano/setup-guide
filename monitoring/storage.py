"""Measure who uses the space of each disk, and compare it with other days."""

import json
import os
import pwd
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta

DEPTH = 2  # folders are reported up to this level below the mount point
KEEP_DAYS = 60


def scan_disk(mount):
    """Return {folder: {uid: bytes}} and the number of folders without permission.

    Each file counts in one folder only, so the values add up to the total.
    """
    folders = defaultdict(lambda: defaultdict(int))
    unreadable = 0
    device = os.lstat(mount).st_dev
    seen_links = set()
    stack = [(mount, 0, mount)]
    while stack:
        path, level, folder = stack.pop()
        try:
            entries = os.scandir(path)
        except OSError:
            unreadable += 1
            continue
        with entries:
            for entry in entries:
                try:
                    st = entry.stat(follow_symlinks=False)
                    is_dir = entry.is_dir(follow_symlinks=False)
                except OSError:
                    continue
                if st.st_dev != device:
                    continue  # another disk is mounted here
                if is_dir:
                    child = entry.path if level < DEPTH else folder
                    stack.append((entry.path, level + 1, child))
                    folders[child][st.st_uid] += st.st_blocks * 512
                    continue
                if st.st_nlink > 1:  # count files with several names once
                    if st.st_ino in seen_links:
                        continue
                    seen_links.add(st.st_ino)
                folders[folder][st.st_uid] += st.st_blocks * 512
    return {name: dict(users) for name, users in folders.items()}, unreadable


def user_name(uid):
    try:
        return pwd.getpwuid(uid).pw_name if uid == 0 or uid >= 1000 else "system"
    except KeyError:
        return f"user {uid}"


def take_snapshot(mounts):
    """Scan the disks at the same time, with low priority."""
    mounts = [m for m in mounts if os.path.ismount(m)]
    snapshot = {"time": time.time(), "disks": {}}
    with ProcessPoolExecutor(len(mounts), initializer=os.nice, initargs=(10,)) as pool:
        for mount, (folders, unreadable) in zip(mounts, pool.map(scan_disk, mounts)):
            st = os.statvfs(mount)
            named = {}
            for folder, users in folders.items():
                sizes = defaultdict(int)
                for uid, size in users.items():
                    sizes[user_name(uid)] += size
                named[folder] = sizes
            snapshot["disks"][mount] = {
                "used": (st.f_blocks - st.f_bfree) * st.f_frsize,
                "free": st.f_bavail * st.f_frsize,
                "unreadable": unreadable,
                "folders": named,
            }
    return snapshot


def save(directory, snapshot, day):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{day}.json"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(snapshot))
    temporary.replace(path)
    for old in directory.glob("*.json"):
        if old.stem < str(day - timedelta(days=KEEP_DAYS)):
            old.unlink()


def load(directory, day):
    try:
        return json.loads((directory / f"{day}.json").read_text())
    except (FileNotFoundError, ValueError):
        return None


def load_before(directory, day, oldest_days=KEEP_DAYS):
    """The newest snapshot of `day` or earlier, up to `oldest_days` before it."""
    for days in range(oldest_days + 1):
        snapshot = load(directory, day - timedelta(days=days))
        if snapshot:
            return snapshot
    return None


def by_user(snapshot):
    """{user: {disk: bytes}}"""
    users = defaultdict(lambda: defaultdict(int))
    for mount, disk in snapshot["disks"].items():
        for sizes in disk["folders"].values():
            for user, size in sizes.items():
                users[user][mount] += size
    return users


def by_folder(snapshot):
    """{folder: {user: bytes}} of all the disks."""
    return {name: sizes for disk in snapshot["disks"].values()
            for name, sizes in disk["folders"].items()}


def changes(new, old, minimum):
    """[(difference, folder, user)] of at least `minimum` bytes, largest first."""
    common = [mount for mount in new["disks"] if mount in old["disks"]]
    new = by_folder({"disks": {m: new["disks"][m] for m in common}})
    old = by_folder({"disks": {m: old["disks"][m] for m in common}})
    found = []
    for folder in new.keys() | old.keys():
        a, b = old.get(folder, {}), new.get(folder, {})
        for user in a.keys() | b.keys():
            difference = b.get(user, 0) - a.get(user, 0)
            if abs(difference) >= minimum:
                found.append((difference, folder, user))
    return sorted(found, key=lambda item: -abs(item[0]))


def snapshots_for_report(directory, mounts, fresh):
    """Return (now, yesterday, last week). The first scan of the day is kept."""
    today = date.today()
    current = load(directory, today)
    if current is None or fresh:
        saved_today = current is not None
        current = take_snapshot(mounts)
        if not saved_today:
            save(directory, current, today)
    return (current, load_before(directory, today - timedelta(days=1)),
            load_before(directory, today - timedelta(days=7), oldest_days=3))
