# Aliases, functions and tools shared by interactive bash and zsh.
# Every tool is optional: if it is not installed, its lines are skipped.

have() { command -v "$1" >/dev/null 2>&1; }

if [ -n "${ZSH_VERSION:-}" ]; then _shell=zsh; else _shell=bash; fi

# Allow many open files (large simulations, data loaders).
ulimit -Sn 65535 2>/dev/null

# --- Aliases ---------------------------------------------------------------
alias ls='ls --color=auto'
alias grep='grep --color=auto'
alias la='ls -A'
alias l='ls -CF'
if have eza; then
    alias ll='eza -la --git --group-directories-first'
    alias lt='eza --tree --level=2 --group-directories-first'
else
    alias ll='ls -lAh'
fi

# --- Functions -------------------------------------------------------------
# Make a directory and enter it.
mkcd() { mkdir -p -- "$1" && cd -- "$1" || return; }

# Extract any common archive into the current directory.
extract() {
    if [ ! -f "${1:-}" ]; then
        echo "usage: extract <archive>" >&2
        return 1
    fi
    case "$1" in
        *.tar|*.tar.*|*.tgz|*.tbz2|*.txz) tar xf "$1" ;;
        *.zip) unzip "$1" ;;
        *.gz)  gunzip -k "$1" ;;
        *.bz2) bunzip2 -k "$1" ;;
        *.xz)  unxz -k "$1" ;;
        *.zst) unzstd "$1" ;;
        *.rar) unrar x "$1" ;;
        *.7z)  7z x "$1" ;;
        *) echo "extract: unknown format: $1" >&2; return 1 ;;
    esac
}

# --- fzf: Ctrl+R history, Ctrl+T files, Alt+C directories --------------------
if have fzf && [ -t 0 ]; then
    export FZF_DEFAULT_OPTS='--height 40% --layout=reverse --border'
    if have fd; then
        export FZF_DEFAULT_COMMAND='fd --type f --hidden --exclude .git'
        export FZF_CTRL_T_COMMAND="$FZF_DEFAULT_COMMAND"
        export FZF_ALT_C_COMMAND='fd --type d --hidden --exclude .git'
    fi
    if have bat; then
        export FZF_CTRL_T_OPTS="--preview 'bat --style=numbers --color=always --line-range :200 {}'"
    fi
    eval "$(fzf "--$_shell" 2>/dev/null)"
fi

# --- zoxide (`z name`) and direnv --------------------------------------------
if have zoxide; then eval "$(zoxide init "$_shell")"; fi
if have direnv; then eval "$(direnv hook "$_shell")"; fi

# --- Conda -------------------------------------------------------------------
# Same effect as the block written by `conda init`, but faster.
for _root in "${CONDA_ROOT:-}" "$HOME/.miniconda3" "$HOME/miniconda3"; do
    if [ -n "$_root" ] && [ -r "$_root/etc/profile.d/conda.sh" ]; then
        . "$_root/etc/profile.d/conda.sh"
        # A shell opened from an activated environment keeps that environment.
        conda activate "${CONDA_PREFIX:-base}"
        break
    fi
done

unset _shell _root
