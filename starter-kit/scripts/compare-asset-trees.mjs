#!/usr/bin/env node
// Read-only byte comparison of two explicitly selected directory trees.
import { createHash } from 'node:crypto';
import { createReadStream, promises as fs } from 'node:fs';
import path from 'node:path';

async function digest(file) {
  const hash = createHash('sha256');
  for await (const chunk of createReadStream(file)) hash.update(chunk);
  return hash.digest('hex');
}

async function inventory(root) {
  const base = path.resolve(root);
  const stat = await fs.lstat(base);
  if (!stat.isDirectory() || stat.isSymbolicLink()) throw new Error(`Not a real directory: ${base}`);
  const files = new Map();
  async function visit(dir, relative = '') {
    for (const entry of await fs.readdir(dir, { withFileTypes: true })) {
      const rel = relative ? `${relative}/${entry.name}` : entry.name;
      const full = path.join(dir, entry.name);
      if (entry.isSymbolicLink()) throw new Error(`Symbolic link or junction is outside comparison scope: ${full}`);
      if (entry.isDirectory()) await visit(full, rel);
      else if (entry.isFile()) files.set(rel, await digest(full));
      else throw new Error(`Unsupported filesystem entry: ${full}`);
    }
  }
  await visit(base);
  return files;
}

try {
  if (process.argv.length !== 4) throw new Error('Usage: node compare-asset-trees.mjs <baseline-directory> <comparison-directory>');
  const [before, after] = await Promise.all([inventory(process.argv[2]), inventory(process.argv[3])]);
  const paths = [...new Set([...before.keys(), ...after.keys()])].sort();
  const changes = paths.flatMap(p => !before.has(p) ? [{ path: p, status: 'added', sha256: after.get(p) }]
    : !after.has(p) ? [{ path: p, status: 'missing', sha256: before.get(p) }]
      : before.get(p) !== after.get(p) ? [{ path: p, status: 'changed', baseline_sha256: before.get(p), comparison_sha256: after.get(p) }] : []);
  console.log(JSON.stringify({ baseline: path.resolve(process.argv[2]), comparison: path.resolve(process.argv[3]), baseline_files: before.size, comparison_files: after.size, changes }, null, 2));
  process.exitCode = changes.length ? 1 : 0;
} catch (error) {
  console.error(`Comparison incomplete: ${error.message}`);
  process.exitCode = 2;
}
