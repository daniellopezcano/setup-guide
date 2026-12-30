This guide explains how to configure SSH key-based authentication to connect to a remote server

For using a jump host check [[SSH Setup with a Jump Host for Direct Remote Access]]
## Step 1: Check for Existing SSH Keys
Before creating a new SSH key, verify if keys already exist:
```bash
ls ~/.ssh
```
You should see files like `id_ed25519` and `id_ed25519.pub`. If they exist and are already in use, you can add a new key with a different name (e.g., `id_ed25519_myserver`).
## Step 2: Generate a New SSH Key
Create a new SSH key without overwriting the existing one:
```bash
ssh-keygen -t ed25519 -C "your.email@gmail.com"
```
- When prompted, specify a new filename to avoid overwriting:
  ```plaintext
  Enter file in which to save the key (/home/youruser/.ssh/id_ed25519): /home/youruser/.ssh/id_ed25519_myserver
  ```
- Optionally, add a passphrase for extra security.
- **Parameters**:
  - `-t ed25519`: Specifies the type of key (Ed25519 is faster and more secure than RSA).
  - `-C "your.email@example.com"`: Adds an identifier for the key, typically your email.
To copy the content of the public key file, run:
```bash
cat ~/.ssh/id_ed25519_myserver.pub
```
## Step 3: Configure the `config` File
Create or edit the SSH configuration file at `~/.ssh/config`:
```bash
cd ~/.ssh
touch config # in case it's not already created
```
Add the following lines to the file, specifying the new key:
```plaintext
Host github.com
  AddKeysToAgent yes
  IdentityFile ~/.ssh/id_ed25519_github
```
Another example:
```bash
Host server.example.org
    HostName server.example.org
    User your_user
    IdentityFile ~/.ssh/id_ed25519_myserver  # Change name to the specific id_key
    PubkeyAuthentication yes
    PreferredAuthentications publickey
    ServerAliveInterval 60
    ServerAliveCountMax 10
```
- **`Host server.example.org`** → Defines a shortcut name for the SSH connection.
- **`HostName server.example.org`** → Specifies the actual remote server address.
- **`User your_user`** → Defines the username for the SSH session.
- **`IdentityFile ~/.ssh/id_ed25519_myserver`** → Specifies the private key file for authentication.
- **`PubkeyAuthentication yes`** → Enables authentication using a public key.
- **`PreferredAuthentications publickey`** → Sets public key authentication as the preferred method.
- **`ServerAliveInterval 60`** → Sends a keep-alive packet every 60 seconds to maintain the connection.
- **`ServerAliveCountMax 10`** → Allows up to 10 missed keep-alive packets before disconnecting.

Only for a very old server that fails with `no matching key exchange method found`, add `KexAlgorithms +diffie-hellman-group14-sha1` to that host. It is a weak algorithm, so do not use it for the others. To debug a connection, use `ssh -v` instead of changing the file.

The private keys and the configuration must be readable only by you:
```bash
chmod 700 ~/.ssh
chmod 600 ~/.ssh/config ~/.ssh/id_*
```
## Step 4: Add the Key to the SSH Agent
Only needed if the key has a passphrase, so that you type it once. On a desktop the agent is already running; if `ssh-add -l` says that it cannot connect, start one first with `eval "$(ssh-agent -s)"`.
```bash
ssh-add ~/.ssh/id_ed25519_myserver
```
## Step 5: Access the Remote Server
Log into the remote server using your usual credentials:
```bash
ssh your_user@server.example.org
```
Enter your password when prompted.
## Step 6: Set Up the SSH Key on the Remote Server
The easy way, from your **local** machine:
```bash
ssh-copy-id -i ~/.ssh/id_ed25519_myserver.pub your_user@server.example.org
```
If `ssh-copy-id` is not available, do it by hand:
1. On the remote server, create the `.ssh` directory if it does not exist and set appropriate permissions:
   ```bash
   mkdir -p ~/.ssh
   chmod 700 ~/.ssh
   ```
2. Open (or create) the `~/.ssh/authorized_keys` file:
   ```bash
   nano ~/.ssh/authorized_keys
   ```
3. Paste the public key you copied in **Step 2** at the end of the file. Save and close.
4. Ensure the file has the correct permissions:
   ```bash
   chmod 600 ~/.ssh/authorized_keys
   ```
## Step 7: Test the Connection
From your local machine, test the connection to ensure it works without requiring a password:
```bash
ssh your_user@server.example.org -v
```
You should be logged in without being prompted for a password.
## Step 8: Protect your own SSH server
If other people can reach your machine through SSH, accept only keys. **First check that you can log in with your key, and keep a session open while you change this**: a mistake can lock you out. Everyone who uses the machine needs a key.

Create `/etc/ssh/sshd_config.d/10-hardening.conf` with `sudo`:
```
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
```
```bash
sudo sshd -t && sudo systemctl reload ssh     # check the syntax, then apply
sudo sshd -T | grep -Ei 'permitroot|passwordauth'
```
The first value found wins, so the `Include` line must be at the top of `/etc/ssh/sshd_config`, as in Debian. If you need passwords for some users, keep them but at least disable the access of `root`, and install `fail2ban`.
