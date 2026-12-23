"use strict";

const fees = require("../data/fees.json");

/** 10円未満を切り捨てる。 */
function floor10(yen) {
  return Math.floor(yen / 10) * 10;
}

/** 1人分の1か月の請求額。sizes は借りている区画の大きさ、half は月の途中からのとき。 */
function fee(sizes, { half = false } = {}) {
  let total = 0;
  for (const size of sizes) {
    total += fees[size];
  }
  return half ? floor10(total / 2) : total;
}

module.exports = { fee };
