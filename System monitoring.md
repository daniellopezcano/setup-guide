# System monitoring

[`monitoring/sysmon.py`](monitoring/sysmon.py) sends two kinds of email about the machine. It replaces the scripts of [monitor_pc](https://github.com/daniellopezcano/monitor_pc) and only needs the Python 3.11 (or later) of Debian.

## Daily report

One email per day. The color of the header and the subject say if everything is fine (✅), if there is something to look at (⚠️) or if a limit was reached (🔴). It contains:

- **Disks**: how full they are, the change in 1 and 7 days, and a warning if one will be full within 30 days
- **Use in the last 24 hours**: CPU, memory and GPU, with the average, the peak and one column per hour
- **Folders that changed**: where data was added or deleted, how much, and the owner of the files
- **Space by user** and the **largest folders**
- Alarms of the last 24 hours, and a warning if the checks were not running

## Alarms

An email at the moment when a problem starts, and another when it ends:

| Check | Problem when |
| --- | --- |
| Memory | More than 90% used, not counting the cache. The email lists the largest processes |
| Each disk | More than 90% of the space or inodes used, or not mounted |
| Temperatures | A sensor is within 5 °C of the critical limit declared by the hardware |
| GPU | Hotter than 88 °C, or the driver does not respond. Skipped if there is no NVIDIA GPU |

- A problem must appear in 3 checks in a row, so a short peak sends nothing.
- If an email cannot be sent, it is kept and tried again after 30 minutes.
- Sensors that declare no critical limit are ignored. Motherboards often report inputs that are not connected as 127 °C.

## Installation

1. Link the program and create the configuration:
    ```bash
    scripts/install.sh monitor
    ```
2. Edit `~/.config/sysmon/config.toml`: the email addresses and the mount points in `disks` (`df -h` shows them). On a laptop, also set `always_on = false`.
3. Create an app password for this machine (one per machine, so that you can revoke them separately) as explained in [[How to Send Emails from Python]], and save it. This also sends a test alarm:
    ```bash
    sysmon set-password
    ```
    It is saved in `~/.config/sysmon/smtp_password`, which only you can read. Never put it in a git repository.
4. Send a first report, to see it in your mail program:
    ```bash
    sysmon report --now
    ```
5. Open the scheduled tasks with `crontab -e` and add these lines, with your user name:
    ```
    * * * * * /usr/bin/python3 /home/your_user/.local/bin/sysmon check
    10 * * * * /usr/bin/python3 /home/your_user/.local/bin/sysmon report
    ```
    The second one runs every hour but sends only one report per day, after the `hour` of the configuration. If the machine was off or the email failed, the next hour tries again.
6. After two minutes, `sysmon status` must show when the last automatic check ran.

## If something fails

```bash
sysmon status                               # is it running? are there unsent messages?
tail ~/.local/state/sysmon/sysmon.log       # alarms and errors
sysmon report --output report.html          # build the report without sending it
```

**Always check step 6.** Cron uses `/usr/bin/python3`, not the Python of conda, and discards error messages if the machine has no mail program. A script that works in the terminal can therefore fail every minute without any sign, for example because `psutil` is only installed in conda.

## Good to know

- The space by user counts the owner of each file. Folders that you cannot read are not included, and the report says how many there are. The table of disks always shows the real total.
- The scan reads every folder once a day, with low priority. It only stores sizes of folders, up to two levels below each disk, never names of files.
- The history is in `~/.local/state/sysmon/`: use for 35 days, sizes for 60.

## Development

```bash
/usr/bin/python3 -m unittest discover monitoring
```
