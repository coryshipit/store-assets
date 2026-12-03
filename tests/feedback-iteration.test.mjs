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
    data.scenarios = [{ name: 'Review only', items: ['review-feedback'], result: 'not_applicable', evidence: 'No behavior changed' }];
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
    state.scenarios = [
      { name: 'Local notes documentation', items: ['local'], result: 'not_applicable', evidence: 'Documentation-only fixture' },
      { name: 'Search documentation', items: ['search'], result: 'not_applicable', evidence: 'Documentation-only fixture' }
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

test('scenario coverage is explicit and partial results stay visible', async () => {
  const root = await mkdtemp(path.join(tmpdir(), 'feedback-scenarios-'));
  try {
    for (const dir of ['tools', 'docs', 'reference']) await mkdir(path.join(root, dir));
    await copyFile('tools/feedback-iteration.mjs', path.join(root, 'tools/feedback-iteration.mjs'));
    await writeFile(path.join(root, 'reference/input.md'), 'Fictional feedback');
    assert.equal(spawnSync('git', ['init', '-q', '-b', 'iteration/example-feedback', root]).status, 0);
    const run = (...args) => spawnSync(process.execPath, [path.join(root, 'tools/feedback-iteration.mjs'), ...args], { cwd: root, encoding: 'utf8' });
    const file = 'docs/iterations/example.json';
    assert.equal(run('init', 'reference/input.md', 'iteration/example-feedback', file).status, 0);
    const state = JSON.parse(await readFile(path.join(root, file), 'utf8'));
    state.items[0].status = 'done'; state.items[0].evidence = 'Reviewed';
    for (const v of state.verification) { v.status = 'deferred'; v.evidence = 'Release is separate'; }
    const save = () => writeFile(path.join(root, file), JSON.stringify(state));
    state.scenarios = []; await save();
    assert.equal(run('check', file).status, 1, 'missing scenario assessment blocks completion');
    state.scenarios = [
      { name: 'Promotion', items: ['review-feedback'], result: 'passed', evidence: 'One fixture reviewed' },
      { name: 'Shared promotion', items: ['review-feedback'], result: 'not_run', evidence: 'Not executed' }
    ];
    await save();
    assert.equal(run('check', file).status, 1, 'one passing scenario does not hide another unrun scenario');
    state.scenarios[1].deferral = 'Separate shared variant deferred for this iteration'; await save();
    const complete = run('check', file);
    assert.equal(complete.status, 0);
    assert.equal(JSON.parse(complete.stdout).deferred_scenarios[0].name, 'Shared promotion');
    assert.equal(run('release-check', file).status, 1, 'iteration deferral does not imply release acceptance');
    state.verification.find(v => v.name === 'Implementation and conformance').status = 'passed';
    state.scenarios[1].release_acceptance = 'Maintainer accepted this specific unrun variant on 2026-12-03'; await save();
    assert.equal(run('release-check', file).status, 0, 'explicit acceptance permits pre-tag review');
    state.verification.find(v => v.name === 'Release verification').status = 'failed'; await save();
    assert.equal(run('release-check', file).status, 1, 'a failed release check cannot be treated as a pending asset');
    state.verification.find(v => v.name === 'Release verification').status = 'pending'; await save();
    assert.equal(run('release-check', file).status, 0, 'a pre-tag asset check may remain pending');
    assert.equal(spawnSync('git', ['switch', '-q', '-c', 'main'], { cwd: root }).status, 0);
    assert.equal(run('release-check', file).status, 0, 'pre-tag review works after merge to main');
    assert.equal(run('check', file).status, 1, 'iteration check still enforces its branch');
    state.scenarios[1].result = 'failed'; await save();
    assert.equal(run('release-check', file).status, 1, 'a failure cannot be deferred as not run');
    state.scenarios[1] = { name: 'Shared promotion', items: ['missing'], result: 'passed', evidence: 'Fixture reviewed' }; await save();
    assert.equal(run('release-check', file).status, 1, 'scenario must map to actual work');
  } finally { await rm(root, { recursive: true, force: true }); }
});
