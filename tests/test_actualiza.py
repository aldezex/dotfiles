import contextlib
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/actualiza.py'
spec = importlib.util.spec_from_file_location('actualiza', SCRIPT)
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)


class UpdateTests(unittest.TestCase):
    def test_preserves_unrelated_config_and_comments(self):
        text = '# Personal settings\nmodel = "custom"\nmodel_reasoning_effort = "high"\n[projects."/home/me/work"]\ntrust_level="trusted"\n[features]\napps=true\nother=true\n[mcp_servers.notion]\nurl="https://example.invalid"\n'
        merged = a.merge_defaults(text)
        parsed = tomllib.loads(merged)
        self.assertEqual(parsed['model'], 'custom')
        self.assertEqual(parsed['model_reasoning_effort'], 'high')
        self.assertEqual(parsed['projects']['/home/me/work']['trust_level'], 'trusted')
        self.assertTrue(parsed['features']['other'])
        self.assertFalse(parsed['features']['apps'])
        self.assertEqual(parsed['mcp_servers']['notion']['url'], 'https://example.invalid')
        self.assertIn('# Personal settings', merged)
        self.assertEqual(a.merge_defaults(merged), merged)

    def test_unusual_layout_rejected(self):
        with self.assertRaises(ValueError):
            a.merge_defaults('features = { apps = true }\n')

    def test_terminal_includes_rex_and_theme(self):
        self.assertIn(("rex.lua", ".config/rex/init.lua"), a.planned_links("terminal"))
        self.assertIn(("Nanowise.ghostty", ".config/rex/Nanowise.ghostty"), a.planned_links("terminal"))

    def test_claude_has_no_global_cleanup(self):
        root = SCRIPT.parents[1]
        self.assertNotIn("session-cleanup.sh", (root / "claude_settings.json").read_text())
        self.assertNotIn("claude_hook_session-cleanup.sh", (root / "manifest.toml").read_text())

    def test_target_selection(self):
        self.assertTrue(a.planned_links('codex'))
        self.assertTrue(all(src.startswith('codex_') for src, _ in a.planned_links('codex')))
        self.assertFalse(any(src.startswith('claude_') for src, _ in a.planned_links('codex')))

    def test_backup_dry_run_and_second_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            config = home / '.codex/config.toml'
            config.parent.mkdir()
            config.write_text('model="my-model"\n')
            agents = home / '.codex/AGENTS.md'
            agents.write_text('old instructions')
            with patch.dict(os.environ, {'XDG_STATE_HOME': str(home / 'state')}):
                with contextlib.redirect_stdout(io.StringIO()):
                    a.apply('codex', home, True)
                self.assertEqual(config.read_text(), 'model="my-model"\n')
                self.assertFalse((home / '.dotfiles-backup').exists())
                with contextlib.redirect_stdout(io.StringIO()):
                    a.apply('codex', home)
                self.assertTrue(agents.is_symlink())
                backups = list((home / '.dotfiles-backup').glob('actualiza-*'))
                self.assertEqual(len(backups), 1)
                self.assertEqual((backups[0] / '.codex/AGENTS.md').read_text(), 'old instructions')
                self.assertEqual((backups[0] / '.codex/config.toml').read_text(), 'model="my-model"\n')
                before = config.stat().st_mtime_ns
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    a.apply('codex', home)
                self.assertIn('Sin cambios', output.getvalue())
                self.assertEqual(config.stat().st_mtime_ns, before)
                self.assertEqual(len(list((home / '.dotfiles-backup').glob('actualiza-*'))), 1)



class LinkTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve() / 'test home'
        self.home.mkdir()
        self.state = self.home / 'state/dotfiles/linked'
        env = patch.dict(os.environ, {'HOME': str(self.home),
                                      'XDG_STATE_HOME': str(self.home / 'state')})
        self.enterContext(env)
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def setup_links(self, *args, ok=True):
        result = subprocess.run(
            ['bash', str(a.REPO / 'setup-and-install.sh'), '--install', '--links-only', *args],
            stdin=subprocess.DEVNULL, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        return result

    def test_setup_and_actualiza_share_manifest_and_preserve_bootstrap_config(self):
        self.setup_links('--dry-run')
        self.assertEqual(list(self.home.iterdir()), [])
        config = self.home / '.codex/config.toml'
        config.parent.mkdir()
        config.write_text('model = "local"\n[features]\napps = true\n')
        original = config.read_bytes()
        self.setup_links()
        self.assertEqual(config.read_bytes(), original)
        all_links = a.planned_links('todo')
        self.assertEqual(self.state.read_text().splitlines(), [d for _, d in all_links])
        for src, dest in all_links:
            self.assertEqual((self.home / dest).resolve(), a.REPO / src)
        before = self.state.stat().st_mtime_ns
        self.setup_links()
        a.apply('terminal', self.home)
        self.assertEqual(self.state.stat().st_mtime_ns, before)
        self.assertFalse((self.home / '.dotfiles-backup').exists())

    def test_only_installer_prunes_stale_repo_links(self):
        old = self.home / '.old'
        foreign = self.home / '.foreign'
        old.symlink_to(a.REPO / 'retired')
        foreign.symlink_to(self.home / 'something-else')
        self.state.parent.mkdir(parents=True)
        self.state.write_text('.old\n.foreign\n')
        a.apply('terminal', self.home)
        self.assertIn('.old', self.state.read_text().splitlines())
        self.setup_links('--dry-run')
        self.assertTrue(old.is_symlink())
        self.setup_links()
        self.assertFalse(old.is_symlink())
        self.assertTrue(foreign.is_symlink())

    def test_uninstall_only_unlinks_recorded_repo_files(self):
        self.setup_links()
        custom = self.home / '.gitconfig'
        custom.unlink()
        custom.write_text('local')
        other = self.home / '.user-link'
        other.symlink_to(a.REPO / 'zshrc')
        cmd = [sys.executable, '-B', str(a.REPO / 'scripts/setup_links.py'),
               'uninstall', '--backup', str(self.home / 'backup')]
        subprocess.run(cmd + ['--dry-run'], check=True, capture_output=True)
        self.assertTrue((self.home / '.zshrc').is_symlink())
        subprocess.run(cmd, check=True, capture_output=True)
        self.assertFalse((self.home / '.zshrc').is_symlink())
        self.assertFalse(self.state.exists())
        self.assertTrue(other.is_symlink())
        self.assertEqual(custom.read_text(), 'local')

    def test_skip_then_repo_wins_with_backup(self):
        path = self.home / '.zshrc'
        path.write_text('local')
        self.setup_links(ok=False)
        self.assertEqual(path.read_text(), 'local')
        self.assertNotIn('.zshrc', self.state.read_text().splitlines())
        self.setup_links('--yes')
        self.assertTrue(path.is_symlink())
        self.assertEqual(next((self.home / '.dotfiles-backup').glob('*/.zshrc')).read_text(), 'local')

    def test_adoption_backs_up_both_versions_and_refuses_directories(self):
        repo = self.home / 'repo-test'
        repo.mkdir()
        (repo / 'src').write_text('old')
        dest = self.home / 'dest'
        dest.write_text('new')
        backup = self.home / 'backup'
        with patch.object(a, 'REPO', repo):
            a.sync_links(self.home, [('src', 'dest')], backup, False, 'local')
            self.assertTrue(dest.is_symlink())
            self.assertEqual((repo / 'src').read_text(), 'new')
            self.assertEqual((backup / 'repo/src').read_text(), 'old')
            self.assertEqual((backup / 'dest').read_text(), 'new')
            dest.unlink()
            dest.mkdir()
            with self.assertRaises(ValueError):
                a.sync_links(self.home, [('src', 'dest')], backup, False)
            self.assertTrue(dest.is_dir())

    def test_bad_manifest_or_state_fails_before_writes(self):
        text = (a.REPO / 'manifest.toml').read_text()
        with patch.object(a, 'REPO', self.home):
            for bad in ('../escape', '/absolute', '.zprofile'):
                (self.home / 'manifest.toml').write_text(text.replace('".zshrc"', '"' + bad + '"'))
                with self.assertRaises(ValueError):
                    a.planned_links('todo')
        self.state.parent.mkdir(parents=True)
        self.state.write_text('../escape\n')
        with self.assertRaises(ValueError):
            a.apply('terminal', self.home)
        self.assertFalse((self.home / '.config').exists())

    def test_account_opt_in_uses_shared_files_and_independent_settings(self):
        self.state.parent.mkdir(parents=True)
        (self.state.parent / 'claude-accounts').write_text(
            'enabled=yes\nprimary=first\nsecondary=second\n')
        self.setup_links()
        account = self.home / '.claude-second'
        self.assertTrue((account / 'CLAUDE.md').is_symlink())
        self.assertFalse((account / 'settings.json').is_symlink())
        self.assertIn('/.claude-second/', (account / 'settings.json').read_text())


if __name__ == '__main__':
    unittest.main()
