#!/usr/bin/env python3
"""Apply a scoped dotfiles update, with backups and no dependency upgrades."""
import argparse
from copy import deepcopy
from datetime import datetime
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
try:
    import tomllib
except ImportError:
    raise SystemExit('Se necesita Python 3.11 o posterior; actualiza Python antes de continuar.')

REPO = Path(__file__).resolve().parents[1]
GROUPS = ('shell', 'terminal', 'claude', 'codex')
DEFAULTS = {
    '': {'model_verbosity': '"low"', 'tool_output_token_limit': '3000'},
    'features': {'hooks': 'true', 'remote_plugin': 'false', 'apps': 'false'},
    'mcp_servers.notion': {'enabled': 'false'},
}


def merge_defaults(text):
    """Change only the six managed scalar settings; verify semantic preservation."""
    before = tomllib.loads(text)
    expected = deepcopy(before)
    for section, values in DEFAULTS.items():
        table = expected
        for part in section.split('.') if section else []:
            table = table.setdefault(part, {})
        for key, literal in values.items():
            table[key] = tomllib.loads('v = ' + literal)['v']
        lines = text.splitlines(keepends=True)
        headers = [(i, line.strip().split('#', 1)[0].strip()) for i, line in enumerate(lines)
                   if line.lstrip().startswith('[')]
        if section:
            match = next((i for i, header in headers if header == '[' + section + ']'), None)
            if match is None:
                text += '\n[' + section + ']\n' + ''.join(k + ' = ' + v + '\n' for k, v in values.items())
                continue
            start = match + 1
        else:
            start = 0
        end = next((i for i, _ in headers if i >= start), len(lines))
        block = ''.join(lines[start:end])
        for key, literal in values.items():
            pattern = re.compile(r'^\s*' + re.escape(key) + r'\s*=.*$', re.M)
            replacement = key + ' = ' + literal
            if pattern.search(block):
                block = pattern.sub(lambda _: replacement, block, count=1)
            else:
                block = replacement + '\n' + block
        text = ''.join(lines[:start]) + block + ''.join(lines[end:])
    if tomllib.loads(text) != expected:
        raise ValueError('Formato TOML no compatible con la edición conservadora; configuración intacta.')
    return text


def relative_path(value):
    if (not isinstance(value, str) or not value or value != value.strip()
            or value != str(Path(value)) or value == '.' or Path(value).is_absolute()
            or '..' in Path(value).parts or any(c in value for c in '\r\n\0')):
        raise ValueError(f'Ruta relativa no válida: {value!r}')
    return value


def planned_links(target):
    with (REPO / 'manifest.toml').open('rb') as f:
        groups = tomllib.load(f)
    if set(groups) != set(GROUPS) or target not in (*GROUPS, 'todo'):
        raise ValueError('Revisa los grupos de manifest.toml')
    links, seen = [], set()
    for name, entries in groups.items():
        if not isinstance(entries, dict) or not entries:
            raise ValueError(f'Grupo vacío o no válido: {name}')
        for src, dest in entries.items():
            relative_path(src)
            relative_path(dest)
            if dest in seen:
                raise ValueError(f'Destino duplicado: {dest}')
            seen.add(dest)
            if target in (name, 'todo'):
                links.append((src, dest))
    return links


