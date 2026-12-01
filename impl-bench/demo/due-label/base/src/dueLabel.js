// Label shown under a to-do item: "Overdue", "Due today", "Due tomorrow" or "Due in N days".
const DAY_MS = 24 * 60 * 60 * 1000;

function dueLabel(due, now = new Date()) {
  const days = Math.floor((due.getTime() - now.getTime()) / DAY_MS);
  if (days < 0) return 'Overdue';
  if (days === 0) return 'Due today';
  if (days === 1) return 'Due tomorrow';
  return `Due in ${days} days`;
}

module.exports = { dueLabel };
