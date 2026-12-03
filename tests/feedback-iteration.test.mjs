import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, mkdir, copyFile, writeFile, readFile, rm } from 'node:fs/promises';
import { spawnSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import path from 'node:path';

test('feedback work survives resumption and incomplete work cannot pass', async () => {
  const root = await mkdtemp(path.join(tmpdir(), 'feedback-helper-'));
  try {
    await mkdir(path.join(root, 'tools')); await mkdir(path.join(root, 'docs')); await mkdir(path.join(root, 'reference'));
    await copyFile('tools/feedback-iteration.mjs', path.join(root, 'tools/feedback-iteration.mjs'));
    await writeFile(path.join(root, 'reference/input.md'), 'Original feedback');
    assert.equal(spawnSync('git', ['init', '-q', '-b', 'iteration/example-feedback', root]).status, 0);
    const run = (...args) => spawnSync(process.execPath, [path.join(root, 'tools/feedback-iteration.mjs'), ...args], { cwd: root, encoding: 'utf8' });
    const state = 'docs/iterations/example.json';
    assert.equal(run('init', 'reference/input.md', 'iteration/example-feedback', state).status, 0);
    const original = await readFile(path.join(root, state), 'utf8');
    assert.equal(run('init', 'reference/input.md', 'iteration/example-feedback', state).status, 2);
    assert.equal(await readFile(path.join(root, state), 'utf8'), original);
    assert.equal(run('check', state).status, 1);
    assert.equal(JSON.parse(run('next', state).stdout).task.id, 'review-feedback');
    const data = JSON.parse(original); data.next_action = 'Resume selected work';
    data.items[0].status = 'done'; data.items[0].evidence = 'Reviewed feedback';
    for (const v of data.verification) { v.status = 'deferred'; v.evidence = 'Explicitly deferred for this fixture'; }
    await writeFile(path.join(root, state), JSON.stringify(data));
    assert.equal(JSON.parse(run('status', state).stdout).next_action, 'Resume selected work');
    assert.equal(run('check', state).status, 0);
    assert.equal(JSON.parse(run('next', state).stdout).task, null);
    data.items[0].evidence = '';
    await writeFile(path.join(root, state), JSON.stringify(data));
    assert.equal(run('check', state).status, 1);
    data.items[0].evidence = 'Reviewed'; data.items[0].depends_on = ['second'];
    data.items.push({ id: 'second', title: 'Second', acceptance: 'Reviewed', status: 'pending', depends_on: [data.items[0].id], paths: [], evidence: '' });
    await writeFile(path.join(root, state), JSON.stringify(data));
    assert.match(run('status', state).stdout, /Dependency cycle/);
    assert.equal(await readFile(path.join(root, 'reference/input.md'), 'utf8'), 'Original feedback');
  } finally { await rm(root, { recursive: true, force: true }); }
});

test('fictional feedback work progresses through two reviewed changes and resumes', async () => {
  const root = await mkdtemp(path.join(tmpdir(), 'feedback-flow-'));
  try {
    for (const dir of ['tools', 'docs', 'reference']) await mkdir(path.join(root, dir));
    await copyFile('tools/feedback-iteration.mjs', path.join(root, 'tools/feedback-iteration.mjs'));
    await writeFile(path.join(root, 'reference/input.md'), 'Benefit: notes work locally. Problem: the guide omits this and does not label search as planned.');
    await writeFile(path.join(root, 'guide.md'), '# Fictional guide\n');
    assert.equal(spawnSync('git', ['init', '-q', '-b', 'iteration/example-feedback', root]).status, 0);
    const run = (...args) => spawnSync(process.execPath, [path.join(root, 'tools/feedback-iteration.mjs'), ...args], { cwd: root, encoding: 'utf8' });
    const file = 'docs/iterations/example.json';
    assert.equal(run('init', 'reference/input.md', 'iteration/example-feedback', file).status, 0);
    const state = JSON.parse(await readFile(path.join(root, file), 'utf8'));
    state.items = [
      { id: 'local', title: 'Describe local notes', acceptance: 'Guide states the supplied benefit', status: 'pending', depends_on: [], paths: ['guide.md'], evidence: '' },
      { id: 'search', title: 'Clarify planned search', acceptance: 'Guide does not claim search is implemented', status: 'pending', depends_on: ['local'], paths: ['guide.md'], evidence: '' }
    ];
    const save = () => writeFile(path.join(root, file), JSON.stringify(state));
    await save();
    assert.equal(JSON.parse(run('next', file).stdout).task.id, 'local');
    await writeFile(path.join(root, 'guide.md'), '# Fictional guide\nNotes work locally.\n');
    state.items[0].status = 'done'; state.items[0].evidence = 'Guide inspected against fictional feedback'; state.next_action = 'Clarify planned search'; await save();
    assert.equal(JSON.parse(run('next', file).stdout).task.id, 'search', 'fresh invocation resumes from saved state');
    assert.equal(run('check', file).status, 1);
    await writeFile(path.join(root, 'guide.md'), '# Fictional guide\nNotes work locally.\nSearch is planned, not implemented.\n');
    state.items[1].status = 'done'; state.items[1].evidence = 'Guide inspected against fictional feedback';
    for (const v of state.verification) { v.status = 'not_applicable'; v.evidence = 'Fictional documentation exercise; no release or independent actor'; }
    state.next_action = 'Review completed exercise'; await save();
    assert.equal(run('check', file).status, 0);
    assert.match(await readFile(path.join(root, 'guide.md'), 'utf8'), /Search is planned, not implemented/);
  } finally { await rm(root, { recursive: true, force: true }); }
});
