"""Filesystem operations for setup-and-install.sh. Package and account prompts stay in Bash."""
import argparse
from pathlib import Path
import re
import sys

from actualiza import (REPO, planned_links, recorded_links, remove_links,
                       replace_file, save, state_file, sync_links, tomllib)


def install(home, backup, dry_run, policy):
    config = home / '.codex/config.toml'
    initial = None
    if not config.exists() and not config.is_symlink():
        initial = (REPO / 'codex_config.toml').read_text()
        tomllib.loads(initial)
    count = sync_links(home, planned_links('todo'), backup, dry_run, policy, prune=True)
    print(f'Enlaces con cambios: {count}')
    if initial is not None:
        print('WOULD CREATE' if dry_run else 'CREATE', config)
        if not dry_run:
            replace_file(config, text=initial)
    print('Revisa /hooks en Codex si hay definiciones nuevas.')


def account(home, directory, backup, dry_run):
    if (directory.parent != home or directory.is_symlink()
            or not re.fullmatch(r'\.claude-[a-zA-Z0-9_-]+', directory.name)):
        raise ValueError(f'Cuenta secundaria no válida: {directory}')
    for src, rel in planned_links('claude'):
        dest = directory / Path(rel).relative_to('.claude')
        if dest.name == 'settings.json':
            text = (REPO / src).read_text().replace('/.claude/', f'/{directory.name}/')
            if dest.is_file() and not dest.is_symlink() and dest.read_text() == text:
                continue
            print('WOULD UPDATE' if dry_run else 'UPDATE', dest)
            if not dry_run:
                if dest.exists() or dest.is_symlink():
                    save(dest, backup / dest.relative_to(home))
                replace_file(dest, text=text)
        else:
            shared_link(home, REPO / src, dest, backup, dry_run)
    for name in ('plugins', 'skills'):
        shared = home / '.claude' / name
        if shared.is_dir():
            shared_link(home, shared, directory / name, backup, dry_run)


def shared_link(home, source, dest, backup, dry_run):
    if dest.is_symlink() and dest.resolve() == source.resolve():
        return
    if dest.is_dir() and not dest.is_symlink():
        raise ValueError(f'Se conserva el directorio local: {dest}')
    print('WOULD LINK' if dry_run else 'LINK', dest)
    if not dry_run:
        if dest.exists() or dest.is_symlink():
            save(dest, backup / dest.relative_to(home))
        replace_file(dest, link=source)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['install', 'uninstall', 'account'])
    parser.add_argument('--backup', required=True, type=Path)
    parser.add_argument('--policy', choices=['ask', 'repo', 'local', 'report'], default='report')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--directory', type=Path)
    args = parser.parse_args()
    home = Path.home()
    try:
        if args.action == 'install':
            install(home, args.backup, args.dry_run, args.policy)
        elif args.action == 'uninstall':
            remove_links(home, recorded_links(home), args.dry_run)
            if not args.dry_run:
                state_file(home).unlink(missing_ok=True)
        elif args.directory:
            account(home, args.directory, args.backup, args.dry_run)
        else:
            parser.error('Falta --directory')
    except (OSError, EOFError, ValueError, RuntimeError) as exc:
        sys.exit(f'Error: {exc}')


if __name__ == '__main__':
    main()
