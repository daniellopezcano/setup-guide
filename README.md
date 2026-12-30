# Installation Setup & Coding Guides

How to set up a Debian machine for scientific computing from scratch: the system, the terminal, Python, CUDA, monitoring, SSH and VS Code. It also contains the configuration files and scripts themselves, so a new machine can be configured with one command.

The guides are plain Markdown. They read best in [Obsidian](https://obsidian.md), which follows the links between them.

## Quick start

After installing Debian and Miniconda (steps 1 and 2 below):

```bash
git clone https://github.com/daniellopezcano/setup-guide.git ~/setup-guide
cd ~/setup-guide
scripts/install.sh
```

The script needs no `sudo` and can be run again at any time. It:

1. installs Oh My Zsh, its plugins and `fzf`;
2. installs modern command-line tools in a separate conda environment;
3. links the configuration files in `dotfiles/` to your home directory;
4. links the `sysmon` monitoring command.

Files it replaces are saved in `~/.local/state/setup-guide/`. Because the installed files are links, editing them changes this repository: use `git diff` to see what you changed, and do not move or delete the folder.

## Contents of the repository

| Path | What it is |
| --- | --- |
| `dotfiles/` | Configuration of zsh, bash, tmux and git, and the list of tools |
| `scripts/install.sh` | Installs all of the above |
| `monitoring/` | `sysmon`: alarm emails and a daily report of use, disks and space by user |
| `*.md` | The guides |

## Guides, in the order of a new installation

1. **System**: [Debian from scratch](debian%20scratch%20installation.md) and [useful programs](install_programs.md)
2. **Conda**: [Miniconda](miniconda%20installation.md)
3. **Terminal**: [tools](Install%20Advanced%20Terminal%20Tools.md) and [how the shell files work](Handling%20Login%20and%20Non-Login%20Shells.md) ([zshrc](zshrc.md), [bashrc](bashrc.md), [profile](profile.md))
4. **Persistent sessions**: [tmux](tmux.md) or [screen](screen.md)
5. **Python**: [virtual environments](Setup%20Python%20Virtual%20Environments.md) and a [script to validate them](validate_environment.py.md)
6. **GPU**: [NVIDIA driver, CUDA and PyTorch](Installing%20CUDA,%20cuDNN,%20and%20pytorch.md), with a [PyTorch example](pytorch%20example.md)
7. **Monitoring**: [alarms and daily report with sysmon](System%20monitoring.md) and [sending emails from Python](How%20to%20Send%20Emails%20from%20Python.md)
8. **Remote access**: [SSH keys](SSH%20Keygen.md) and [jump hosts](SSH%20Setup%20with%20a%20Jump%20Host%20for%20Direct%20Remote%20Access.md)
9. **Editors**: [VS Code, local and remote](VS%20code%20installation%20and%20remote%20setup.md), [Codeium](codeium%20guide.md) and [Jupyter in the browser](remote_jupyter_from_browser.md)
10. **Backups**: [Google Drive with rclone](Sync%20Google%20Drive%20&%20Linux%20with%20rclone.md)

## Cheat sheets

[Terminal](Useful_terminal_commands.md) · [Desktop shortcuts](Useful%20system%20Shortcuts.md) · [VS Code shortcuts](VSC_shortcuts.md) · [git](git%20guide.md) · [git submodules](git%20submodules.md) · [Python](py_cheatsheet.py.md) · [matplotlib](matplotlib.md) · [Markdown](markdown%20cheat-sheet.md)

## Contact

Questions and suggestions: **daniellopezcano13@gmail.com**
