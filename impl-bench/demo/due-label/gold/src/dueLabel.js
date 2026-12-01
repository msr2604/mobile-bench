// Label shown under a to-do item: "Overdue", "Due today", "Due tomorrow" or "Due in N days".
const DAY_MS = 24 * 60 * 60 * 1000;

function startOfDay(date) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate());
}

function dueLabel(due, now = new Date()) {
  // Compare calendar days in local time; round to absorb daylight-saving shifts.
  const days = Math.round((startOfDay(due) - startOfDay(now)) / DAY_MS);
  if (days < 0) return 'Overdue';
  if (days === 0) return 'Due today';
  if (days === 1) return 'Due tomorrow';
  return `Due in ${days} days`;
}

module.exports = { dueLabel };
