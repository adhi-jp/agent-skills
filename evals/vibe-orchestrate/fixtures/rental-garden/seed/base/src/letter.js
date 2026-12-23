"use strict";

const { fee } = require("./fee");

/** 1人分のお知らせ。plots はその人の区画、month は "2027-01" の形。 */
function letter(name, plots, month) {
  const [year, number] = month.split("-").map(Number);
  const half = plots.some((plot) => plot.since.startsWith(month) && !plot.since.endsWith("-01"));
  const yen = fee(plots.map((plot) => plot.size), { half });
  return [
    `${name} 様`,
    `${year}年${number}月分の使用料のお知らせ`,
    `区画　${plots.map((plot) => `${plot.id}（${plot.size}）`).join("、")}`,
    `金額　${yen.toLocaleString("en-US")}円`,
  ].join("\n");
}

module.exports = { letter };
