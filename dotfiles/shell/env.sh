# Environment for every shell (login or not, interactive or not).
# Read by ~/.zshenv, ~/.profile and ~/.bashrc, so it must stay plain POSIX sh,
# print nothing, and be safe to read more than once.

# Put a directory at the front of PATH, once, and only if it exists.
path_prepend() {
    case ":$PATH:" in
        *":$1:"*) ;;
        *) if [ -d "$1" ]; then PATH="$1:$PATH"; fi ;;
    esac
}

path_prepend "$HOME/zsh/bin"   # zsh installed without sudo
path_prepend "$HOME/.fzf/bin"
path_prepend "$HOME/bin"
path_prepend "$HOME/.local/bin"
export PATH

export EDITOR=vim
export LANG="${LANG:-en_US.UTF-8}"

# Use the desktop's SSH agent, but never replace one that already works:
# with `ssh -A` this variable points to the agent of the computer you came from.
if [ ! -S "${SSH_AUTH_SOCK:-}" ]; then
    if [ -S "${XDG_RUNTIME_DIR:-}/gcr/ssh" ]; then
        export SSH_AUTH_SOCK="$XDG_RUNTIME_DIR/gcr/ssh"
    else
        unset SSH_AUTH_SOCK
    fi
fi

# Settings that only make sense on this machine (not in the repository).
if [ -r "$HOME/.config/shell/local.sh" ]; then
    . "$HOME/.config/shell/local.sh"
fi
