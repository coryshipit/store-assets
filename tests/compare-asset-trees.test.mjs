import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, mkdir, writeFile, readFile, rm, symlink } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

test('reports exact byte differences without modifying either tree', async () => {
  const root = await mkdtemp(path.join(tmpdir(), 'store-assets-compare-'));
  try {
    const a = path.join(root, 'a'), b = path.join(root, 'b');
    await mkdir(a); await mkdir(b);
    await writeFile(path.join(a, 'same'), 'same'); await writeFile(path.join(b, 'same'), 'same');
    await writeFile(path.join(a, 'changed'), 'before'); await writeFile(path.join(b, 'changed'), 'after');
    await writeFile(path.join(a, 'missing'), 'old'); await writeFile(path.join(b, 'added'), 'new');
    const script = path.resolve('starter-kit/scripts/compare-asset-trees.mjs');
    const run = (...args) => spawnSync(process.execPath, [script, ...args], { encoding: 'utf8' });
    const result = run(a, b);
    assert.equal(result.status, 1);
    assert.deepEqual(JSON.parse(result.stdout).changes.map(({path, status}) => [path, status]), [['added', 'added'], ['changed', 'changed'], ['missing', 'missing']]);
    assert.equal(run(a, a).status, 0);
    assert.equal(run(a, path.join(root, 'absent')).status, 2);
    assert.equal(await readFile(path.join(a, 'changed'), 'utf8'), 'before');
    await symlink(a, path.join(b, 'linked-directory'), 'junction');
    const linked = run(a, b);
    assert.equal(linked.status, 2);
    assert.match(linked.stderr, /Symbolic link or junction/);
  } finally { await rm(root, { recursive: true, force: true }); }
});
