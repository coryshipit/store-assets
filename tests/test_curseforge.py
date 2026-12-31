import hashlib
import importlib.util
from unittest.mock import patch
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / 'starter-kit' / 'curseforge'

class CurseForgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.kit = self.base / 'curseforge'
        shutil.copytree(SOURCE, self.kit)
        self.cli = self.kit / 'scripts' / 'curseforge.py'
        (self.kit / 'submissions').mkdir()

    def tearDown(self): self.temp.cleanup()

    def run_cli(self, *args):
        proc = subprocess.run([sys.executable, str(self.cli), *map(str, args)], capture_output=True, text=True)
        return proc.returncode, json.loads(proc.stdout or proc.stderr)

    def zip(self, entries):
        p = self.base / 'addon.zip'
        with zipfile.ZipFile(p, 'w') as z:
            for name, contents in entries: z.writestr(name, contents)
        return p

    def record(self, ident, state='Draft', **extra):
        data = {'id': ident, 'state': state, 'version': '1.0', 'candidate_owner': ident, 'intended_game_versions': ['test'], 'release_type': 'release', **extra}
        (self.kit / 'submissions' / (ident + '.json')).write_text(json.dumps(data))

    def test_valid_zip_and_hash_from_copied_kit(self):
        p = self.zip([('Example/Example.toc', '## Version: 1.0\n## Interface: 110000\n'), ('Example/a.lua', '')])
        code, out = self.run_cli('facts', p, '--addon', 'Example', '--version', '1.0')
        self.assertEqual(code, 0, out)
        self.assertEqual(out['sha256'], hashlib.sha256(p.read_bytes()).hexdigest())
        self.assertEqual(out['tocs'][0]['interfaces'], ['110000'])

    def test_bad_zip_structure_and_version(self):
        p = self.zip([('readme.txt', 'x'), ('Example/Example.toc', '## Version: 2.0\n')])
        code, out = self.run_cli('facts', p, '--addon', 'Example', '--version', '1.0')
        self.assertEqual(code, 1)
        self.assertGreaterEqual(len(out['errors']), 2)

    def test_backslash_warning_and_unsafe_path(self):
        p = self.zip([('Example\\Example.toc', '## Version: 1.0\n')])
        code, out = self.run_cli('facts', p, '--addon', 'Example', '--version', '1.0')
        self.assertEqual(code, 0, out)
        self.assertTrue(out['warnings'])
        p = self.zip([('Example/../escape', 'x')])
        self.assertEqual(self.run_cli('facts', p, '--addon', 'Example', '--version', '1.0')[0], 1)

    def test_publication_pending_archive_blocks_another_draft(self):
        evidence = {'snapshot':'abc:path', 'artifact_sha256':'a'*64, 'changelog':'candidate.md', 'upload_evidence':'receipt', 'publication_evidence':'public page'}
        self.record('one', 'Published', **evidence)
        self.record('two')
        code, out = self.run_cli('status', '--root', self.kit)
        self.assertEqual(code, 1)
        self.assertIn('Multiple active', ' '.join(out['errors']))

    def test_orphan_and_baseline_mismatch(self):
        (self.kit / 'release-prep').mkdir()
        (self.kit / 'release-prep' / 'notes.md').write_text('candidate')
        (self.kit / 'current').mkdir()
        (self.kit / 'current' / 'baseline.json').write_text('{"submission_id":"x","version":"1.0"}')
        code, out = self.run_cli('status', '--root', self.kit)
        self.assertEqual(code, 1)
        self.assertEqual(len(out['errors']), 2)

    def test_archived_and_read_only(self):
        self.record('one', 'Archived', snapshot='abc:path', artifact_sha256='a'*64, changelog='notes', upload_evidence='receipt', publication_evidence='public', promotion_evidence='event')
        (self.kit / 'current').mkdir()
        (self.kit / 'current' / 'baseline.json').write_text('{"submission_id":"one","version":"1.0"}')
        before = {str(p.relative_to(self.kit)): p.read_bytes() for p in self.kit.rglob('*') if p.is_file()}
        code, out = self.run_cli('status', '--root', self.kit)
        after = {str(p.relative_to(self.kit)): p.read_bytes() for p in self.kit.rglob('*') if p.is_file()}
        self.assertEqual(code, 0, out)
        self.assertEqual(before, after)


    def test_legacy_record_and_missing_baseline_are_reported(self):
        (self.kit / 'submissions' / 'old.md').write_text('Published')
        self.record('one', 'Archived', snapshot='abc:path', artifact_sha256='a'*64, changelog='notes', upload_evidence='receipt', publication_evidence='public', promotion_evidence='event')
        code, out = self.run_cli('status', '--root', self.kit)
        self.assertEqual(code, 1)
        self.assertIn('non-JSON', ' '.join(out['errors']))
        self.assertIn('baseline is missing', ' '.join(out['errors']))


    def test_explicit_toc_and_dist_are_separate_from_baseline(self):
        toc = self.base / 'repo.toc'
        toc.write_text('## Version: 2.0\n## Interface: 110000\n')
        archive = self.zip([('Example/Example.toc', '## Version: 1.0\n')])
        code, out = self.run_cli('status', '--root', self.kit, '--repo-toc', toc, '--dist', archive, '--addon', 'Example', '--version', '1.0')
        self.assertEqual(code, 0, out)
        self.assertEqual(out['repo_toc']['versions'], ['2.0'])
        self.assertEqual(out['dist_artifact']['tocs'][0]['versions'], ['1.0'])
        self.assertIsNone(out['current_published_baseline'])


    def snapshot_project(self):
        repo = self.base / 'repo'
        repo.mkdir()
        subprocess.run(['git', 'init', '-q', str(repo)], check=True)
        subprocess.run(['git', '-C', str(repo), 'config', 'user.email', 'test@example.invalid'], check=True)
        subprocess.run(['git', '-C', str(repo), 'config', 'user.name', 'Test'], check=True)
        root = repo / 'store-assets' / 'curseforge'
        (root / 'release-prep').mkdir(parents=True)
        (root / 'submissions').mkdir()
        (root / 'release-prep' / 'notes.md').write_text('approved')
        subprocess.run(['git', '-C', str(repo), 'add', 'store-assets/curseforge/release-prep'], check=True)
        subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'snapshot'], check=True)
        commit = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', 'HEAD'], text=True).strip()
        record = {'id': 'one', 'candidate_owner': 'one', 'snapshot': commit + ':store-assets/curseforge/release-prep'}
        (root / 'submissions' / 'one.json').write_text(json.dumps(record))
        return repo, root, record

    def test_snapshot_verify_detects_mutation_and_extra_files(self):
        repo, root, _ = self.snapshot_project()
        args = ('verify-snapshot', '--repo', repo, '--root', root, '--id', 'one')
        self.assertEqual(self.run_cli(*args)[0], 0)
        (root / 'release-prep' / 'extra').write_text('untracked')
        self.assertEqual(self.run_cli(*args)[0], 2)
        (root / 'release-prep' / 'extra').unlink()
        (root / 'release-prep' / 'notes.md').write_text('changed')
        self.assertEqual(self.run_cli(*args)[0], 2)

    def test_snapshot_verify_rejects_abbreviated_or_moving_ref(self):
        repo, root, record = self.snapshot_project()
        record['snapshot'] = 'HEAD:store-assets/curseforge/release-prep'
        (root / 'submissions' / 'one.json').write_text(json.dumps(record))
        self.assertEqual(self.run_cli('verify-snapshot', '--repo', repo, '--root', root, '--id', 'one')[0], 2)


    def test_promotion_and_interrupted_resume_preserve_candidate(self):
        repo, root, record = self.snapshot_project()
        record.update(state='Published', version='1.0', artifact_sha256='a'*64,
                      changelog='notes.md', intended_game_versions=['test'], release_type='release',
                      upload_evidence='receipt', publication_evidence='public page', events=[])
        record_path = root / 'submissions' / 'one.json'
        record_path.write_text(json.dumps(record))
        spec = importlib.util.spec_from_file_location('cf_fixture', self.cli)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        real_replace = module.os.replace
        def interrupt(src, dst):
            if Path(dst).resolve() == record_path.resolve(): raise OSError('simulated interruption')
            return real_replace(src, dst)
        with patch.object(module.os, 'replace', side_effect=interrupt):
            with self.assertRaises(OSError): module.promote(repo, root, 'one')
        self.assertTrue((root / 'current' / '.promotion.json').exists())
        self.assertEqual(json.loads(record_path.read_text())['state'], 'Published')
        self.assertEqual(self.run_cli('status', '--root', root)[0], 1)
        code, out = self.run_cli('promote', '--repo', repo, '--root', root, '--id', 'one')
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(record_path.read_text())['state'], 'Archived')
        self.assertEqual((root / 'current' / 'archives' / 'one' / 'notes.md').read_text(), 'approved')
        self.assertTrue((root / 'release-prep' / 'notes.md').exists())
        self.assertFalse((root / 'current' / '.promotion.json').exists())
        previous = record_path.read_bytes()
        self.assertEqual(self.run_cli('promote', '--repo', repo, '--root', root, '--id', 'one')[0], 0)
        self.assertEqual(record_path.read_bytes(), previous)

    def test_promotion_refuses_conflict_and_leaves_candidate(self):
        repo, root, record = self.snapshot_project()
        record.update(state='Published', version='1.0', artifact_sha256='a'*64,
                      changelog='notes.md', intended_game_versions=['test'], release_type='release',
                      upload_evidence='receipt', publication_evidence='public page', events=[])
        (root / 'submissions' / 'one.json').write_text(json.dumps(record))
        dest = root / 'current' / 'archives' / 'one'
        dest.mkdir(parents=True)
        (dest / 'user.txt').write_text('keep')
        code, _ = self.run_cli('promote', '--repo', repo, '--root', root, '--id', 'one')
        self.assertEqual(code, 2)
        self.assertEqual((dest / 'user.txt').read_text(), 'keep')
        self.assertTrue((root / 'release-prep' / 'notes.md').exists())


    def test_promotion_refuses_unpublished_and_modified_snapshot(self):
        repo, root, record = self.snapshot_project()
        record.update(state='Uploaded', version='1.0', artifact_sha256='a'*64,
                      changelog='notes.md', intended_game_versions=['test'], release_type='release',
                      upload_evidence='receipt', publication_evidence='pending', events=[])
        record_path = root / 'submissions' / 'one.json'
        record_path.write_text(json.dumps(record))
        args = ('promote', '--repo', repo, '--root', root, '--id', 'one')
        self.assertEqual(self.run_cli(*args)[0], 2)
        record.update(state='Published', publication_evidence='public')
        record_path.write_text(json.dumps(record))
        (root / 'release-prep' / 'notes.md').write_text('changed')
        self.assertEqual(self.run_cli(*args)[0], 2)
        self.assertFalse((root / 'current' / 'baseline.json').exists())
        self.assertEqual(json.loads(record_path.read_text())['state'], 'Published')

    def test_malformed_record_is_a_finding_not_a_crash(self):
        (self.kit / 'submissions' / 'broken.json').write_text(json.dumps({'id':'broken','state':[]}))
        code, out = self.run_cli('status', '--root', self.kit)
        self.assertEqual(code, 1)
        self.assertTrue(out['errors'])


    def test_recovery_refuses_changed_baseline_and_preserves_it(self):
        repo, root, record = self.snapshot_project()
        record.update(state='Published', version='1.0', artifact_sha256='a'*64,
                      changelog='notes.md', intended_game_versions=['test'], release_type='release',
                      upload_evidence='receipt', publication_evidence='public page', events=[])
        record_path = root / 'submissions' / 'one.json'
        record_path.write_text(json.dumps(record))
        spec = importlib.util.spec_from_file_location('cf_conflict', self.cli)
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        real_replace = module.os.replace
        def interrupt(src, dst):
            if Path(dst).name == 'baseline.json': raise OSError('simulated interruption')
            return real_replace(src, dst)
        with patch.object(module.os, 'replace', side_effect=interrupt):
            with self.assertRaises(OSError): module.promote(repo, root, 'one')
        baseline = root / 'current' / 'baseline.json'
        baseline.write_text('{"user": "changed"}')
        code, _ = self.run_cli('promote', '--repo', repo, '--root', root, '--id', 'one')
        self.assertEqual(code, 2)
        self.assertEqual(baseline.read_text(), '{"user": "changed"}')
        self.assertTrue((root / 'current' / '.promotion.json').exists())


    def archived_project(self):
        repo, root, record = self.snapshot_project()
        record.update(state='Published', version='1.0', artifact_sha256='a'*64,
                      changelog='notes.md', intended_game_versions=['test'], release_type='release',
                      upload_evidence='receipt', publication_evidence='public page', events=[])
        (root / 'submissions' / 'one.json').write_text(json.dumps(record))
        code, result = self.run_cli('promote', '--repo', repo, '--root', root, '--id', 'one')
        self.assertEqual(code, 0, result)
        return repo, root

    def test_cleanup_preview_then_confirm_moves_without_deleting(self):
        repo, root = self.archived_project()
        code, state = self.run_cli('status', '--root', root)
        self.assertEqual(code, 1)
        self.assertTrue(state['cleanup_pending'])
        args = ('cleanup', '--repo', repo, '--root', root, '--id', 'one')
        before = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*') if p.is_file()}
        code, preview = self.run_cli(*args)
        self.assertEqual(code, 0, preview)
        self.assertEqual(before, {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*') if p.is_file()})
        self.assertTrue((root / 'release-prep' / 'notes.md').exists())
        self.assertEqual(self.run_cli(*args, '--confirm', 'bad')[0], 2)
        code, result = self.run_cli(*args, '--confirm', preview['confirmation_token'])
        self.assertEqual(code, 0, result)
        self.assertFalse((root / 'release-prep').exists())
        self.assertEqual((root / 'retired-candidates' / 'one' / 'notes.md').read_text(), 'approved')
        self.assertEqual((root / 'current' / 'archives' / 'one' / 'notes.md').read_text(), 'approved')
        self.assertEqual(self.run_cli('status', '--root', root)[0], 0)

    def test_cleanup_stops_after_candidate_or_archive_changes(self):
        repo, root = self.archived_project()
        args = ('cleanup', '--repo', repo, '--root', root, '--id', 'one')
        _, preview = self.run_cli(*args)
        candidate = root / 'release-prep' / 'notes.md'
        candidate.write_text('changed')
        self.assertEqual(self.run_cli(*args, '--confirm', preview['confirmation_token'])[0], 2)
        candidate.write_text('approved')
        archive = root / 'current' / 'archives' / 'one' / 'notes.md'
        archive.write_text('changed')
        self.assertEqual(self.run_cli(*args, '--confirm', preview['confirmation_token'])[0], 2)
        self.assertTrue(candidate.exists())
        self.assertFalse((root / 'retired-candidates' / 'one').exists())

    def test_cleanup_refuses_extra_directories_and_other_active_update(self):
        repo, root = self.archived_project()
        args = ('cleanup', '--repo', repo, '--root', root, '--id', 'one')
        (root / 'release-prep' / 'extra').mkdir()
        self.assertEqual(self.run_cli(*args)[0], 2)
        (root / 'release-prep' / 'extra').rmdir()
        (root / 'submissions' / 'two.json').write_text(json.dumps({'id':'two','state':'Draft','version':'2','candidate_owner':'two'}))
        self.assertEqual(self.run_cli(*args)[0], 2)
        self.assertTrue((root / 'release-prep').exists())


    def test_cleanup_requires_new_confirmation_after_record_changes(self):
        repo, root = self.archived_project()
        args = ('cleanup', '--repo', repo, '--root', root, '--id', 'one')
        _, preview = self.run_cli(*args)
        record_path = root / 'submissions' / 'one.json'
        record = json.loads(record_path.read_text()); record['notes'] = 'new observation'
        record_path.write_text(json.dumps(record))
        code, _ = self.run_cli(*args, '--confirm', preview['confirmation_token'])
        self.assertEqual(code, 2)
        self.assertTrue((root / 'release-prep' / 'notes.md').exists())
        self.assertFalse((root / 'retired-candidates' / 'one').exists())

    def test_cleanup_refuses_existing_retained_destination(self):
        repo, root = self.archived_project()
        target = root / 'retired-candidates' / 'one'
        target.mkdir(parents=True)
        (target / 'user.txt').write_text('preserve')
        code, _ = self.run_cli('cleanup', '--repo', repo, '--root', root, '--id', 'one')
        self.assertEqual(code, 2)
        self.assertEqual((target / 'user.txt').read_text(), 'preserve')
        self.assertTrue((root / 'release-prep' / 'notes.md').exists())

    def test_missing_root_and_invalid_archive(self):
        self.assertEqual(self.run_cli('status', '--root', self.base / 'missing')[0], 2)
        p = self.base / 'bad.zip'; p.write_text('bad')
        self.assertEqual(self.run_cli('facts', p, '--addon', 'Example', '--version', '1.0')[0], 2)

if __name__ == '__main__': unittest.main()
