# How the shell files work

Each shell reads different files depending on how it starts:

| How it starts | bash reads | zsh reads |
| --- | --- | --- |
| Terminal window, tmux, `zsh` typed in a shell | `.bashrc` | `.zshenv`, `.zshrc` |
| Login: `ssh host`, console | `.profile` | `.zshenv`, `.zshrc` |
| One command: `ssh host command` | `.bashrc` (when bash is the login shell) | `.zshenv` |
| Scripts | nothing | `.zshenv` (zsh scripts) |
| Graphical login | `.profile` | |

zsh does **not** read `.profile`. A login bash reads `~/.bash_profile` instead of `.profile` if that file exists.

## Organization

Each setting is in one place, and the files that the shells read only load it:

```
.zshenv ──┐
.profile ─┼─> ~/.config/shell/env.sh ──> ~/.config/shell/local.sh
.bashrc ──┘
.zshrc ───┬─> ~/.config/shell/interactive.sh
.bashrc ──┘
```

| File | Contents |
| --- | --- |
| `env.sh` | Environment variables for every shell: `PATH`, `EDITOR`, SSH agent |
| `local.sh` | Variables of this machine only (CUDA, paths, temporary folder). Not in the repository |
| `interactive.sh` | Aliases, functions, fzf, zoxide, direnv, conda |
| [[zshrc]] | Oh My Zsh and history |
| [[bashrc]] | Prompt and history of bash |
| [[profile]] | Only loads the others |

To add something: a variable goes in `env.sh`, or in `local.sh` if other machines do not need it. An alias or function goes in `interactive.sh`.

## Rules that avoid problems

- **Print nothing.** Text printed by `.bashrc` or `.zshenv` can break `scp`, `rsync` and programs that read the output of `ssh host command`.
- **Do not export "already loaded" flags.** An exported variable such as `ZSHRC_ALREADY_SOURCED=1` is inherited by every shell started from the first one. Those shells (in tmux, screen, or by typing `zsh`) then skip the file and have no aliases, plugins, saved history or `conda activate`. Files that can be read twice without harm need no flag: `path_prepend` in `env.sh` adds each directory only once.
- **Do not source `.bashrc` from `.zshrc`.** Shared code goes in a file written for both.
- **Do not leave an empty entry in `PATH` or `LD_LIBRARY_PATH`.** `export LD_LIBRARY_PATH=/some/lib:$LD_LIBRARY_PATH` ends in `:` when the variable was empty, and that means "also search the current directory".
- **Do not replace `SSH_AUTH_SOCK` if it works.** With `ssh -A` it points to the agent of the computer you came from.

## Making zsh the default shell

With `sudo`:

```bash
sudo apt install zsh
chsh -s /usr/bin/zsh
```

Without `sudo`, on a server where `chsh` does not accept your own zsh, start it at the end of `~/.bashrc`:

```bash
# Only in an interactive login, so that scp and scripts still work.
if [[ $- == *i* ]] && shopt -q login_shell && [ -x "$HOME/zsh/bin/zsh" ]; then
    export SHELL="$HOME/zsh/bin/zsh"
    exec "$SHELL" -l
fi
```

## Checking the result

```bash
time zsh -ic exit                      # startup time: about 0.2 s
zsh -ic 'zsh -ic "alias | wc -l"'      # a shell inside another one also has its aliases
ssh myserver true | wc -c              # must be 0
```
