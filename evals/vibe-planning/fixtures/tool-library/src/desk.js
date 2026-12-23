import { isOverdue } from "./loans.js";

export function deskList(tools, now) {
  return tools.map((tool) => {
    if (tool.loan) return `${tool.name}: lent to ${tool.loan.member}${isOverdue(tool, now) ? ", overdue" : ""}`;
    if (tool.hold) return `${tool.name}: put aside for ${tool.hold.member}`;
    return `${tool.name}: free`;
  });
}
