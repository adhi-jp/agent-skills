export function placeHold(tool, member, now) {
  if (tool.hold && tool.hold.member !== member) throw new Error("Already reserved");
  tool.hold = { member, placedAt: now.toISOString() };
}

export function releaseHold(tool) {
  tool.hold = null;
}
