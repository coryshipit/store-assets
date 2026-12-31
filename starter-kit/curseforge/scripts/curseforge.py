#!/usr/bin/env python3
"""CurseForge WoW file facts, status and journaled promotion; Python 3.9+."""
import argparse
import hashlib
import json
import re
import os
import shutil
import tempfile
from datetime import datetime, timezone
import subprocess
import sys
import zipfile
from pathlib import Path, PurePosixPath

STATES = {'Draft', 'Ready for upload', 'Uploaded', 'Processing', 'Published', 'Archived', 'Rejected', 'Cancelled'}
ACTIVE = STATES - {'Archived', 'Rejected', 'Cancelled'}


def facts(path, addon, version):
    result = {'path': str(path), 'size_bytes': path.stat().st_size, 'sha256': None,
              'entry_count': 0, 'top_level_dirs': [], 'path_separator': [], 'tocs': [],
              'has_matching_toc': False, 'errors': [], 'warnings': []}
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    result['sha256'] = h.hexdigest()
    if path.suffix.lower() != '.zip':
        result['errors'].append('File must have a .zip extension.')
    with zipfile.ZipFile(path) as z:
        entries = z.infolist()
        result['entry_count'] = len(entries)
        roots, separators, seen = set(), set(), set()
        for entry in entries:
            raw = entry.filename
            if '\\' in raw: separators.add('backslash')
            if '/' in raw: separators.add('slash')
            name = raw.replace('\\', '/')
            parts = name.rstrip('/').split('/')
            if not name or name.startswith('/') or any(p in ('', '.', '..') for p in parts) or re.match(r'^[A-Za-z]:', name):
                result['errors'].append('Unsafe or ambiguous archive path: ' + raw)
                continue
            if name in seen: result['errors'].append('Duplicate archive path: ' + name)
            seen.add(name)
            is_dir = entry.is_dir() or name.endswith('/')
            if len(parts) == 1 and not is_dir:
                result['errors'].append('Root-level file: ' + name)
            else:
                roots.add(parts[0])
            if len(parts) == 2 and parts[1].lower().endswith('.toc') and not is_dir:
                if entry.file_size > 1024 * 1024:
                    result['errors'].append('TOC exceeds inspection limit: ' + name)
                    continue
                try:
                    content = z.read(entry).decode('utf-8-sig')
                except (UnicodeError, RuntimeError, NotImplementedError, zipfile.BadZipFile) as e:
                    result['errors'].append('Cannot read TOC ' + name + ': ' + str(e))
                    continue
                fields = {}
                for line in content.splitlines():
                    m = re.match(r'^\s*##\s*(Version|Interface)\s*:\s*(.*?)\s*$', line, re.I)
                    if m: fields.setdefault(m.group(1).lower(), []).append(m.group(2))
                result['tocs'].append({'path': name, 'versions': fields.get('version', []), 'interfaces': fields.get('interface', [])})
        result['top_level_dirs'] = sorted(roots)
        result['path_separator'] = sorted(separators)
        if 'backslash' in separators: result['warnings'].append('Backslash paths require manual review; platform acceptance is not established.')
        if roots != {addon}: result['errors'].append('This profile requires exactly one root folder named ' + addon + '.')
        matching = [t for t in result['tocs'] if t['path'] == addon + '/' + addon + '.toc']
        result['has_matching_toc'] = len(matching) == 1
        if not result['has_matching_toc']: result['errors'].append('Expected exactly one case-sensitive matching TOC.')
        elif matching[0]['versions'] != [version]: result['errors'].append('Matching TOC Version must appear once and equal the target version.')
    return result


def present(value):
    return isinstance(value, str) and bool(value.strip()) and value.strip().lower() not in ('unknown', 'pending')


