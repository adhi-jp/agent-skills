const DAY = 24 * 60 * 60 * 1000;

export function lend(tool, member, now) {
  if (tool.loan) throw new Error("Already lent");
  if (tool.hold && tool.hold.member !== member) throw new Error("Reserved for somebody else");
  tool.hold = null;
  tool.loan = { member, lentAt: now.toISOString() };
}

export function takeBack(tool) {
  tool.loan = null;
}

export function isOverdue(tool, now) {
  return tool.loan !== null && now - new Date(tool.loan.lentAt) > 14 * DAY;
}
