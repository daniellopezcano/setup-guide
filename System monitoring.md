# System monitoring

[`monitoring/sysmon.py`](monitoring/sysmon.py) sends an email when something is wrong with the machine. It replaces the scripts of [monitor_pc](https://github.com/daniellopezcano/monitor_pc) and only needs the Python 3.11 (or later) of Debian.

| Check | Problem when |
| --- | --- |
| Memory | More than 90% used, not counting the cache |
| Each disk | More than 90% of the space or inodes used, or not mounted |
| Temperatures | A sensor is within 5 °C of the critical limit declared by the hardware |
| GPU | Hotter than 88 °C, or the driver does not respond |

- One email when a problem starts, one every 24 hours while it lasts, and one when it ends.
- A problem must appear in 3 checks in a row, so a short peak sends nothing.
- If an email cannot be sent, it is kept and tried again after 30 minutes.
- Sensors that declare no critical limit are ignored. Motherboards often report inputs that are not connected as 127 °C.

## Installation

1. Link the program and create the configuration:
    ```bash
    scripts/install.sh monitor
    ```
2. Edit `~/.config/sysmon/config.toml`: the email addresses and the mount points in `disks` (`df -h` shows them).
3. Save the app password (see [[How to Send Emails from Python]]) in a file that only you can read:
    ```bash
    (umask 077; read -rs p; echo "$p" > ~/.config/sysmon/smtp_password)
    ```
    Type or paste it and press `Enter`; it is not shown. Never put it in a file of a git repository.
4. Test it:
    ```bash
    sysmon status        # current values
    sysmon test-email    # sends one message
    ```
5. Run it every minute. Open the scheduled tasks with `crontab -e` and add this line, with your user name:
    ```
    * * * * * /usr/bin/python3 /home/your_user/.local/bin/sysmon check
    ```
6. After two minutes, `sysmon status` must show when the last automatic check ran.

## If something fails

```bash
sysmon status                               # is it running? are there unsent messages?
tail ~/.local/state/sysmon/sysmon.log       # alerts and errors
```

**Always check step 6.** Cron uses `/usr/bin/python3`, not the Python of conda, and discards error messages if the machine has no mail program. A script that works in the terminal can therefore fail every minute without any sign, for example because `psutil` is only installed in conda.

## Development

```bash
/usr/bin/python3 -m unittest discover monitoring
```
