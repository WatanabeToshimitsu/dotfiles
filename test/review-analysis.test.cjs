const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');

const script = path.resolve(__dirname, '../scripts/review-analysis.cjs');

test('compare committed code, distinguish moves from copies and account for the rest', t => {
  const cwd = fs.mkdtempSync(path.join(os.tmpdir(), 'review-analysis-'));
  t.after(() => fs.rmSync(cwd, {recursive: true, force: true}));
  const run = (cmd, ...args) => execFileSync(cmd, args, {cwd, encoding: 'utf8', stdio: 'pipe'}).trim();
  const git = (...args) => run('git', ...args);
  const write = (p, code) => fs.writeFileSync(path.join(cwd, p), code);
  function commit() {
    git('add', '.');
    git('-c', 'user.name=Test', '-c', 'user.email=test@example.org', 'commit', '--no-gpg-sign', '-qm', 'fixture');
    return git('rev-parse', 'HEAD');
  }

  git('init', '-q');
  const setup = 'beforeEach(() => {\n  reset();\n});\n';
  const body = '  test("same name", () => {\n    check(1);\n  });\n';
  const table = '  test.each([[1], [2]])("row", n => {\n    check(n);\n  });\n';
  write('old.test.ts', setup + 'describe("old", () => {\n' + body + body.replace('1', '2') + table + '});\n');
  write('view.tsx', 'export function View() {\n  return null;\n}\n');
  write('store.ts', 'export class Store {\n run() { this.load(); }\n load() {\n  guard();\n  return 1;\n }\n}\n');
  write('callback.ts', 'import {View} from "./view";\nPromise.reject().catch(View);\n');
  write('caller.tsx', 'import {View as V} from "./view";\nexport const x = <V/>;\nfunction f(V: any) { V(); }\n');
  const base = commit();
  git('rm', 'old.test.ts');
  write('a.test.ts', setup + 'describe("new", () => {\n' + body + table + '});\n');
  write('b.test.ts', setup + body.replace('1', '3'));
  write('view.tsx', 'export function View() {\n  return <p/>;\n}\n');
  write('store.ts', 'export class Store {\n run() { this.load(); }\n load() {\n  return 1;\n }\n}\n');
  write('asset.bin', Buffer.from([0, 1]));
  write('note.md', 'outside the parser\n');
  const head = commit();
  write('caller.tsx', 'uncommitted');
  const facts = JSON.parse(run(process.execPath, script, base, head));
  assert.equal(facts.moves.length, 2);
  assert.equal(facts.moves[1].from.symbol, 'test.each');
  assert.deepEqual(facts.changes.find(c => c.path === 'old.test.ts').remaining.old,
    [[1, 4], [8, 10], [14, 14]]);
  const [{from, to}] = facts.moves;
  assert.deepEqual([from.path, from.start, to.path, to.start], ['old.test.ts', 5, 'a.test.ts', 5]);
  assert.deepEqual([from.scope, to.scope], [['old'], ['new']]);
  assert.equal(facts.copies[0].to.length, 2);
  const links = facts.calls.map(c => [c.path, c.line, c.target, c.kind]);
  assert.deepEqual(links.sort(), [
    ['callback.ts', 2, 'view.tsx', 'callback'],
    ['caller.tsx', 2, 'view.tsx', 'jsx'],
    ['store.ts', 2, 'store.ts', 'call'],
  ]);
  assert.equal(new Set(facts.changes.map(c => c.path)).size, 7);
  assert.ok(facts.changes.some(c => c.path === 'asset.bin' && c.kind === 'file' && c.status === 'A'));
  assert.equal(facts.anchors.find(a => a.target === 'view.tsx').count, 2);
  assert.ok(facts.changes.some(c => c.path === 'note.md'));
  const covers = facts.changes.map(c => c.id);
  function check(ids, full = facts.full) {
    write('plan.json', JSON.stringify({full, items: [{title: 'Example', covers: ids}]}));
    return run(process.execPath, script, base, head, 'plan.json');
  }
  assert.match(check(covers), /covered/);
  assert.throws(() => check(covers.slice(1)), /unassigned/);
  assert.throws(() => check([...covers, covers[0]]), /duplicate/);
  assert.throws(() => check(['unknown']), /unknown/);
  assert.throws(() => check(covers, head), /range/);
});
