export function freeTools(tools) {
  return tools.filter((tool) => !tool.loan && !tool.hold).map((tool) => tool.name);
}
