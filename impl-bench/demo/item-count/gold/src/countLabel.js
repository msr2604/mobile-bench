// Header above a to-do list: "No items", "1 item" or "4 items".
function countLabel(count) {
  if (count === 0) return 'No items';
  if (count === 1) return '1 item';
  return `${count} items`;
}

module.exports = { countLabel };
