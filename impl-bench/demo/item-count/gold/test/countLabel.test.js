const { describe, test } = require('node:test');
const assert = require('node:assert');
const { countLabel } = require('../src/countLabel');

describe('countLabel', () => {
  test('several items', () => {
    assert.equal(countLabel(4), '4 items');
  });

  test('empty list', () => {
    assert.equal(countLabel(0), 'No items');
  });

  test('one item', () => {
    assert.equal(countLabel(1), '1 item');
  });
});
