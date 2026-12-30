# `.bashrc`

Read by every **interactive bash**, and also by bash when it runs a command sent through SSH. The first lines therefore only set variables, and the file stops there if the shell is not interactive. See [[Handling Login and Non-Login Shells]].

The file is [`dotfiles/bashrc`](dotfiles/bashrc), and `scripts/install.sh` links it to `~/.bashrc`.

Even if you use zsh, keep it: some programs and servers start bash.

## Aliases and functions

They are in [`dotfiles/shell/interactive.sh`](dotfiles/shell/interactive.sh), shared by bash and zsh:

| Command | What it does |
| --- | --- |
| `ll` | Detailed list, with git status if `eza` is installed |
| `lt` | Tree of two levels |
| `mkcd folder` | Create a folder and enter it |
| `extract file` | Extract any common archive |
| `z name` | Go to a folder you have visited, from any part of its name |