def save(path, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        dest.symlink_to(os.readlink(path))
        if path.is_file():
            shutil.copy2(path, dest.with_name(dest.name + '.contents'))
    else:
        shutil.copy2(path, dest)


def replace_file(dest, *, text=None, link=None, copy=None):
    """Prepare a replacement on the same filesystem and rename it atomically."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        pending = Path(tmp) / 'new'
        if link is not None:
            pending.symlink_to(link)
        elif copy is not None:
            shutil.copy2(copy, pending)
        else:
            pending.write_text(text)
            pending.chmod(0o600)
        pending.replace(dest)


def state_file(home):
    return Path(os.environ.get('XDG_STATE_HOME') or home / '.local/state') / 'dotfiles/linked'


def recorded_links(home):
    state = state_file(home)
    if state.is_symlink():
        raise ValueError(f'El registro de enlaces no puede ser un enlace: {state}')
    if not state.exists():
        return []
    return [relative_path(line) for line in state.read_text().splitlines() if line]


def remove_links(home, paths, dry_run):
    for rel in paths:
        path = home / rel
        if not path.is_symlink() or not path.parent.resolve().is_relative_to(home.resolve()):
            continue
        target = Path(os.path.abspath(path.parent / os.readlink(path)))
        if not target.is_relative_to(REPO) or target == REPO:
            continue
        print('WOULD UNLINK' if dry_run else 'UNLINK', path)
        if not dry_run:
            path.unlink()


def choose(src, dest):
    import difflib
    while True:
        reply = input(f'{dest}: [r] repo, [l] local, [d] diff, [s] omitir > ').lower()
        if reply in ('r', 'l', 's'):
            return {'r': 'repo', 'l': 'local', 's': 'report'}[reply]
        if reply == 'd' and dest.is_file():
            print(''.join(difflib.unified_diff(
                src.read_text(errors='replace').splitlines(True),
                dest.read_text(errors='replace').splitlines(True),
                fromfile=str(src), tofile=str(dest))))


def sync_links(home, links, backup, dry_run, policy='repo', prune=False):
    previous = recorded_links(home)
    actions, skipped = [], []
    for src, rel in links:
        source, dest = REPO / src, home / rel
        if not source.is_file() or source.is_symlink() or not source.resolve().is_relative_to(REPO):
            raise ValueError(f'Archivo de origen ausente o no válido: {src}')
        if not dest.parent.resolve().is_relative_to(home.resolve()):
            raise ValueError(f'El destino sale de HOME: {dest}')
        if dest.is_symlink() and dest.resolve() == source.resolve():
            continue
        conflict = dest.exists() or dest.is_symlink()
        if conflict and not (dest.is_file() or dest.is_symlink()):
            raise ValueError(f'No se sustituye un directorio o archivo especial: {dest}')
        action = policy if conflict else 'repo'
        if action == 'ask':
            action = 'report' if dry_run else choose(source, dest)
        if action == 'report':
            skipped.append(rel)
        elif action == 'local' and (dest.is_symlink() or not dest.is_file()):
            raise ValueError(f'Solo se adoptan archivos normales: {dest}')
        else:
            actions.append((source, dest, action, conflict))

    if not dry_run:
        for source, dest, action, conflict in actions:
            if conflict:
                save(dest, backup / dest.relative_to(home))
            if action == 'local':
                save(source, backup / 'repo' / source.relative_to(REPO))

    for source, dest, action, _ in actions:
        verb = 'ADOPT' if action == 'local' else 'LINK'
        print(('WOULD ' if dry_run else '') + verb, dest)
        if dry_run:
            continue
        if action == 'local':
            replace_file(source, copy=dest)
        replace_file(dest, link=source)

    managed = [rel for _, rel in links if rel not in skipped]
    if prune:
        remove_links(home, [rel for rel in previous if rel not in managed and rel not in skipped], dry_run)
    else:
        managed = list(dict.fromkeys(previous + managed))
    if not dry_run and previous != managed:
        replace_file(state_file(home), text=''.join(rel + '\n' for rel in managed))
    if skipped:
        raise ValueError('Conflictos sin resolver: ' + ', '.join(skipped) + '. Usa --yes o --adopt.')
    return len(actions)


def apply(target, home, dry_run=False):
    links = planned_links(target)
    config = home / '.codex/config.toml'
    new_config = None
    if target in ('codex', 'todo'):
        if config.is_symlink():
            raise ValueError('config.toml es un enlace: revisa su destino antes de actualizarlo.')
        if config.exists():
            original = config.read_text()
            merged = merge_defaults(original)
            if merged != original:
                new_config = merged
        else:
            new_config = (REPO / 'codex_config.toml').read_text()
            tomllib.loads(new_config)
    backup = home / '.dotfiles-backup' / ('actualiza-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    changed = sync_links(home, links, backup, dry_run)
    if new_config is not None:
        print(('WOULD UPDATE ' if dry_run else 'UPDATE ') + str(config))
        if not dry_run:
            if config.exists():
                save(config, backup / config.relative_to(home))
            replace_file(config, text=new_config)
    if backup.exists():
        print('BACKUP ' + str(backup))
    if not changed and new_config is None:
        print('Sin cambios: ya está actualizado.')
    if target in ('codex', 'todo'):
        print('Abre una sesión nueva de Codex y revisa /hooks si pide confiar en definiciones nuevas.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', choices=[*GROUPS, 'todo'])
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    if os.name != 'posix':
        parser.error('Ejecuta este comando en macOS, Linux o WSL.')
    if args.target in ('codex', 'todo') and os.environ.get('CODEX_HOME') and Path(os.environ['CODEX_HOME']).resolve() != (Path.home()/'.codex').resolve():
        parser.error('CODEX_HOME personalizado: este instalador gestiona ~/.codex. No se ha modificado nada.')
    try:
        apply(args.target, Path.home(), args.dry_run)
    except (OSError, ValueError, TypeError, RuntimeError) as exc:
        parser.exit(1, 'Error: ' + str(exc) + '\n')


if __name__ == '__main__':
    main()
