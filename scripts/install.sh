#!/usr/bin/env bash
# Set up the terminal of a Debian machine from this repository. No sudo needed.
# Safe to run again: it skips what is done and backs up every file it replaces.
#
#   scripts/install.sh            everything
#   scripts/install.sh dotfiles   only some steps: shell dotfiles tools monitor
set -euo pipefail

REPO=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
BACKUP="$HOME/.local/state/setup-guide/backup-$(date +%Y%m%d-%H%M%S)"
CLI_TOOLS=(bat btop delta direnv duf dust eza fd lazygit ncdu nvtop rg shellcheck tldr tmux zoxide)

info() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33mwarning:\033[0m %s\n' "$*" >&2; }

# link <file in the repository> <destination>
link() {
    local src="$REPO/$1" dst="$2"
    [[ "$(readlink -- "$dst" || true)" == "$src" ]] && return
    mkdir -p -- "$(dirname -- "$dst")"
    if [[ -e "$dst" || -L "$dst" ]]; then
        mkdir -p -- "$BACKUP"
        mv -- "$dst" "$BACKUP/"
        info "old $dst saved in $BACKUP"
    fi
    ln -s -- "$src" "$dst"
    info "linked $dst"
}

clone() {
    [[ -d "$2" ]] || git clone --quiet --depth 1 "$1" "$2"
}

step_shell() {
    [[ -x "$HOME/zsh/bin/zsh" ]] || command -v zsh >/dev/null || warn "zsh is not installed: sudo apt install zsh && chsh -s /usr/bin/zsh"
    local plugins="$HOME/.oh-my-zsh/custom/plugins"
    clone https://github.com/ohmyzsh/ohmyzsh.git "$HOME/.oh-my-zsh"
    clone https://github.com/zsh-users/zsh-autosuggestions.git "$plugins/zsh-autosuggestions"
    clone https://github.com/zsh-users/zsh-syntax-highlighting.git "$plugins/zsh-syntax-highlighting"
    clone https://github.com/junegunn/fzf.git "$HOME/.fzf"
    [[ -x "$HOME/.fzf/bin/fzf" ]] || "$HOME/.fzf/install" --bin
}

step_dotfiles() {
    # local.sh first, so that the new files never run without it.
    if [[ ! -e "$HOME/.config/shell/local.sh" ]]; then
        mkdir -p -- "$HOME/.config/shell"
        cp -- "$REPO/dotfiles/shell/local.example.sh" "$HOME/.config/shell/local.sh"
        info "edit ~/.config/shell/local.sh for the settings of this machine"
    fi
    link dotfiles/shell/env.sh "$HOME/.config/shell/env.sh"
    link dotfiles/shell/interactive.sh "$HOME/.config/shell/interactive.sh"
    link dotfiles/zshenv "$HOME/.zshenv"
    link dotfiles/zshrc "$HOME/.zshrc"
    link dotfiles/profile "$HOME/.profile"
    link dotfiles/bashrc "$HOME/.bashrc"
    link dotfiles/tmux.conf "$HOME/.tmux.conf"
    git config --global --get-all include.path | grep -qxF "$REPO/dotfiles/gitconfig" ||
        git config --global --add include.path "$REPO/dotfiles/gitconfig"
}

step_tools() {
    local root conda=""
    for root in "${CONDA_ROOT:-}" "$HOME/.miniconda3" "$HOME/miniconda3"; do
        if [[ -n "$root" && -x "$root/bin/conda" ]]; then conda="$root/bin/conda"; break; fi
    done
    if [[ -z "$conda" ]]; then
        warn "conda not found, skipping the tools (see 'miniconda installation.md')"
        return
    fi
    [[ -d "$root/envs/cli" ]] || "$conda" env create --yes --file "$REPO/dotfiles/cli-tools.yml"
    # Link only these programs: the environment also holds copies of system ones.
    mkdir -p -- "$HOME/.local/bin"
    local tool
    for tool in "${CLI_TOOLS[@]}"; do
        if [[ -e "$HOME/.local/bin/$tool" && ! -L "$HOME/.local/bin/$tool" ]]; then
            warn "$HOME/.local/bin/$tool already exists, not replaced"
        else
            ln -sfn -- "$root/envs/cli/bin/$tool" "$HOME/.local/bin/$tool"
        fi
    done
}

step_monitor() {
    link monitoring/sysmon.py "$HOME/.local/bin/sysmon"
    if [[ ! -e "$HOME/.config/sysmon/config.toml" ]]; then
        mkdir -p -- "$HOME/.config/sysmon"
        chmod 700 "$HOME/.config/sysmon"
        install -m 600 "$REPO/monitoring/config.example.toml" "$HOME/.config/sysmon/config.toml"
        info "edit ~/.config/sysmon/config.toml, then follow 'System monitoring.md'"
    fi
}

if (( $# == 0 )); then set -- shell tools dotfiles monitor; fi
for step in "$@"; do
    case "$step" in
        shell|dotfiles|tools|monitor) info "step: $step"; "step_$step" ;;
        *) echo "unknown step: $step (use: shell dotfiles tools monitor)" >&2; exit 2 ;;
    esac
done
info "done. Open a new terminal to use the new configuration."
