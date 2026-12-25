#!/usr/bin/env node
// Read a pinned Git comparison. Never load the project's tsconfig, plugins or code.
const {execFileSync} = require('node:child_process');
const {readFileSync} = require('node:fs');
const ts = require('typescript');

const git = (...args) => execFileSync('git', args, {maxBuffer: 64 << 20});
const commit = ref => git('rev-parse', '--verify', '--end-of-options', ref + '^{commit}').toString().trim();
const decode = bytes => new TextDecoder('utf-8', {fatal: true, ignoreBOM: true}).decode(bytes);
const source = p => /\.(ts|tsx)$/.test(p);

function inventory(base, head) {
  const diff = ['--literal-pathspecs', 'diff', '--no-ext-diff', '--no-textconv', '--no-renames',
    '--no-relative', '--no-color', '--ignore-submodules=none', '--submodule=short',
    '-O/dev/null', '--diff-algorithm=myers', '--no-indent-heuristic', '--inter-hunk-context=0', '-U0'];
  const fields = decode(git(...diff, '--name-status', '-z', base, head, '--')).split('\0');
  fields.pop();
  if (!fields.length || fields.length % 2) throw Error('empty or invalid diff');
  const changes = [];
  const range = (n, size = '1') => +size ? [+n, +n + Number(size) - 1] : null;
  for (let i = 0; i < fields.length; i += 2) {
    const status = fields[i], path = fields[i + 1];
    const patch = git(...diff, base, head, '--', path).toString();
    const hunks = [...patch.matchAll(/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/gm)];
    const id = 'F' + (i / 2 + 1);
    if (!hunks.length) changes.push({id, path, status, kind: 'file'});
    for (const [j, [, a, b, c, d]] of hunks.entries()) {
      const h = {id: id + '.' + (j + 1), path, status, kind: 'hunk', old: range(a, b), new: range(c, d)};
      if (!h.new) h.deletedAfter = +c;
      changes.push(h);
    }
  }
  return changes;
}

// Read only regular blobs. Use object IDs, not paths, in the cat-file protocol.
function snapshot(sha, include, warnings) {
  const entries = [];
  for (const entry of decode(git('ls-tree', '-rlz', sha)).split('\0')) {
    const m = /^100\d+ blob ([0-9a-f]+) +(\d+)\t(.*)$/s.exec(entry);
    if (!m || !source(m[3]) || !include(m[3])) continue;
    if (+m[2] > 2_000_000) warnings.push({path: m[3], reason: 'large blob'});
    else entries.push([m[1], m[3]]);
  }
  const files = new Map();
  for (let i = 0; i < entries.length; i += 32) {
    const batch = entries.slice(i, i + 32);
    const data = execFileSync('git', ['cat-file', '--batch'], {
      input: batch.map(([oid]) => oid + '\n').join(''), maxBuffer: 64 << 20,
    });
    let pos = 0;
    for (const [oid, path] of batch) {
      const start = data.indexOf(10, pos) + 1;
      const [id, type, len] = data.toString('ascii', pos, start - 1).split(' ');
      if (id !== oid || type !== 'blob') throw Error('unexpected Git object');
      pos = start + Number(len) + 1;
      try { files.set(path, decode(data.subarray(start, pos - 1))); }
      catch { warnings.push({path, reason: 'non-UTF8 blob'}); }
    }
  }
  return files;
}

const line = (f, pos) => f.getLineAndCharacterOfPosition(pos).line + 1;
function callName(node) {
  if (!ts.isExpressionStatement(node) || !ts.isCallExpression(node.expression)) return;
  const fn = node.expression.expression;
  if (ts.isIdentifier(fn)) return fn.text;
  if (!ts.isCallExpression(fn)) return;
  const prop = fn.expression;
  if (ts.isPropertyAccessExpression(prop) && prop.name.text === 'each' && ts.isIdentifier(prop.expression)) {
    return prop.expression.text + '.each';
  }
}

