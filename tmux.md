# tmux

`tmux` keeps your programs running when the SSH connection closes, and splits one terminal into several. It does the same as [[screen]] with easier configuration.

The configuration is [`dotfiles/tmux.conf`](dotfiles/tmux.conf). It uses the **same prefix as screen, `Ctrl+a`** (the tmux default is `Ctrl+b`).

## Sessions

| Command | Description |
| --- | --- |
| `tmux new -s name` | New session |
| `tmux ls` | List sessions |
| `tmux attach -t name` | Return to a session |
| `tmux new -A -s name` | Return to the session, or create it |
| `tmux kill-session -t name` | End a session |

## Keys

Press `Ctrl+a`, release it, and then press:

| Key | Description |
| --- | --- |
| `d` | Leave the session, which keeps running |
| `c` | New window |
| `n` / `p` / `1`-`9` | Next / previous / numbered window |
| `,` | Rename the window |
| <code>&#124;</code> / `-` | Split into left and right / top and bottom |
| arrow keys | Move between panes |
| `z` | Maximize the pane, or restore it |
| `x` | Close the pane |
| `[` | Scroll and search the output (`q` to leave) |
| `r` | Reload the configuration |
| `Ctrl+a` | Send a real `Ctrl+a` (start of the line) |

The mouse also works: click a pane, drag the borders, scroll. To select text with the terminal itself, hold `Shift`.

## Example: a long calculation

```bash
ssh myserver
tmux new -A -s simulation
python long_script.py 2>&1 | tee run.log
# Ctrl+a d, close the laptop, and later:
ssh -t myserver tmux attach -t simulation
```
