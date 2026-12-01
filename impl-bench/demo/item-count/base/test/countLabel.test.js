const { describe, test } = require('node:test');
const assert = require('node:assert');
const { countLabel } = require('../src/countLabel');

describe('countLabel', () => {
  test('several items', () => {
    assert.equal(countLabel(4), '4 items');
  });
});
