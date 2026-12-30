## **1. Installing rclone**
`rclone` is a command-line tool that allows interaction with cloud storage services. In this case, it is used to connect Google Drive with a Debian system.
### **Command used**
```bash
# Install rclone locally (no sudo required)
curl -O https://downloads.rclone.org/rclone-current-linux-amd64.zip
unzip rclone-current-linux-amd64.zip
mkdir -p ~/.local/bin
mv rclone-*-linux-amd64/rclone ~/.local/bin/
rm -r rclone-*-linux-amd64 rclone-current-linux-amd64.zip

```
`~/.local/bin` is already in the `PATH` with the configuration of this repository.

---
## **2. Configuring rclone**
A "remote" was configured in `rclone` to connect to Google Drive.
### **Steps followed**
1. Run the configuration command:
    ```bash
    rclone config
    ```
2. In the configuration wizard:
    - Select `n` to create a new configuration.
    - Assign the name `gdrive` to the remote.
    - Choose `drive` as the storage type.
3. **Authenticate `rclone` with your Google account:**
   - If the machine **has a web browser**, follow the provided authentication link and sign in.
   - If the machine **does not have a web browser** (e.g., a remote server), follow these steps:
     1. When prompted, select `n` to manually authenticate.
     2. Copy the command provided by `rclone`, which looks like:
        ```bash
        rclone authorize "drive" "eyJzY29wZSI6ImRyaXZlIn0"
        ```
     3. Run this command on a **different machine with a web browser** (e.g., your personal computer).
     4. Follow the authentication process in the browser.
     5. Once authenticated, `rclone` will print a long **authorization token** in the terminal.
     6. **Copy and paste** this token back into the remote machine's terminal where `rclone` is prompting for `config_token>`.

4. Verify the connection by listing files in Google Drive:
    ```bash
    rclone ls gdrive:
    ```

---
## **3. Manual Folder Synchronization**
`rclone sync` makes the remote folder **equal** to the local one: what you delete locally is also deleted in Google Drive. If the local folder is empty by mistake, the remote one is emptied too. Two options protect you:

- `--dry-run` shows what would happen without doing it. Always use it the first time.
- `--backup-dir` moves deleted and replaced files to another remote folder instead of losing them.

```bash
mkdir -p ~/logs
rclone sync ~/Documents/1.personal gdrive:1.personal \
    --backup-dir "gdrive:backup/1.personal/$(date +%F)" \
    --log-file ~/logs/rclone_1.personal.log --log-level INFO --dry-run
```
Read the log, and repeat the command without `--dry-run`.

---
## **4. Automating Synchronization with cron**
Save this script as `~/.local/bin/gdrive-sync`, with your own folders, and make it executable with `chmod +x`:
```bash
#!/usr/bin/env bash
# Synchronize some folders with Google Drive.
set -uo pipefail
cd "$HOME/Documents" || exit 1
mkdir -p "$HOME/logs"

# If the previous synchronization is still running, do nothing.
exec 9>"$HOME/logs/gdrive-sync.lock"
flock -n 9 || exit 0

status=0
for folder in 1.personal 2.documentacion obsidian; do
    "$HOME/.local/bin/rclone" sync "$folder" "gdrive:$folder" \
        --backup-dir "gdrive:backup/$folder/$(date +%F)" \
        --max-delete 200 \
        --log-file "$HOME/logs/rclone_$folder.log" --log-level NOTICE || status=1
done
exit "$status"
```
Then open the scheduled tasks with `crontab -e` and add:
```
*/15 * * * * /home/your_user/.local/bin/gdrive-sync
```
- `*/15 * * * *`: every 15 minutes.
- `flock` prevents two synchronizations at the same time.
- `--max-delete 200` stops if more than 200 files would be deleted, which usually means a mistake.
- `--log-level NOTICE` writes only problems, so the logs stay small.

---
## **5. Verifying the Functionality**
To ensure synchronization works correctly:
1. Compare both sides without changing anything:
    ```bash
    rclone check ~/Documents/1.personal gdrive:1.personal
    ```
2. Check the contents of the log file:
    ```bash
    tail -f ~/logs/rclone_1.personal.log
    ```

### **Example Log Output** (with `--log-level INFO`)
```
Transferred:   	          0 B / 0 B, -, 0 B/s, ETA -
Checks:               442 / 442, 100%
Elapsed time:         2.9s

2025/01/17 10:15:04 INFO  : There was nothing to transfer
2025/01/17 10:15:04 INFO  : 
Transferred:   	          0 B / 0 B, -, 0 B/s, ETA -
Checks:               442 / 442, 100%
Elapsed time:         2.8s

2025/01/17 10:20:05 INFO  : guitarra/~$tensiones.pptx: Deleted
2025/01/17 10:20:05 INFO  : guitarra/~$guitar_music_theory_poster.pptx: Deleted
2025/01/17 10:20:05 INFO  : There was nothing to transfer
2025/01/17 10:20:05 INFO  : 
Transferred:   	          0 B / 0 B, -, 0 B/s, ETA -
Checks:               442 / 442, 100%
Deleted:                2 (files), 0 (dirs)
Elapsed time:         3.4s
```
