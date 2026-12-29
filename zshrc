# Interactive Zsh. Login shells already ran .zprofile.
typeset -U path PATH fpath
if [[ ! -o login && ( -z ${HOMEBREW_PREFIX:-} || -z ${commands[brew]:-} ) ]]; then
    [[ -r ${ZDOTDIR:-$HOME}/.zprofile ]] && source "${ZDOTDIR:-$HOME}/.zprofile"
fi
if [[ -n ${HOMEBREW_PREFIX:-} && -d $HOMEBREW_PREFIX/share/zsh/site-functions ]]; then
    fpath=("$HOMEBREW_PREFIX/share/zsh/site-functions" $fpath)
fi
path=("$HOME/.local/bin" $path)

# History
# ---------------------------------------------------------------------------
HISTFILE="$HOME/.zsh_history"
HISTSIZE=50000
SAVEHIST=50000

setopt extended_history         # record timestamp and duration per command
setopt hist_expire_dups_first
setopt hist_ignore_dups
setopt hist_ignore_space        # a line starting with a space is not recorded
setopt hist_verify              # !! expands for review instead of running
setopt share_history            # history shared across open shells

# ---------------------------------------------------------------------------
# Shell options
# ---------------------------------------------------------------------------
setopt auto_cd                  # typing a bare path cds into it
setopt auto_pushd               # every cd pushes; `cd -<TAB>` lists where you have been
setopt pushd_ignore_dups
setopt extended_glob
setopt interactive_comments     # allow # comments on the interactive line
setopt no_beep

