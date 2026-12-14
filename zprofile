# Homebrew for login shells and standalone interactive shells via .zshrc.
for _brew in /opt/homebrew/bin/brew /home/linuxbrew/.linuxbrew/bin/brew /usr/local/bin/brew; do
    if [[ -x $_brew ]]; then
        eval "$("$_brew" shellenv zsh)"
        break
    fi
done
unset _brew
