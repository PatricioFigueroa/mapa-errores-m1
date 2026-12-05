import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

const script = fileURLToPath(new URL('./check-latex.mjs', import.meta.url));

function check(relativePath) {
  const bank = fileURLToPath(new URL(relativePath, import.meta.url));
  const result = spawnSync(process.execPath, [script, bank], { encoding: 'utf8' });
  assert.ifError(result.error);
  return result;
}

test('counts inline and display formulas and reports a broken option privately', () => {
  const { status, stdout, stderr } = check('./check-latex.fixture.json');

  assert.equal(status, 1, stderr);
  assert.equal(stdout.trim(), '8 formulas checked, 1 failures');
  assert.match(stderr.trim(), /^FIX-02 options\.B: ParseError(?: at position \d+)?$/);
});

test('accepts the contract fixture', () => {
  const { status, stdout, stderr } = check('../../contracts/fixtures/bank.json');

  assert.equal(status, 0, stderr);
  assert.match(stdout.trim(), /^\d+ formulas checked, 0 failures$/);
  assert.equal(stderr, '');
});

test('reports missing files and invalid JSON with exit code 2', () => {
  const missing = check('./missing-check-latex-bank.json');
  assert.equal(missing.status, 2, missing.stderr);
  assert.match(missing.stderr, /cannot read bank file/i);

  const invalid = check('./check-latex.test.mjs');
  assert.equal(invalid.status, 2, invalid.stderr);
  assert.match(invalid.stderr, /invalid json/i);
});
