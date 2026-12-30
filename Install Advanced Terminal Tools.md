# Terminal tools

`scripts/install.sh` installs everything in sections 2 to 4 without `sudo`. This page explains what each part is and how to install it by hand.

## 1. zsh

zsh is a shell like bash with better completion, suggestions and customization.

```bash
sudo apt install zsh
chsh -s /usr/bin/zsh      # takes effect at the next login
```

<details>
<summary>Without sudo: compile it in your home directory</summary>

It needs a C compiler and the ncurses headers (`libncurses-dev`).

```bash
wget https://sourceforge.net/projects/zsh/files/latest/download -O zsh.tar.xz
tar xf zsh.tar.xz
cd zsh-*/
./configure --prefix="$HOME/zsh"
make && make install
cd .. && rm -r zsh-*/ zsh.tar.xz
```

To make it start at login, see [[Handling Login and Non-Login Shells]].
</details>

## 2. Oh My Zsh and plugins

[Oh My Zsh](https://ohmyz.sh) adds themes and plugins to zsh.

```bash
git clone --depth 1 https://github.com/ohmyzsh/ohmyzsh.git ~/.oh-my-zsh
P=~/.oh-my-zsh/custom/plugins
git clone --depth 1 https://github.com/zsh-users/zsh-autosuggestions.git $P/zsh-autosuggestions
git clone --depth 1 https://github.com/zsh-users/zsh-syntax-highlighting.git $P/zsh-syntax-highlighting
```

Update with `omz update`. The plugins are activated in [[zshrc]].

## 3. fzf

Interactive search of anything.

```bash
git clone --depth 1 https://github.com/junegunn/fzf.git ~/.fzf
~/.fzf/install --bin
```

| Key | Action |
| --- | --- |
| `Ctrl+R` | Search the command history |
| `Ctrl+T` | Insert the path of a file |
| `Alt+C` | Enter a folder |

These keys only work if the shell runs `eval "$(fzf --zsh)"`, which `interactive.sh` does.

## 4. Modern command-line tools

They are in a conda environment called `cli`, listed in [`dotfiles/cli-tools.yml`](dotfiles/cli-tools.yml), and only their programs are linked in `~/.local/bin`. This gives recent versions without `sudo` and without mixing them with your Python environments.

| Tool | Use | Instead of |
| --- | --- | --- |
| `rg text` | Search text in files | `grep -r` |
| `fd name` | Find files | `find` |
| `bat file` | Show a file with colors | `cat` |
| `ll`, `lt` | List files (`eza`) | `ls` |
| `z name` | Go to a visited folder (`zoxide`) | `cd` |
| `duf`, `dust` | Disk space, size of folders | `df`, `du` |
| `ncdu folder` | Explore and delete large folders | `du` |
| `btop` | Processes, memory, network | `top`, `htop` |
| `nvtop` | GPU processes | `nvidia-smi` |
| `delta` | Colored `git diff` (automatic) | |
| `lazygit` | git with menus | |
| `tmux` | Persistent sessions, see [[tmux]] | `screen` |
| `direnv` | Variables that load when entering a folder | |
| `tldr command` | Short examples (run `tldr --update` once) | `man` |
| `shellcheck script.sh` | Find errors in shell scripts | |

```bash
conda update -n cli --all                    # update them
```

To add one, write it in `cli-tools.yml` and in the `CLI_TOOLS` list of `scripts/install.sh`, then run:

```bash
conda env update -f dotfiles/cli-tools.yml
scripts/install.sh tools
```

## 5. Programs that need sudo

```bash
sudo apt install htop screen lm-sensors smartmontools
```

- **lm-sensors**: temperatures and fans. Run `sudo sensors-detect` once, accept the default answers, and then use `sensors`. Inputs with impossible values (0 °C, 127 °C) are not connected.
- **smartmontools**: health of the disks. `sudo smartctl -a /dev/nvme0` shows it, and the `smartd` service checks it regularly.
- **TRIM** for SSDs: `sudo systemctl enable --now fstrim.timer`

For automatic email alerts, see [[System monitoring]].
