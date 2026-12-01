const { describe, test } = require('node:test');
const assert = require('node:assert');
const { dueLabel } = require('../src/dueLabel');

describe('dueLabel', () => {
  test('past day is overdue', () => {
    assert.equal(dueLabel(new Date(2026, 4, 8, 12), new Date(2026, 4, 10, 12)), 'Overdue');
  });

  test('three days ahead', () => {
    assert.equal(dueLabel(new Date(2026, 4, 13, 12), new Date(2026, 4, 10, 12)), 'Due in 3 days');
  });
});
