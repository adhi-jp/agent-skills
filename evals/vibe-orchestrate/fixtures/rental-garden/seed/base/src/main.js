"use strict";

const fs = require("node:fs");
const path = require("node:path");
const { letter } = require("./letter");

const month = process.argv[2];
if (!/^\d{4}-\d{2}$/.test(month || "")) {
  console.error("使い方: node src/main.js 2027-01");
  process.exit(2);
}

const holders = new Map();
const file = path.join(__dirname, "..", "data", "plots.csv");
for (const line of fs.readFileSync(file, "utf8").trim().split("\n").slice(1)) {
  const [id, size, name, since] = line.split(",");
  if (since.slice(0, 7) > month) continue;
  if (!holders.has(name)) holders.set(name, []);
  holders.get(name).push({ id, size, since });
}

console.log([...holders].map(([name, plots]) => letter(name, plots, month)).join("\n\n"));