def status(root):
    errors, warnings, records = [], [], []
    if not root.is_dir():
        raise ValueError('CurseForge root is not an existing directory: ' + str(root))
    if (root / 'current' / '.promotion.json').exists():
        errors.append('Interrupted promotion requires resuming or manual review.')
    submissions = root / 'submissions'
    if submissions.is_dir():
        legacy = sorted(p.name for p in submissions.iterdir() if p.is_file() and p.suffix.lower() != '.json' and not p.name.startswith('.'))
        if legacy: errors.append('Uninspected non-JSON submission records require manual review: ' + ', '.join(legacy))
    for path in sorted(submissions.glob('*.json')) if submissions.is_dir() else []:
        try:
            rec = json.loads(path.read_text(encoding='utf-8'))
            if not isinstance(rec, dict): raise ValueError('record must be an object')
        except (OSError, ValueError) as e:
            errors.append(f'{path.name}: cannot read record: {e}')
            continue
        state = rec.get('state')
        if not isinstance(state, str): state = ''
        if state not in STATES: errors.append(f'{path.name}: invalid state')
        if not present(rec.get('id')) or path.stem != rec.get('id'):
            errors.append(f'{path.name}: id must match filename')
        if not present(rec.get('version')): errors.append(f'{path.name}: version missing')
        if state in ACTIVE and not present(rec.get('candidate_owner')):
            errors.append(f'{path.name}: candidate_owner missing; inspect candidate ownership')
        if state in {'Ready for upload', 'Uploaded', 'Processing', 'Published', 'Archived'}:
            for key in ('snapshot', 'artifact_sha256', 'changelog'):
                if not present(rec.get(key)): errors.append(f'{path.name}: {key} missing')
            if not isinstance(rec.get('intended_game_versions'), list) or not rec['intended_game_versions'] or not all(present(v) for v in rec['intended_game_versions']):
                errors.append(f'{path.name}: intended_game_versions missing')
            if not present(rec.get('release_type')): errors.append(f'{path.name}: release_type missing')
            if not re.fullmatch(r'[0-9a-fA-F]{64}', str(rec.get('artifact_sha256', ''))): errors.append(f'{path.name}: invalid artifact_sha256')
        if state in {'Uploaded', 'Processing', 'Published', 'Archived'} and not present(rec.get('upload_evidence')):
            errors.append(f'{path.name}: upload_evidence missing')
        if state in {'Published', 'Archived'} and not present(rec.get('publication_evidence')):
            errors.append(f'{path.name}: publication_evidence missing')
        if state == 'Archived' and not present(rec.get('promotion_evidence')):
            errors.append(f'{path.name}: promotion_evidence missing')
        records.append({'file': str(path), 'id': rec.get('id'), 'version': rec.get('version'), 'state': state, 'candidate_owner': rec.get('candidate_owner')})
    active = [r for r in records if r['state'] in ACTIVE]
    if len(active) > 1: errors.append('Multiple active updates, including any Published update awaiting archive.')
    candidate = root / 'release-prep'
    if candidate.is_dir() and any(candidate.iterdir()):
        if not active:
            errors.append('Candidate exists without an active record; resolve ownership before creating a Draft.')
        elif len(active) == 1 and active[0]['candidate_owner'] != active[0]['id']:
            errors.append('Candidate owner must match the active record id; resolve ownership manually.')
    baseline = None
    current = root / 'current' / 'baseline.json'
    if current.exists():
        try:
            baseline = json.loads(current.read_text(encoding='utf-8'))
            if not isinstance(baseline, dict) or not present(baseline.get('submission_id')) or not present(baseline.get('version')):
                errors.append('current/baseline.json requires submission_id and version.')
            elif not any(r['id'] == baseline['submission_id'] and r['version'] == baseline['version'] and r['state'] == 'Archived' for r in records):
                errors.append('Current baseline does not match an Archived record.')
        except (OSError, ValueError) as e: errors.append('Cannot read current baseline: ' + str(e))
    else:
        if any(r['state'] == 'Archived' for r in records):
            errors.append('Archived submission exists but current baseline is missing.')
        else:
            warnings.append('No archived baseline recorded; prior external baseline may require manual evidence.')
    cleanup_pending = bool(candidate.is_dir() and any(candidate.iterdir()) and not active and isinstance(baseline, dict) and any(r['id'] == baseline.get('submission_id') and r['state'] == 'Archived' for r in records))
    return {'current_published_baseline': baseline, 'active_submissions': active, 'records': records,
            'cleanup_pending': cleanup_pending,
            'cleanup_next_action': 'Preview the archived candidate cleanup and ask for confirmation before another Draft.' if cleanup_pending else None,
            'errors': errors, 'warnings': warnings,
            'next_allowed': 'resolve findings before another Draft' if errors else ('continue or archive active update' if active else 'a new Draft may be prepared after ownership review')}



