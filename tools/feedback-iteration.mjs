#!/usr/bin/env node
// Repository development aid. It never edits feedback, Git history, or project files.
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

const root = path.resolve(import.meta.dirname, '..');
const statuses = new Set(['pending', 'in_progress', 'done', 'deferred', 'blocked']);
const checks = new Set(['pending', 'passed', 'failed', 'deferred', 'not_applicable']);
const scenarioResults = new Set(['pending', 'passed', 'failed', 'inconclusive', 'not_run', 'not_applicable']);
const text = v => typeof v === 'string' && v.trim().length > 0;
function fail(message) { throw new Error(message); }
function inside(file) {
  const resolved = path.resolve(root, file), rel = path.relative(root, resolved);
  if (!rel || rel === '..' || rel.startsWith('..' + path.sep) || path.isAbsolute(rel)) fail('Path must be a file inside the repository.');
  return resolved;
}
function git(args) {
  const result = spawnSync('git', args, { cwd: root, encoding: 'utf8' });
  if (result.status !== 0) fail(`Git unavailable: ${result.stderr.trim()}`);
  return result.stdout.trim();
}
function validate(s) {
  const errors = [];
  if (s.schema_version !== 1 || !text(s.feedback) || !text(s.branch) || !text(s.next_action)) errors.push('schema_version, feedback, branch and next_action are required.');
  if (!Array.isArray(s.items) || !s.items.length) errors.push('Add at least one reviewed work item.');
  const ids = new Set();
  for (const item of Array.isArray(s.items) ? s.items : []) {
    if (!text(item.id) || ids.has(item.id)) errors.push('Item IDs must be nonempty and unique.');
    ids.add(item.id);
    if (!text(item.title) || !text(item.acceptance) || !statuses.has(item.status)) errors.push(`Invalid title, acceptance or status: ${item.id}`);
    if (!Array.isArray(item.depends_on)) errors.push(`Missing dependencies: ${item.id}`);
    if (!Array.isArray(item.paths) || item.paths.some(p => !text(p))) errors.push(`Invalid paths: ${item.id}`);
    if (['done', 'deferred', 'blocked'].includes(item.status) && !text(item.evidence)) errors.push(`Evidence or reason required: ${item.id}`);
  }
  for (const item of Array.isArray(s.items) ? s.items : []) for (const dep of Array.isArray(item.depends_on) ? item.depends_on : []) if (!ids.has(dep) || dep === item.id) errors.push(`Invalid dependency ${dep} for ${item.id}`);
  const byId = new Map((Array.isArray(s.items) ? s.items : []).map(item => [item.id, item]));
  const visiting = new Set(), visited = new Set();
  function visit(id) {
    if (visiting.has(id)) { errors.push(`Dependency cycle at ${id}`); return; }
    if (visited.has(id) || !byId.has(id)) return;
    visiting.add(id);
    for (const dep of Array.isArray(byId.get(id).depends_on) ? byId.get(id).depends_on : []) visit(dep);
    visiting.delete(id); visited.add(id);
  }
  for (const id of byId.keys()) visit(id);
  if (!Array.isArray(s.verification) || !s.verification.length) errors.push('Add verification items.');
  const verificationNames = new Set();
  for (const v of Array.isArray(s.verification) ? s.verification : []) {
    if (!text(v.name) || !checks.has(v.status)) errors.push('Invalid verification name or status.');
    if (verificationNames.has(v.name)) errors.push(`Duplicate verification: ${v.name}`);
    verificationNames.add(v.name);
    if (v.status !== 'pending' && !text(v.evidence)) errors.push(`Verification requires evidence or reason: ${v.name}`);
  }
  if (!verificationNames.has('Release verification')) errors.push('Release verification entry is required.');
  if (!verificationNames.has('Implementation and conformance')) errors.push('Implementation and conformance verification entry is required.');
  if (!Array.isArray(s.scenarios) || !s.scenarios.length) errors.push('List the applicable behavioral scenarios or a reasoned not-applicable scenario.');
  const scenarioNames = new Set();
  for (const scenario of Array.isArray(s.scenarios) ? s.scenarios : []) {
    if (!text(scenario.name) || scenarioNames.has(scenario.name)) errors.push('Scenario names must be nonempty and unique.');
    scenarioNames.add(scenario.name);
    if (!Array.isArray(scenario.items) || !scenario.items.length || scenario.items.some(id => !ids.has(id))) errors.push(`Scenario must reference existing work items: ${scenario.name}`);
    if (!scenarioResults.has(scenario.result)) errors.push(`Invalid scenario result: ${scenario.name}`);
    if (scenario.result !== 'pending' && !text(scenario.evidence)) errors.push(`Scenario requires evidence or reason: ${scenario.name}`);
    if (scenario.deferral !== undefined && (!['not_run', 'inconclusive'].includes(scenario.result) || !text(scenario.deferral))) errors.push(`Only an unrun or inconclusive scenario may have a reasoned deferral: ${scenario.name}`);
    if (scenario.release_acceptance !== undefined && (!['not_run', 'inconclusive'].includes(scenario.result) || !text(scenario.release_acceptance))) errors.push(`Release acceptance requires an unrun or inconclusive scenario and a recorded decision: ${scenario.name}`);
  }
  for (const item of Array.isArray(s.items) ? s.items : []) {
    if (item.status === 'done' && !(Array.isArray(s.scenarios) && s.scenarios.some(scenario => Array.isArray(scenario.items) && scenario.items.includes(item.id)))) errors.push(`Done item needs an explicit scenario assessment: ${item.id}`);
  }
  return errors;
}
try {
  const [command, ...args] = process.argv.slice(2);
  if (command === 'init') {
    if (args.length !== 3) fail('Usage: node tools/feedback-iteration.mjs init <feedback-path> <iteration-branch> <state.json>');
    const [feedback, branch, state] = args;
    if (!fs.statSync(inside(feedback)).isFile()) fail('Feedback must be an existing file.');
    if (!/^iteration\/[a-z0-9]+(?:-[a-z0-9]+)*-feedback(?:-\d{4}-\d{2}-\d{2})?$/.test(branch)) fail('Branch must follow the iteration feedback naming convention.');
    const output = inside(state), relative = path.relative(root, output).split(path.sep).join('/');
    if (!relative.startsWith('docs/iterations/') || !relative.endsWith('.json')) fail('State must be a JSON file under docs/iterations/.');
    fs.mkdirSync(path.dirname(output), { recursive: true });
    const realParent = fs.realpathSync(path.dirname(output)), realDocs = fs.realpathSync(path.join(root, 'docs'));
    if (path.relative(realDocs, realParent).startsWith('..') || !path.relative(realDocs, realParent)) fail('State directory must resolve inside docs/iterations.');
    if (fs.realpathSync(path.join(root, 'docs', 'iterations')) !== path.join(realDocs, 'iterations')) fail('The iterations directory must not be a link.');
    const data = { schema_version: 1, feedback: feedback.replaceAll('\\', '/'), branch, next_action: 'Read feedback and replace the example with reviewed work items, acceptance criteria and applicable scenarios.', items: [{ id: 'review-feedback', title: 'Review and select feedback', status: 'pending', depends_on: [], acceptance: 'Record selected work, explicit deferrals and acceptance criteria.', paths: [], evidence: '' }], scenarios: [{ name: 'Assess behavioral coverage', items: ['review-feedback'], result: 'pending', evidence: '' }], verification: [{ name: 'Implementation and conformance', status: 'pending', evidence: '' }, { name: 'Release verification', status: 'pending', evidence: '' }] };
    fs.writeFileSync(output, JSON.stringify(data, null, 2) + '\n', { flag: 'wx' });
    console.log(`Created ${relative}. Edit it after reviewing the feedback; no branch or other files were changed.`);
  } else if (command === 'status' || command === 'check' || command === 'next' || command === 'release-check') {
    if (args.length !== 1) fail(`Usage: node tools/feedback-iteration.mjs ${command} <state.json>`);
    const s = JSON.parse(fs.readFileSync(inside(args[0]), 'utf8')), errors = validate(s);
    try { if (!fs.statSync(inside(s.feedback)).isFile()) errors.push('Feedback is not a file.'); } catch { errors.push('Feedback file unavailable.'); }
    const branch = git(['branch', '--show-current']), dirty = git(['status', '--short']);
    const waiting = (s.items || []).filter(i => !['done', 'deferred'].includes(i.status));
    const unverified = (s.verification || []).filter(v => !['passed', 'deferred', 'not_applicable'].includes(v.status));
    const scenarios = Array.isArray(s.scenarios) ? s.scenarios : [];
    const outstandingScenarios = scenarios.filter(v => !['passed', 'not_applicable'].includes(v.result) && !(['not_run', 'inconclusive'].includes(v.result) && text(v.deferral)));
    const deferredScenarios = scenarios.filter(v => ['not_run', 'inconclusive'].includes(v.result) && text(v.deferral));
    const releaseOutstanding = scenarios.filter(v => !['passed', 'not_applicable'].includes(v.result) && !(['not_run', 'inconclusive'].includes(v.result) && text(v.deferral) && text(v.release_acceptance)));
    const ready = waiting.filter(i => i.status !== 'blocked' && (i.depends_on || []).every(id => (s.items || []).some(d => d.id === id && d.status === 'done')));
    if (command === 'next') {
      if (errors.length || branch !== s.branch) fail(`Cannot dispatch: ${errors.join('; ') || 'wrong branch'}`);
      const active = waiting.filter(i => i.status === 'in_progress');
      if (active.length > 1) fail('Multiple in-progress items require review before dispatch.');
      const item = active[0] || ready.find(i => i.status === 'pending');
      if (item && !ready.includes(item)) fail('The in-progress item has unmet dependencies.');
      console.log(JSON.stringify({ state: args[0], feedback: s.feedback, branch, task: item || null, next_action: s.next_action, instruction: item ? 'Execute this single item, inspect changes and record actual evidence before requesting another item. Preserve protected reference files; do not commit, push or publish without authorization.' : 'No dispatchable item; inspect blocked work and verification before declaring completion.' }, null, 2));
      if (!item && (waiting.length || unverified.length || outstandingScenarios.length)) process.exitCode = 1;
      process.exitCode ??= 0;
    } else {
    const preReleaseVerification = (s.verification || []).filter(v => v.name === 'Release verification' ? v.status === 'failed' : !['passed', 'not_applicable'].includes(v.status));
    console.log(JSON.stringify({ branch, expected_branch: s.branch, branch_matches: branch === s.branch, worktree: dirty || 'clean', next_action: s.next_action, ready_items: ready.map(i => ({ id: i.id, title: i.title, status: i.status })), outstanding_items: waiting, scenarios, outstanding_scenarios: outstandingScenarios, deferred_scenarios: deferredScenarios, release_outstanding_scenarios: releaseOutstanding, outstanding_verification: unverified, errors }, null, 2));
    if (errors.length || (command !== 'release-check' && branch !== s.branch) || (command === 'check' && (waiting.length || unverified.length || outstandingScenarios.length)) || (command === 'release-check' && (waiting.length || preReleaseVerification.length || releaseOutstanding.length))) process.exitCode = 1;
    }
  } else fail('Usage: node tools/feedback-iteration.mjs <init|status|check|next|release-check> ...');
} catch (error) { console.error(error.message); process.exitCode = 2; }