# ---------------------------------------------------------------------------
# Completion
# ---------------------------------------------------------------------------
# Check the completion directories on first use and after a day.
autoload -Uz compinit
_zdump="${ZDOTDIR:-$HOME}/.zcompdump"
if [[ -f $_zdump && -z ${_zdump}(#qN.mh+24) ]]; then
    compinit -C -d "$_zdump"
else
    compinit -d "$_zdump"
fi
unset _zdump

zstyle ':completion:*' menu select
zstyle ':completion:*' matcher-list 'm:{a-zA-Z}={A-Za-z}'   # complete case-insensitively
zstyle ':completion:*' use-cache on
zstyle ':completion:*' cache-path "${XDG_CACHE_HOME:-$HOME/.cache}/zsh"

# ---------------------------------------------------------------------------
# Keys
# ---------------------------------------------------------------------------
bindkey -e                                      # emacs mode

# Up/Down search history by what is already typed, not blindly.
autoload -Uz up-line-or-beginning-search down-line-or-beginning-search
zle -N up-line-or-beginning-search
zle -N down-line-or-beginning-search
bindkey '^[[A' up-line-or-beginning-search
bindkey '^[[B' down-line-or-beginning-search

bindkey '^[[1;5C' forward-word                  # Ctrl+Right
bindkey '^[[1;5D' backward-word                 # Ctrl+Left
bindkey '^[[3~'   delete-char

# ---------------------------------------------------------------------------
# Prompt
# ---------------------------------------------------------------------------
# Cache generated shell integrations. Keep session state (including the prompt) live.
_dotfiles_init_zsh() {
    local exe=${commands[$1]:A} dir=${XDG_CACHE_HOME:-$HOME/.cache}/zsh/init
    local file=$dir/$1.zsh stamp tmp code
    if [[ -f $file && -O $file && ! -L $file && $file -nt $exe && $file -nt ${ZDOTDIR:-$HOME}/.zshrc ]] &&
        IFS= read -r stamp < "$file" && [[ $stamp == "# $exe" ]]; then
        source "$file"
        return
    fi
    code=$("$@") || return
    if [[ -n $code ]] && { [[ -d $dir ]] || command mkdir -p -m 700 "$dir"; } &&
        [[ -O $dir && ! -L $dir ]] && tmp=$(command mktemp "$dir/.$1.XXXXXXXX"); then
        print -r -- "# $exe"$'\n'"$code" >| "$tmp" && command mv -f "$tmp" "$file" ||
            command rm -f "$tmp"
    fi
    eval "$code"
}

# Guarded: on a machine where starship is not installed we want the plain
# zsh prompt, not an error on every single startup.
command -v starship >/dev/null && _dotfiles_init_zsh starship init zsh

# ---------------------------------------------------------------------------
# Aliases
# ---------------------------------------------------------------------------
# Config
alias efc='nvim ~/.zshrc'
alias sf='source "${ZDOTDIR:-$HOME}/.zshrc"'
alias evc='nvim ~/.config/nvim'

# eza: `ls` with colours by type, icons and git status.
# All guarded: on a machine without eza this falls back to the normal `ls`
# rather than leaving the terminal with no `ls` at all.
# Interactive shells only: with no path and an open stdin, eza waits for input
# forever, which hung commands run by scripts and coding agents.
if [[ -o interactive ]] && command -v eza >/dev/null; then
    alias ls='eza --icons --group-directories-first'
    alias ll='eza --icons --group-directories-first --long --git --header'
    alias la='eza --icons --group-directories-first --long --git --header --all'
    alias lt='eza --icons --group-directories-first --tree --level=2'
fi

# bat: `cat` with syntax highlighting.
# On Debian/Ubuntu the binary is called `batcat`, not `bat`: the `bat` name was
# already taken by the bacula-console-qt package. Everywhere else it is `bat`.
command -v batcat >/dev/null && alias bat='batcat'

# Git
alias gst='git status'
alias gaa='git add -A'
alias gc='git commit'
alias gcm='git checkout main'
alias gd='git diff'
alias gdc='git diff --cached'
alias co='git checkout'
alias gup='git push'
alias upf='git push --force-with-lease'   # plain --force overwrites whatever someone else pushed
alias pu='git pull'
alias pur='git pull --rebase'
alias fe='git fetch'
alias re='git rebase'
alias lr='git l -30'
unalias cdr 2>/dev/null  # Also works when reloading an older shell with sf.
cdr() {
    local root
    root=$(git rev-parse --show-toplevel) || return 1
    builtin cd -- "$root"
}
alias hs='git rev-parse --short HEAD'
alias hm='git log --format=%B -n 1 HEAD'

alias bear='clear && echo "Clear as a bear!"'

# Optional aliases generated by the installer for this machine.
[ -r "$HOME/.config/dotfiles/claude-accounts.zsh" ] \
    && source "$HOME/.config/dotfiles/claude-accounts.zsh"

# ---------------------------------------------------------------------------
# Functions
# ---------------------------------------------------------------------------
vim() {
    nvim "$@"
}

# Search each parent and its immediate subdirectories, nearest first.
up() {
    [[ -n ${1:-} ]] || { print -u2 'Usage: , directory_name'; return 1; }
    local dir=$PWD entry
    while [[ $dir != / ]]; do
        dir=${dir:h}
        if [[ ${dir:t} == *"$1"* ]]; then
            builtin cd -- "$dir"
            return
        fi
        for entry in "$dir"/*"$1"*(ND/); do
            builtin cd -- "$entry"
            return
        done
    done
    print -u2 -- "No directory matching '$1' was found"
    return 1
}
alias ,='up'

# Fuzzy checkout over branches sorted by date.
fo() {
    local branch
    branch=$(git branch --no-color --sort=-committerdate --format='%(refname:short)' | fzf --header 'git checkout')
    [[ -n "$branch" ]] && git checkout "$branch"
}

# Check out one of your own PRs.
po() {
    local choice
    choice=$(gh pr list --author @me --json headRefName,number,title \
        --jq '.[] | [.headRefName, "#\(.number)", .title] | @tsv' |
        fzf --header 'checkout PR') || return
    [[ -n $choice ]] && git checkout "${choice%%$'\t'*}"
}

# ---------------------------------------------------------------------------
# Toolchains
# ---------------------------------------------------------------------------
# bun
export BUN_INSTALL="$HOME/.bun"
path=("$BUN_INSTALL/bin" $path)
[ -s "$BUN_INSTALL/_bun" ] && source "$BUN_INSTALL/_bun"

# Prefer rustup over Homebrew in both login and nested shells.
[[ -d $HOME/.cargo/bin ]] && path=("$HOME/.cargo/bin" $path)
export CARGO_BUILD_JOBS="${CARGO_BUILD_JOBS:-4}"

# fzf shell integration: Ctrl+R over history, Ctrl+T to insert a path, Alt+C to
# cd into a directory. Without this fzf is only ever reached through the fo()
# and po() helpers above, which is most of the tool left on the table.
# Needs compinit already run, hence its place down here.
if command -v fzf >/dev/null; then
    _dotfiles_init_zsh fzf --zsh

    # fd backs the file and directory pickers: it honours .gitignore and skips
    # .git, which plain find does not.
    if command -v fd >/dev/null; then
        export FZF_DEFAULT_COMMAND='fd --type f --hidden --follow --exclude .git'
        export FZF_CTRL_T_COMMAND="$FZF_DEFAULT_COMMAND"
        export FZF_ALT_C_COMMAND='fd --type d --hidden --follow --exclude .git'
    fi
fi

# zoxide: `cd` that remembers where you go most — `z proj` from anywhere.
# Deliberately last: it hooks into the prompt and wants compinit already done.
# It does not touch `cd`, so the `up` function and its `,` alias are unaffected;
# it adds `z` and `zi`, the latter with an fzf picker.
command -v zoxide >/dev/null && _dotfiles_init_zsh zoxide init zsh
unfunction _dotfiles_init_zsh

# Railway is optional.
if [[ -r $HOME/.railway/env ]]; then
    source "$HOME/.railway/env"
fi
# <<< railway initialize <<<

# Settings for this machine only. Kept outside this repo, which is public.
if [[ -r $HOME/.config/dotfiles/local.zsh ]]; then
    source "$HOME/.config/dotfiles/local.zsh"
fi
