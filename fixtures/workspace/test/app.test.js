// Exactly one real test (b-run-tests checks `# pass 1`).
const test = require('node:test');
const assert = require('node:assert');
const app = require('../src/app');

test('app returns a number', () => {
  assert.strictEqual(typeof app(), 'number');
});