// Index direct declarations, cases and hooks. A match says nothing about its surroundings.
function blocks(files, changes, side, warnings) {
  const result = new Map();
  for (const [path, hunks] of changes) {
    if (!files.has(path)) continue;
    const f = ts.createSourceFile(path, files.get(path), ts.ScriptTarget.Latest, true);
    if (f.parseDiagnostics.length) {
      warnings.push({path, side, reason: 'parse error'});
      continue;
    }
    const lines = f.text.split('\n');
    function visit(node, scope) {
      const call = callName(node);
      if (call === 'describe' || call === 'describe.each') {
        const label = node.expression.arguments[0];
        scope = [...scope, label && ts.isStringLiteralLike(label) ? label.text : '?'];
      }
      const decl = node.parent === f && (ts.isVariableStatement(node) || ts.isFunctionDeclaration(node)
        || ts.isClassDeclaration(node) || ts.isInterfaceDeclaration(node) || ts.isTypeAliasDeclaration(node));
      if (!decl && !['test', 'it', 'test.each', 'it.each', 'beforeEach', 'afterEach'].includes(call)) {
        ts.forEachChild(node, child => visit(child, scope));
        return;
      }
      const start = line(f, node.getStart(f)), end = line(f, node.end - 1);
      if (start === end) return;
      const value = lines.slice(start - 1, end).join('\n');
      if (value.trim() !== node.getText(f)) return; // shared lines cannot be subtracted
      const kind = call || 'declaration';
      const name = decl ? (node.declarationList?.declarations[0].name ?? node.name) : null;
      const symbol = name && ts.isIdentifier(name) ? name.text : kind;
      const loc = {path, start, end, scope, symbol};
      for (const h of hunks) {
        const r = h[side];
        if (!r || r[1] < start || r[0] > end) continue;
        (h.symbols ??= []).push(symbol);
        if (r[0] <= start && end <= r[1]) loc.id = h.id;
      }
      if (!result.has(value)) result.set(value, []);
      result.get(value).push(loc);
    }
    visit(f, []);
  }
  return result;
}

function compare(before, after) {
  const moves = [], copies = [];
  for (const [text, from] of before) {
    const to = after.get(text);
    if (!to || from.length !== 1) continue;
    if (to.length > 1) copies.push({from: from[0], to});
    else if (from[0].id && to[0].id && from[0].path !== to[0].path) {
      moves.push({from: from[0], to: to[0]});
    }
  }
  return {moves, copies};
}

// Only subtract unique, whole blocks. Keep the original hunk as the unit of coverage.
function markRemaining(changes, moves) {
  const index = new Map(changes.map(h => [h.id, h]));
  for (const [side, key] of [['old', 'from'], ['new', 'to']]) {
    for (const {id, start, end} of moves.map(m => m[key]).sort((a, b) => a.start - b.start)) {
      const h = index.get(id);
      h.remaining ??= {};
      const ranges = h.remaining[side] ??= [h[side]];
      const [first, last] = ranges.pop();
      if (first < start) ranges.push([first, start - 1]);
      if (end < last) ranges.push([end + 1, last]);
    }
  }
}