def verify_snapshot(repo, root, snapshot):
    """Compare every candidate byte with one explicit commit tree; never checkout."""
    match = re.fullmatch(r'([0-9a-f]{40}|[0-9a-f]{64}):(.+)', snapshot) if isinstance(snapshot, str) else None
    if not match:
        raise ValueError('snapshot must be a full lowercase Git object ID followed by : and repository-relative candidate path')
    commit, relative = match.groups()
    path = PurePosixPath(relative)
    if path.is_absolute() or any(part in ('', '.', '..') for part in relative.split('/')) or '\\' in relative:
        raise ValueError('snapshot path must be a safe repository-relative path')
    repo = repo.resolve(strict=True)
    candidate = root.resolve(strict=True) / 'release-prep'
    if (repo / relative).resolve(strict=True) != candidate.resolve(strict=True):
        raise ValueError('snapshot path must identify this adapter release-prep directory')
    if candidate.is_symlink() or not candidate.is_dir():
        raise ValueError('candidate must be an ordinary directory')
    env = dict(os.environ)
    for key in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_OBJECT_DIRECTORY', 'GIT_ALTERNATE_OBJECT_DIRECTORIES', 'GIT_COMMON_DIR'):
        env.pop(key, None)
    env.update({'GIT_OPTIONAL_LOCKS': '0', 'GIT_NO_LAZY_FETCH': '1', 'GIT_TERMINAL_PROMPT': '0', 'GIT_NO_REPLACE_OBJECTS': '1'})
    def git(*args):
        result = subprocess.run(['git', '--no-optional-locks', '--literal-pathspecs', '-C', str(repo), '-c', 'core.fsmonitor=false', '-c', 'protocol.allow=never', *args], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if result.returncode:
            raise ValueError('Git snapshot unavailable: ' + result.stderr.decode('utf-8', 'replace').strip())
        return result.stdout
    resolved = git('rev-parse', '--verify', commit + '^{commit}').decode().strip()
    if resolved != commit:
        raise ValueError('snapshot must name the complete commit object ID')
    rows = git('ls-tree', '-rz', '--full-tree', commit, '--', relative + '/')
    frozen = {}
    for row in rows.split(b'\0'):
        if not row: continue
        meta, name = row.split(b'\t', 1)
        mode, kind, obj = meta.split(b' ')
        if mode not in (b'100644', b'100755') or kind != b'blob':
            raise ValueError('snapshot contains unsupported non-regular file')
        name = name.decode('utf-8')
        prefix = relative + '/'
        if not name.startswith(prefix): raise ValueError('unexpected snapshot path')
        frozen[name[len(prefix):]] = obj.decode('ascii')
    if not frozen: raise ValueError('snapshot contains no candidate files')
    actual = {}
    for base, dirs, files in os.walk(candidate, followlinks=False):
        base = Path(base)
        for name in dirs:
            if (base / name).is_symlink(): raise ValueError('candidate contains a symlink')
        for name in files:
            file = base / name
            if file.is_symlink() or not file.is_file(): raise ValueError('candidate contains a non-regular file')
            actual[file.relative_to(candidate).as_posix()] = file
    if set(actual) != set(frozen):
        raise ValueError('candidate file inventory differs from frozen snapshot')
    for name, obj in frozen.items():
        if actual[name].read_bytes() != git('cat-file', 'blob', obj):
            raise ValueError('candidate differs from frozen snapshot: ' + name)
    return {'commit': commit, 'path': relative, 'files': sorted(frozen)}



def promote(repo, root, ident):
    """Resume a journaled promotion. Candidate cleanup is intentionally manual."""
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', ident): raise ValueError('invalid submission id')
    if root.is_symlink(): raise ValueError('adapter root must not be a symlink')
    root = root.resolve(strict=True)
    if (root / 'submissions').is_symlink(): raise ValueError('submissions must not be a symlink')
    current = root / 'current'
    if current.is_symlink(): raise ValueError('current must not be a symlink')
    current.mkdir(exist_ok=True)
    archives = current / 'archives'
    if archives.is_symlink(): raise ValueError('archives must not be a symlink')
    archives.mkdir(exist_ok=True)
    journal = current / '.promotion.json'
    lock = current / '.promotion.lock'
    if journal.is_symlink() or lock.is_symlink(): raise ValueError('promotion metadata must not be symlinks')
    try:
        fd = os.open(str(lock), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise ValueError('promotion lock exists; verify no promotion is running before removing it')
    os.close(fd)
    def digest(data): return hashlib.sha256(data).hexdigest()
    def atomic(path, data):
        if path.is_symlink(): raise ValueError('refusing symlink destination: ' + str(path))
        fd, name = tempfile.mkstemp(prefix='.promotion-', dir=str(path.parent))
        try:
            with os.fdopen(fd, 'wb') as f:
                f.write(data); f.flush(); os.fsync(f.fileno())
            os.replace(name, path)
        finally:
            if os.path.exists(name): os.unlink(name)
    def encoded(obj): return (json.dumps(obj, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    def load_bytes(path):
        if path.is_symlink(): raise ValueError('refusing symlink: ' + str(path))
        return path.read_bytes() if path.exists() else b''
    try:
        record_path = root / 'submissions' / (ident + '.json')
        original = load_bytes(record_path)
        if not original: raise ValueError('submission record missing')
        baseline_path = current / 'baseline.json'
        if journal.exists():
            j = json.loads(journal.read_text(encoding='utf-8'))
            if j.get('id') != ident: raise ValueError('another promotion journal requires recovery')
            after = j.get('record_after', {})
            baseline = j.get('baseline_after', {})
            if not isinstance(after, dict) or not isinstance(baseline, dict) or after.get('id') != ident or after.get('candidate_owner') != ident or after.get('state') != 'Archived' or baseline.get('submission_id') != ident or baseline.get('version') != after.get('version') or baseline.get('snapshot') != after.get('snapshot') or baseline.get('archive') != 'archives/' + ident:
                raise ValueError('invalid promotion journal; inspect manually')
        else:
            record = json.loads(original)
            if record.get('state') == 'Archived':
                baseline = json.loads(load_bytes(baseline_path) or b'{}')
                target = archives / ident
                snapshot = verify_snapshot(repo, root, record.get('snapshot'))
                if record.get('id') != ident or record.get('candidate_owner') != ident or baseline.get('submission_id') != ident or baseline.get('version') != record.get('version') or baseline.get('snapshot') != record.get('snapshot') or baseline.get('archive') != 'archives/' + ident or target.is_symlink() or not target.is_dir():
                    raise ValueError('archived record, baseline and archive do not match')
                paths = list(target.rglob('*'))
                files = sorted(p.relative_to(target).as_posix() for p in paths if p.is_file() and not p.is_symlink())
                if any(p.is_symlink() or not (p.is_file() or p.is_dir()) for p in paths) or files != snapshot['files']:
                    raise ValueError('archived inventory differs from snapshot')
                for name in files:
                    if (target / name).read_bytes() != (root / 'release-prep' / name).read_bytes():
                        raise ValueError('archive differs from snapshot')
                return {'submission_id': ident, 'archive': str(target), 'state': 'Archived', 'candidate_retained': True, 'next_action': 'Already archived; preview candidate cleanup and ask the user for confirmation before another Draft.', 'errors': []}
            report = status(root)
            if report['errors']: raise ValueError('resolve status findings before promotion: ' + '; '.join(report['errors']))
            if record.get('id') != ident or record.get('state') != 'Published' or record.get('candidate_owner') != ident:
                raise ValueError('promotion requires the identified Published record and owner')
            verify_snapshot(repo, root, record.get('snapshot'))
            target = archives / ident
            if target.exists() or target.is_symlink(): raise ValueError('archive destination already exists')
            old_baseline = load_bytes(baseline_path)
            when = datetime.now(timezone.utc).isoformat()
            archived = dict(record)
            archived['state'] = 'Archived'
            archived['promotion_evidence'] = 'Local archive current/archives/' + ident + ' at ' + when
            events = archived.setdefault('events', [])
            if not isinstance(events, list): raise ValueError('events must be an array')
            events.append({'event': 'promoted', 'recorded_at': when, 'source': 'local archive operation'})
            baseline = {'submission_id': ident, 'version': record['version'], 'snapshot': record['snapshot'],
                        'archive': 'archives/' + ident, 'publication_evidence': record['publication_evidence'], 'promoted_at': when}
            j = {'id': ident, 'record_before_sha256': digest(original), 'baseline_before_sha256': digest(old_baseline),
                 'record_after': archived, 'baseline_after': baseline}
            atomic(journal, encoded(j))
        desired_record, desired_baseline = encoded(j['record_after']), encoded(j['baseline_after'])
        if digest(original) not in (j['record_before_sha256'], digest(desired_record)):
            raise ValueError('submission record changed since promotion started')
        existing_baseline = load_bytes(baseline_path)
        if digest(existing_baseline) not in (j['baseline_before_sha256'], digest(desired_baseline)):
            raise ValueError('current baseline changed since promotion started')
        snapshot = verify_snapshot(repo, root, j['record_after'].get('snapshot'))
        target = archives / ident
        if target.is_symlink(): raise ValueError('archive destination is a symlink')
        if not target.exists():
            staging = Path(tempfile.mkdtemp(prefix='.promotion-archive-', dir=str(archives)))
            try:
                for name in snapshot['files']:
                    source = root / 'release-prep' / name
                    dest = staging / name
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, dest, follow_symlinks=False)
                verify_snapshot(repo, root, j['record_after']['snapshot'])
                for name in snapshot['files']:
                    if (staging / name).read_bytes() != (root / 'release-prep' / name).read_bytes():
                        raise ValueError('candidate changed during archive copy')
                os.rename(staging, target)
            finally:
                if staging.exists(): shutil.rmtree(staging)
        else:
            paths = list(target.rglob('*'))
            files = sorted(p.relative_to(target).as_posix() for p in paths if p.is_file() and not p.is_symlink())
            if any(p.is_symlink() or not (p.is_file() or p.is_dir()) for p in paths) or files != snapshot['files']:
                raise ValueError('existing archive inventory conflicts with snapshot')
            for name in files:
                if (target / name).read_bytes() != (root / 'release-prep' / name).read_bytes():
                    raise ValueError('existing archive differs from snapshot')
        if digest(existing_baseline) != digest(desired_baseline): atomic(baseline_path, desired_baseline)
        if digest(original) != digest(desired_record): atomic(record_path, desired_record)
        journal.unlink()
        return {'submission_id': ident, 'archive': str(target), 'state': 'Archived',
                'candidate_retained': True, 'next_action': 'Preview candidate cleanup and ask the user for confirmation before another Draft.', 'errors': []}
    finally:
        lock.unlink(missing_ok=True)



def cleanup_preview(repo, root, ident):
    """Check exact candidate and archive before requesting explicit cleanup approval."""
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', ident): raise ValueError('invalid submission id')
    if root.is_symlink(): raise ValueError('adapter root must not be a symlink')
    root = root.resolve(strict=True)
    for name in ('submissions', 'current', 'current/archives', 'retired-candidates'):
        if (root / name).is_symlink(): raise ValueError('symlink not allowed: ' + name)
    if (root / 'current' / '.promotion.json').exists() or (root / 'current' / '.promotion.lock').exists():
        raise ValueError('promotion must be completed before cleanup')
    report = status(root)
    expected = 'Candidate exists without an active record; resolve ownership before creating a Draft.'
    if report['active_submissions'] or any(e != expected for e in report['errors']):
        raise ValueError('resolve other status findings before cleanup: ' + '; '.join(report['errors']))
    baseline_path = root / 'current' / 'baseline.json'
    record_path = root / 'submissions' / (ident + '.json')
    if baseline_path.is_symlink() or record_path.is_symlink(): raise ValueError('record and baseline must not be symlinks')
    baseline_bytes, record_bytes = baseline_path.read_bytes(), record_path.read_bytes()
    baseline, record = json.loads(baseline_bytes), json.loads(record_bytes)
    if not isinstance(baseline, dict) or not isinstance(record, dict) or record.get('id') != ident or record.get('state') != 'Archived' or record.get('candidate_owner') != ident or baseline.get('submission_id') != ident or baseline.get('version') != record.get('version') or baseline.get('snapshot') != record.get('snapshot') or baseline.get('archive') != 'archives/' + ident:
        raise ValueError('archived record and baseline do not match the requested candidate')
    snapshot = verify_snapshot(repo, root, record.get('snapshot'))
    candidate, archive = root / 'release-prep', root / 'current' / 'archives' / ident
    if archive.is_symlink() or not archive.is_dir(): raise ValueError('archive missing or is a symlink')
    entries = list(archive.rglob('*'))
    files = sorted(p.relative_to(archive).as_posix() for p in entries if p.is_file() and not p.is_symlink())
    if any(p.is_symlink() or not (p.is_file() or p.is_dir()) for p in entries) or files != snapshot['files']:
        raise ValueError('archive inventory differs from snapshot')
    for name in files:
        if (archive / name).read_bytes() != (candidate / name).read_bytes():
            raise ValueError('archive differs from candidate: ' + name)
    expected_dirs = set()
    for name in files:
        parent = PurePosixPath(name).parent
        while str(parent) != '.':
            expected_dirs.add(parent.as_posix()); parent = parent.parent
    actual_dirs = {p.relative_to(candidate).as_posix() for p in candidate.rglob('*') if p.is_dir() and not p.is_symlink()}
    if actual_dirs != expected_dirs: raise ValueError('candidate has extra or unexpected directories')
    retired = root / 'retired-candidates' / ident
    if retired.exists() or retired.is_symlink(): raise ValueError('retired candidate destination already exists')
    evidence = {'submission_id': ident, 'version': record['version'], 'candidate': str(candidate),
                'archive': str(archive), 'retained_candidate_destination': str(retired),
                'snapshot': record['snapshot'], 'files': files,
                'baseline_sha256': hashlib.sha256(baseline_bytes).hexdigest(),
                'record_sha256': hashlib.sha256(record_bytes).hexdigest()}
    token = hashlib.sha256(json.dumps(evidence, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()
    return {**evidence, 'confirmation_token': token, 'action': 'Move the candidate to the retained destination; do not delete it.', 'errors': []}


def cleanup(repo, root, ident, token):
    preview = cleanup_preview(repo, root, ident)
    if not re.fullmatch(r'[a-f0-9]{64}', token or '') or token != preview['confirmation_token']:
        raise ValueError('confirmation token does not match the current preview; request a new confirmation')
    destination = Path(preview['retained_candidate_destination'])
    destination.parent.mkdir(exist_ok=True)
    if destination.parent.is_symlink() or destination.exists() or destination.is_symlink():
        raise ValueError('retired candidate destination is unsafe or already exists')
    # Revalidate immediately before the atomic same-filesystem rename.
    if cleanup_preview(repo, root, ident)['confirmation_token'] != token:
        raise ValueError('candidate or archive changed after confirmation')
    os.rename(preview['candidate'], destination)
    return {'submission_id': ident, 'moved_to': str(destination), 'archive': preview['archive'],
            'next_action': 'Run status before starting the next Draft.', 'errors': []}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    f = sub.add_parser('facts', help='inspect ZIP; never extracts or writes')
    f.add_argument('zip', type=Path); f.add_argument('--addon', required=True); f.add_argument('--version', required=True)
    s = sub.add_parser('status', help='read JSON records and current baseline')
    s.add_argument('--root', required=True, type=Path)
    s.add_argument('--repo-toc', type=Path, help='explicit repository TOC to inspect')
    s.add_argument('--dist', type=Path, help='explicit ZIP to inspect')
    s.add_argument('--addon', help='addon folder name required with --dist')
    s.add_argument('--version', help='target version required with --dist')
    v = sub.add_parser('verify-snapshot', help='compare a candidate to its explicit Git snapshot')
    v.add_argument('--root', required=True, type=Path)
    v.add_argument('--repo', required=True, type=Path)
    v.add_argument('--id', required=True)
    p = sub.add_parser('promote', help='journaled archive of a Published update; retains candidate')
    p.add_argument('--root', required=True, type=Path)
    p.add_argument('--repo', required=True, type=Path)
    p.add_argument('--id', required=True)
    c = sub.add_parser('cleanup', help='preview or confirm a safe archived candidate move')
    c.add_argument('--root', required=True, type=Path)
    c.add_argument('--repo', required=True, type=Path)
    c.add_argument('--id', required=True)
    c.add_argument('--confirm', help='token from the preview after explicit user approval')
    args = parser.parse_args()
    try:
        if args.command == 'facts':
            result = facts(args.zip, args.addon, args.version)
        elif args.command == 'cleanup':
            result = cleanup(args.repo, args.root, args.id, args.confirm) if args.confirm else cleanup_preview(args.repo, args.root, args.id)
        elif args.command == 'promote':
            result = promote(args.repo, args.root, args.id)
        elif args.command == 'verify-snapshot':
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', args.id): raise ValueError('invalid submission id')
            record = json.loads((args.root / 'submissions' / (args.id + '.json')).read_text(encoding='utf-8'))
            if record.get('id') != args.id or record.get('candidate_owner') != args.id:
                raise ValueError('record and candidate ownership must match the requested id')
            result = {'snapshot': verify_snapshot(args.repo, args.root, record.get('snapshot')), 'errors': []}
        else:
            result = status(args.root)
            if args.repo_toc:
                text = args.repo_toc.read_text(encoding='utf-8-sig')
                versions = re.findall(r'^\s*##\s*Version\s*:\s*(.*?)\s*$', text, flags=re.I | re.M)
                interfaces = re.findall(r'^\s*##\s*Interface\s*:\s*(.*?)\s*$', text, flags=re.I | re.M)
                result['repo_toc'] = {'path': str(args.repo_toc), 'versions': versions, 'interfaces': interfaces}
                if len(versions) != 1: result['warnings'].append('Repository TOC does not contain exactly one Version.')
            if args.dist:
                if not args.addon or not args.version:
                    raise ValueError('--dist requires --addon and --version')
                result['dist_artifact'] = facts(args.dist, args.addon, args.version)
                result['errors'].extend('dist: ' + issue for issue in result['dist_artifact']['errors'])
                result['warnings'].extend('dist: ' + issue for issue in result['dist_artifact']['warnings'])
            if result['errors']: result['next_allowed'] = 'resolve findings before another Draft'
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if result['errors'] else 0
    except (OSError, zipfile.BadZipFile, ValueError) as e:
        print(json.dumps({'error': str(e)}, ensure_ascii=False), file=sys.stderr)
        return 2

if __name__ == '__main__':
    sys.exit(main())
