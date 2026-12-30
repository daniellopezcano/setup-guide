# `.zshrc`

Read by every **interactive zsh**. It sets up Oh My Zsh and the history, and then loads the aliases and tools shared with bash. See [[Handling Login and Non-Login Shells]] for how the files fit together.

The file is [`dotfiles/zshrc`](dotfiles/zshrc), and `scripts/install.sh` links it to `~/.zshrc`.

- **Theme**: `robbyrussell`. See others with `omz theme list`.
- **Plugins**:
  - `git`: short aliases such as `gst` (`git status`) and `gco` (`git checkout`)
  - `sudo`: press `Esc` twice to add `sudo` to the command
  - `colored-man-pages`
  - `zsh-autosuggestions`: suggests commands from the history; accept with `→`
  - `zsh-syntax-highlighting`: shows wrong commands in red; it must be the last plugin
- **History**: 100 000 commands, shared by all open terminals, without duplicates. A command that starts with a space is not saved.

Variables such as `PATH` do not go here but in `~/.config/shell/env.sh` or `local.sh`.

`conda init` is not needed: `interactive.sh` already loads conda, faster. If `conda init` adds its block to this file, delete the block.