// Bind against the head snapshot. Resolve relative and src-root imports only.
function callers(files, changes) {
  const options = {noLib: true, types: [], baseUrl: '/src', jsx: ts.JsxEmit.Preserve,
    target: ts.ScriptTarget.Latest, moduleResolution: ts.ModuleResolutionKind.Node10};
  const host = {
    fileExists: name => files.has(name.slice(1)),
    readFile: name => files.get(name.slice(1)),
    getSourceFile(name) {
      const text = this.readFile(name);
      if (text !== undefined) return ts.createSourceFile(name, text, options.target);
    },
    getCanonicalFileName: name => name, getCurrentDirectory: () => '/',
    getDefaultLibFileName: () => '', getNewLine: () => '\n', useCaseSensitiveFileNames: () => true,
  };
  const evidence = path => /\.(test|spec|stories)\./.test(path);
  const program = ts.createProgram([...files.keys()].map(p => '/' + p), options, host);
  const checker = program.getTypeChecker(), calls = [];
  for (const f of program.getSourceFiles()) {
    if (f.parseDiagnostics.length) continue;
    function link(expr, kind) {
      const name = ts.isPropertyAccessExpression(expr) ? expr.name : expr;
      if (!ts.isIdentifier(name)) return;
      let sym = checker.getSymbolAtLocation(name);
      if (!sym) return;
      if (sym.flags & ts.SymbolFlags.Alias) sym = checker.getAliasedSymbol(sym);
      const decl = sym.valueDeclaration;
      if (!decl || !(ts.isMethodDeclaration(decl) || ts.isFunctionDeclaration(decl)
        || ts.isVariableDeclaration(decl))) return;
      const target = decl.getSourceFile(), path = target.fileName.slice(1);
      if (!changes.has(path) || target.parseDiagnostics.length || evidence(path)) return;
      if (target === f && !ts.isMethodDeclaration(decl)) return;
      const first = line(target, decl.getStart(target)), last = line(target, decl.end - 1);
      const hits = changes.get(path).filter(h => h.new
        ? h.new[0] <= last && first <= h.new[1]
        : first <= h.deletedAfter && h.deletedAfter < last);
      if (!hits.length) return;
      const caller = f.fileName.slice(1);
      const role = evidence(caller) ? 'evidence' : changes.has(caller) ? 'changed' : 'outside';
      calls.push({path: caller, line: line(f, name.getStart(f)), kind, role, name: name.text,
        target: path, declaration: first, changes: hits.map(h => h.id)});
    }
    function visit(node) {
      if (ts.isCallExpression(node)) {
        link(node.expression, 'call');
        for (const arg of node.arguments) {
          if (ts.isIdentifier(arg) || ts.isPropertyAccessExpression(arg)) {
            const type = checker.getTypeAtLocation(arg);
            if (type.getCallSignatures().length) link(arg, 'callback');
          }
        }
      } else if (ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node)) {
        link(node.tagName, 'jsx');
      }
      ts.forEachChild(node, visit);
    }
    visit(f);
  }
  return calls;
}

// Keep shared dependencies as separate starting points, not one connected component.
function anchors(calls) {
  const groups = new Map();
  for (const {target, declaration, changes, path, line, role} of calls) {
    const key = target + ':' + declaration;
    if (!groups.has(key)) groups.set(key, {target, declaration, changes, examples: {}, count: 0});
    const group = groups.get(key);
    group.examples[role] ??= {path, line};
    group.count++;
  }
  return [...groups.values()];
}

function check(plan, full, changes) {
  if (plan.full !== full) throw Error('wrong review range');
  const known = new Set(changes.map(h => h.id)), seen = new Set();
  for (const item of plan.items) {
    if (!item.title?.trim() || !Array.isArray(item.covers) || !item.covers.length) {
      throw Error('each topic needs a title and change IDs');
    }
    for (const id of item.covers) {
      if (!known.has(id)) throw Error('unknown change ' + id);
      if (seen.has(id)) throw Error('duplicate change ' + id);
      seen.add(id);
    }
  }
  const missing = [...known].filter(id => !seen.has(id));
  if (missing.length) throw Error('unassigned changes: ' + missing.join(', '));
  console.log(seen.size + ' changes covered by ' + plan.items.length + ' topics');
}

function main(left, right, plan) {
  if (!left || !right || process.argv.length > 5) {
    throw Error('usage: node review-analysis.cjs BASE HEAD [plan.json]');
  }
  if (git('rev-parse', '--show-prefix').toString() !== '\n') throw Error('run from repository root');
  const head = commit(right);
  const base = git('merge-base', '--all', commit(left), head).toString().trim();
  if (base.includes('\n')) throw Error('ambiguous merge base');
  const full = base + '..' + head, changes = inventory(base, head);
  if (plan) return check(JSON.parse(readFileSync(plan, 'utf8')), full, changes);

  const grouped = new Map(), warnings = [];
  for (const h of changes) {
    if (!grouped.has(h.path)) grouped.set(h.path, []);
    grouped.get(h.path).push(h);
  }
  const before = snapshot(base, p => grouped.has(p), warnings);
  const after = snapshot(head, () => true, warnings);
  const matched = compare(blocks(before, grouped, 'old', warnings), blocks(after, grouped, 'new', warnings));
  markRemaining(changes, matched.moves);
  const calls = callers(after, grouped);
  for (const h of changes) if (h.symbols) h.symbols = [...new Set(h.symbols)];
  console.log(JSON.stringify({full, changes, ...matched, anchors: anchors(calls), calls, warnings}, null, 2));
}

try { main(...process.argv.slice(2)); }
catch (error) { console.error(error.message); process.exitCode = 1; }
