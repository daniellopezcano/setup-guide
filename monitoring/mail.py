"""Build the emails. Only tables and inline styles, which every mail program shows."""

import socket
import time
from html import escape

import storage

GIB = 1024**3
INK, MUTED, LINE, TRACK, PAGE = "#191919", "#666666", "#e4e4e4", "#e9edf2", "#f3f4f6"
BLUE, RED = "#257de0", "#dc3c3d"
# level: (icon, bar color, dark text, light background)
LEVELS = {
    "ok": ("✅", "#0aac23", "#006c10", "#e8f7ea"),
    "warning": ("⚠️", "#fbb315", "#7a4f00", "#fff5dc"),
    "problem": ("🔴", RED, "#a31f20", "#fdeaea"),
}
FONT = "font-family:-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
TABLE = '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse">'


def size(value):
    value = abs(value)
    if value >= 1024 * GIB:
        return f"{value / GIB / 1024:.2f} TiB"
    return f"{value / GIB:.0f} GiB" if value >= 100 * GIB else f"{value / GIB:.1f} GiB"


def change(value, big=20 * GIB):
    """Signed difference; arrow and sign say the direction, not only the color."""
    if value is None:
        return f'<span style="color:{MUTED}">–</span>'
    if abs(value) < 0.05 * GIB:
        return f'<span style="color:{MUTED}">no change</span>'
    arrow, color, sign = ("▲", BLUE, "+") if value > 0 else ("▼", RED, "−")
    weight = "bold" if abs(value) >= big else "normal"
    return (f'<span style="color:{color}">{arrow}</span> '
            f'<span style="font-weight:{weight}">{sign}{size(value)}</span>')


def cell(content, align="left", extra=""):
    return (f'<td align="{align}" style="padding:7px 6px;border-top:1px solid {LINE};'
            f'vertical-align:middle;{extra}">{content}</td>')


def table(headers, rows):
    """headers: [(text, align)]; rows: lists of HTML strings."""
    head = "".join(f'<th align="{align}" style="padding:4px 6px;font-size:12px;font-weight:normal;'
                   f'color:{MUTED}">{text}</th>' for text, align in headers)
    body = "".join("<tr>" + "".join(cell(c, headers[i][1]) for i, c in enumerate(row)) + "</tr>"
                   for row in rows)
    return f"{TABLE}<tr>{head}</tr>{body}</table>"


def meter(percent, color):
    full = min(max(round(percent), 1), 100)
    rest = f'<td style="background:{TRACK};font-size:0">&nbsp;</td>' if full < 100 else ""
    return (f'{TABLE}<tr style="height:10px;line-height:10px"><td width="{full}%" '
            f'style="background:{color};font-size:0;border-radius:0 4px 4px 0">&nbsp;</td>{rest}</tr></table>')


def columns(values, height=34):
    """One column per hour, 0 to 100%. None means that there is no data."""
    bars = ""
    for value in values:
        pixels = 1 if value is None else max(2, round(height * min(value, 100) / 100))
        color = "#c9ced6" if value is None else BLUE
        bars += (f'<td valign="bottom" style="padding:0 1px;height:{height}px">'
                 f'<div style="width:6px;height:{pixels}px;background:{color};font-size:0;'
                 f'line-height:0;border-radius:2px 2px 0 0">&nbsp;</div></td>')
    return (f'<table role="presentation" cellpadding="0" cellspacing="0" align="right" '
            f'style="border-collapse:collapse;border-bottom:1px solid #c9ced6"><tr>{bars}</tr></table>')


def section(title, content, note=""):
    note = f'<div style="font-size:12px;color:{MUTED};padding:6px 6px 0">{note}</div>' if note else ""
    return (f'<tr><td style="padding:20px 24px 0"><div style="font-size:16px;font-weight:bold;'
            f'padding:0 6px 6px">{title}</div>{content}{note}</td></tr>')


def page(level, title, subtitle, sections):
    icon, bar, dark, light = LEVELS[level]
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta name="color-scheme" content="light"></head>
<body style="margin:0;padding:16px 8px;background:{PAGE};color:{INK};font-size:14px;{FONT}">
<table role="presentation" width="640" align="center" cellpadding="0" cellspacing="0"
 style="width:100%;max-width:640px;background:#ffffff;border-collapse:collapse;color:{INK};font-size:14px;{FONT}">
<tr><td style="background:{light};border-top:6px solid {bar};padding:18px 30px">
<div style="font-size:21px;font-weight:bold;color:{dark}">{icon} {title}</div>
<div style="padding-top:4px;color:{MUTED}">{subtitle}</div></td></tr>
{"".join(sections)}
<tr><td style="padding:22px 30px;font-size:12px;color:{MUTED}">Sent by sysmon on {escape(socket.gethostname())}.
Current values: <code>sysmon status</code></td></tr>
</table></body></html>"""


def bullet_list(items):
    return "".join(f'<div style="padding:3px 6px">{item}</div>' for item in items)


# --- Alarm ---------------------------------------------------------------------

def alarm(messages, results):
    """Return (subject, text, html) for problems that start, continue or end."""
    host = socket.gethostname()
    recovered = all(m.startswith("RECOVERED") for m in messages)
    test = all(m.startswith("TEST") for m in messages)
    level = "ok" if recovered or test else "problem"
    title = ("Test: the alarms work" if test else "Back to normal" if recovered
             else "Alarm: a limit was reached")
    first = messages[0].splitlines()[0]
    more = f" (+{len(messages) - 1})" if len(messages) > 1 else ""
    blocks = []
    for message in messages:
        kind, _, text = message.partition(": ")
        head, _, details = text.partition("\n")
        _, bar, dark, light = LEVELS["ok" if kind in ("RECOVERED", "TEST") else "problem"]
        pre = f'<pre style="font-size:12px;margin:8px 0 0;white-space:pre-wrap">{escape(details)}</pre>' if details else ""
        blocks.append(f'<div style="background:{light};border-left:4px solid {bar};padding:10px 12px;margin:0 6px 8px">'
                      f'<b style="color:{dark}">{kind}</b><br>{escape(head)}{pre}</div>')
    rows = [[LEVELS["problem" if r.bad else "ok"][0], escape(r.text.splitlines()[0])] for r in results]
    html = page(level, title, f"{escape(host)} · {time.strftime('%d %B %Y, %H:%M')}",
                [section("What happened", "".join(blocks)),
                 section("All the checks right now", table([("", "left"), ("", "left")], rows))])
    return f"{LEVELS[level][0]} [{host}] {first}{more}", "\n\n".join(messages) + "\n", html


# --- Daily report ----------------------------------------------------------------

def usage_section(history, now):
    """history: [{"time", "cpu", ...}] of the last 24 hours, one per minute."""
    if not history:
        return section("Use in the last 24 hours", bullet_list(["No data yet."])), []
    rows, text = [], []
    for key, name in [("cpu", "CPU"), ("memory", "Memory"), ("gpu", "GPU"), ("gpu_memory", "GPU memory")]:
        values = [h[key] for h in history if h.get(key) is not None]
        if not values:
            continue
        hours = [[] for _ in range(24)]
        for h in history:
            index = 23 - int((now - h["time"]) // 3600)
            if 0 <= index < 24 and h.get(key) is not None:
                hours[index].append(h[key])
        means = [sum(x) / len(x) if x else None for x in hours]
        average, peak = sum(values) / len(values), max(values)
        rows.append([f"<b>{name}</b>", f"{average:.0f}%", f"{peak:.0f}%", columns(means)])
        text.append(f"{name}: average {average:.0f}%, peak {peak:.0f}%")
    note = "Each column is the average of one hour, from 0 to 100%. The last one is now; gray means no data."
    hottest = []
    for key, name in [("cpu_temp", "CPU"), ("gpu_temp", "GPU")]:
        values = [h[key] for h in history if h.get(key) is not None]
        if values:
            hottest.append(f"{name} {max(values):.0f} °C")
    if hottest:
        note = f"Highest temperatures: {', '.join(hottest)}.<br>{note}"
        text.append(f"Highest temperatures: {', '.join(hottest)}")
    headers = [("", "left"), ("average", "right"), ("peak", "right"), ("last 24 hours", "right")]
    return section("Use in the last 24 hours", table(headers, rows), note), text


def disk_section(current, yesterday, week, limit):
    """Return the section, its text and the warnings."""
    rows, text, warnings = [], [], []
    for mount, disk in current["disks"].items():
        percent = 100 * disk["used"] / (disk["used"] + disk["free"])
        level = "problem" if percent >= limit else "warning" if percent >= limit - 10 else "ok"
        differences = [disk["used"] - old["disks"][mount]["used"] if old and mount in old["disks"] else None
                       for old in (yesterday, week)]
        if level == "warning":
            warnings.append(f"{mount} is {percent:.0f}% full, close to the limit of {limit}%")
        if differences[1] and differences[1] > 0:
            days = (current["time"] - week["time"]) / 86400
            left = disk["free"] / (differences[1] / days)
            if left < 30:
                warnings.append(f"{mount} will be full in about {left:.0f} days if it keeps growing like this week")
        rows.append([f"{LEVELS[level][0]} <b>{escape(mount)}</b>", meter(percent, LEVELS[level][1]),
                     f"{percent:.0f}%", size(disk["free"]), change(differences[0]), change(differences[1])])
        text.append(f"{mount}: {percent:.0f}% used, {size(disk['free'])} free")
    headers = [("", "left"), ('<div style="width:110px">used</div>', "left"), ("", "right"),
               ("free", "right"), ("1 day", "right"), ("7 days", "right")]
    return section("Disks", table(headers, rows)), text, warnings


def user_section(current, yesterday, week):
    now, before, last_week = (storage.by_user(s) if s else None for s in (current, yesterday, week))
    mounts = list(current["disks"])
    rows, text = [], []
    names = set(now) | set(before or {})
    for user in sorted(names, key=lambda u: -sum(now[u].values())):
        total = sum(now[user].values())
        differences = [total - sum(old[user].values()) if old is not None else None for old in (before, last_week)]
        if total < GIB and not any(d and abs(d) >= GIB for d in differences):
            continue
        rows.append([f"<b>{escape(user)}</b>", *(size(now[user][m]) for m in mounts), *map(change, differences)])
        text.append(f"{user}: {size(total)}" + (f", {differences[0] / GIB:+.1f} GiB since the last report"
                                                 if differences[0] is not None else ""))
    headers = [("", "left"), *((escape(m), "right") for m in mounts), ("1 day", "right"), ("7 days", "right")]
    hidden = sum(d["unreadable"] for d in current["disks"].values())
    note = (f"By owner of the files. {hidden} folders cannot be read without administrator permission and are "
            "not included; the table of disks above does include them.") if hidden else "By owner of the files."
    return section("Space by user", table(headers, rows), note), text


def change_section(current, yesterday, minimum):
    if not yesterday:
        return section("Folders that changed", bullet_list(
            ["This is the first measurement. Changes will appear in the next report."])), []
    since = time.strftime("%d %b %H:%M", time.localtime(yesterday["time"]))
    found = storage.changes(current, yesterday, minimum)
    if not found:
        return section("Folders that changed", bullet_list(
            [f"No folder changed by more than {size(minimum)} since {since}."])), []
    rows = [[change(d), escape(folder), escape(user)] for d, folder, user in found[:12]]
    note = f"Since {since}, changes of more than {size(minimum)}."
    if len(found) > 12:
        note += f" {len(found) - 12} smaller ones are not shown."
    text = [f"{d / GIB:+.1f} GiB {folder} ({user})" for d, folder, user in found[:12]]
    return section("Folders that changed", table([("change", "left"), ("folder", "left"), ("owner", "left")], rows), note), text


def largest_section(current, count=10):
    folders = sorted(((sum(sizes.values()), name, max(sizes, key=sizes.get))
                      for name, sizes in storage.by_folder(current).items() if sizes), reverse=True)[:count]
    top = folders[0][0] if folders else 1
    rows = [[f"{escape(name)}", escape(user), meter(100 * total / top, BLUE), size(total)]
            for total, name, user in folders]
    headers = [("", "left"), ("owner", "left"), ('<div style="width:120px">&nbsp;</div>', "left"), ("size", "right")]
    return section("Largest folders", table(headers, rows))


def daily(results, events, history, snapshots, limits, minimum, now, uptime, always_on=True):
    """Return (subject, text, html)."""
    current, yesterday, week = snapshots
    usage, usage_text = usage_section(history, now)
    disks, disk_text, warnings = disk_section(current, yesterday, week, limits["disk_percent"])
    users, user_text = user_section(current, yesterday, week)
    changed, change_text = change_section(current, yesterday, minimum)

    problems = [r.text.splitlines()[0] for r in results if r.bad]
    past = [f"{time.strftime('%d %b %H:%M', time.localtime(t))} {text}" for t, text in events]
    if history and always_on:
        expected = min(1440, (now - history[0]["time"]) / 60)
        if expected > 60 and len(history) < 0.9 * expected:
            warnings.append(f"only {len(history)} of {expected:.0f} checks ran: the machine was off or cron failed")

    level = "problem" if problems else "warning" if warnings or past else "ok"
    title = {"ok": "Everything is fine", "warning": "Fine, with something to look at",
             "problem": "Needs attention"}[level]
    items = ([f"{LEVELS['problem'][0]} {escape(p)}" for p in problems]
             + [f"{LEVELS['warning'][0]} {escape(w)}" for w in warnings])
    if not items:
        items = [f"{LEVELS['ok'][0]} All {len(results)} checks are within their limits"]
    sections = [section("Summary", bullet_list(items))]
    if past:
        sections.append(section("Alarms in the last 24 hours", bullet_list(map(escape, past))))
    sections += [disks, usage, changed, users, largest_section(current)]

    host = socket.gethostname()
    html = page(level, title, f"{escape(host)} · {time.strftime('%A %d %B %Y, %H:%M', time.localtime(now))} · "
                f"on for {uptime / 86400:.0f} days", sections)
    text = [title, "", *problems, *warnings, *past]
    for name, lines in [("Disks", disk_text), ("Last 24 hours", usage_text),
                        ("Folders that changed", change_text), ("Space by user", user_text)]:
        if lines:
            text += ["", name, *(f"  {line}" for line in lines)]
    subject = f"{LEVELS[level][0]} [{host}] {title}: {time.strftime('%d %b', time.localtime(now))}"
    return subject, "\n".join(text) + "\n", html
